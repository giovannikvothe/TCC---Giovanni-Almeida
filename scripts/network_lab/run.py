#!/usr/bin/env python3
"""Real MariaDB/FreeRADIUS/EAP-TTLS tests; all traffic stays on loopback.

Creates new fictional identities on every run. Does not delete active tokens.
Time-boundary cases use the validator's explicit current_time argument.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
from unittest.mock import patch

ROOT = Path('/opt/wifi-token')
LAB = ROOT / 'lab'
sys.path.insert(0, str(ROOT / 'server'))
import token_validator as validator
import mysql.connector

if not (ROOT / '.isolated-network-lab').exists() or validator.get_db_config()['database'] != 'wifi_token_lab':
    raise SystemExit('This runner only supports the isolated wifi_token_lab database.')
OUT = LAB / ('run-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
OUT.mkdir(mode=0o700)
RESULTS = []
TOKENS = set()
CREATED_USERS = []
START = datetime.now(timezone.utc).isoformat()

def command(args, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, timeout=40, **kwargs)

def admin():
    return mysql.connector.connect(user='root', unix_socket='/run/mysqld/mysqld.sock',
                                   database='wifi_token_lab', autocommit=True)

def sql(query, params=()):
    with admin() as db:
        with db.cursor(dictionary=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall() if cursor.with_rows else []

def sanitize(text):
    # Raw files stay root-only in WSL. Never export password/key material.
    text = re.sub(r'(?m)^\s*(?:[0-9a-fA-F]{2} ){2,}.*$', '[hex dump removed]', text)
    text = re.sub(r'(?m)^\s*Value:.*$', '[attribute value removed]', text)
    text = re.sub(r'(?im)^.*(?:password|secret|MS-MPPE|keying material|master secret|key_block|key block|MSK|EMSK|hexdump|random:).*$','[sensitive line removed]', text)
    return re.sub(r'\b(?:0x)?[0-9a-fA-F]{32,}\b', '[hex value masked]', text)

def fixture(now=None):
    while True:
        ident = str(800000000000 + secrets.randbelow(99999999999))
        cpf = str(secrets.randbelow(10**11)).zfill(11)
        profile = ('Maria Silva Santos', '1995-05-15', cpf)
        token = validator.generate_token(*profile, current_time=now)
        if token not in TOKENS:
            TOKENS.add(token)
            break
    sql('INSERT INTO usuarios(matricula,nome,cpf,data_nascimento) VALUES (%s,%s,%s,%s)',
        (ident, profile[0], cpf, profile[1]))
    CREATED_USERS.append((ident, cpf))
    return ident, token, profile


def cleanup_created_users():
    # Only identities successfully inserted by this process. No name/prefix purge.
    with admin() as db:
        db.start_transaction()
        try:
            with db.cursor() as cursor:
                removed = 0
                for ident, cpf in CREATED_USERS:
                    cursor.execute('DELETE FROM usuarios WHERE matricula=%s AND cpf=%s', (ident, cpf))
                    removed += cursor.rowcount
            db.commit()
        except Exception:
            db.rollback()
            raise
    return {'created': len(CREATED_USERS), 'removed': removed,
            'scope': 'only this execution; associated tokens cascade; reports preserved'}

def rows(ident):
    return sql('SELECT token_hash,used_at,expires_at FROM tokens WHERE matricula=%s', (ident,))

def check(condition, detail):
    if not condition:
        raise AssertionError(detail)

def case(name, callback):
    start = time.monotonic()
    try:
        details = callback()
        result = {'case': name, 'passed': True, 'details': details}
    except Exception as error:
        result = {'case': name, 'passed': False, 'error': sanitize(f'{type(error).__name__}: {error}')}
    result['seconds'] = round(time.monotonic() - start, 3)
    RESULTS.append(result)
    print(json.dumps(result), flush=True)
    (OUT / 'results.json').write_text(json.dumps({'started_utc': START, 'cases': RESULTS}, indent=2))

def radius(ident, token, label, missing=False, response_timeout=5):
    attrs = f'User-Password = "{token}"\nMessage-Authenticator = 0x00\n'
    if not missing:
        attrs += f'User-Name = "{ident}"\n'
    result = command(['radclient', '-x', '-r', '1', '-t', str(response_timeout), '127.0.0.1:18130', 'auth', 'testing123'], input=attrs)
    output = result.stdout + result.stderr
    (OUT / (label + '.txt')).write_text(sanitize(output))
    if 'Received Access-Accept' in output:
        return 'Access-Accept'
    if 'Received Access-Reject' in output:
        return 'Access-Reject'
    raise AssertionError('No valid RADIUS response: ' + sanitize(output[-1000:]))

def first_replay():
    ident, token, _ = fixture()
    # radtest exercises the exact documented CLI as well as the same server.
    r = command(['radtest', ident, token, '127.0.0.1:18130', '0', 'testing123'])
    (OUT / 'L02-radtest.txt').write_text(sanitize(r.stdout + r.stderr))
    check('Received Access-Accept' in r.stdout, sanitize(r.stdout + r.stderr))
    first = rows(ident)
    check(len(first) == 1, 'Expected exactly one committed row')
    check(first[0]['token_hash'] == hashlib.sha256(token.encode()).hexdigest(), 'Wrong stored fingerprint')
    check(first[0]['token_hash'] != token, 'Plain credential stored')
    check(radius(ident, token, 'L03-replay') == 'Access-Reject', 'Replay accepted')
    return {'first': 'Access-Accept', 'replay': 'Access-Reject', 'rows': len(rows(ident)), 'stored_sha256': True}

def concurrency():
    samples = []
    for group in range(5):
        ident, token, _ = fixture()
        barrier = threading.Barrier(8)
        def request(index):
            barrier.wait(timeout=10)
            return radius(ident, token, f'L04-{group}-{index}')
        with ThreadPoolExecutor(max_workers=8) as pool:
            replies = list(pool.map(request, range(8)))
        check(replies.count('Access-Accept') == 1, f'Group {group}: {replies}')
        check(len(rows(ident)) == 1, 'Concurrency created duplicate rows')
        samples.append({'accept': replies.count('Access-Accept'), 'reject': replies.count('Access-Reject'), 'rows': 1})
    return {'independent_requests': 40, 'groups': samples}

def invalid_inputs():
    ident, token, _ = fixture()
    inputs = [('wrong', ident, '0' * 64, False), ('unknown', '0', token, False),
              ('missing', ident, token, True), ('malformed', ident, 'invalid-token', False)]
    replies = {label: radius(user, password, 'L05-' + label, missing) for label, user, password, missing in inputs}
    check(all(reply == 'Access-Reject' for reply in replies.values()), str(replies))
    check(not rows(ident), 'Invalid request consumed token')
    return replies

def boundaries():
    # New profile per boundary; the OS clock and replay protection stay unchanged.
    base = validator.get_token_window_start() - timedelta(days=2)
    specs = [('previous_at_30s', base - timedelta(seconds=600), base + timedelta(seconds=30), True),
             ('previous_after_30s', base - timedelta(seconds=600), base + timedelta(seconds=30, microseconds=1), False),
             ('future_at_30s', base + timedelta(seconds=600), base + timedelta(seconds=570), True),
             ('future_before_30s', base + timedelta(seconds=600), base + timedelta(seconds=569, microseconds=999999), False)]
    observed = []
    for name, generated, now, expected in specs:
        ident, token, _ = fixture(generated)
        accepted = validator.validate_token(ident, token, current_time=now)
        check(accepted == expected, name)
        check(len(rows(ident)) == int(expected), 'Unexpected database record at ' + name)
        observed.append({'name': name, 'accepted': accepted, 'clock': now.isoformat()})
    return {'mode': 'real MariaDB; explicit validator current_time; no RADIUS clock injection', 'boundaries': observed}

def denied_write():
    ident, token, _ = fixture()
    sql("REVOKE INSERT ON wifi_token_lab.tokens FROM 'wifi_token_lab'@'127.0.0.1'")
    try:
        reply = radius(ident, token, 'L07-denied-insert')
        check(reply == 'Access-Reject', 'Write denial accepted')
        check(not rows(ident), 'Unexpected row after write denial')
    finally:
        sql("GRANT INSERT ON wifi_token_lab.tokens TO 'wifi_token_lab'@'127.0.0.1'")
    check(radius(ident, token, 'L07-restored-insert') == 'Access-Accept', 'Recovery failed')
    return {'denied': reply, 'after_restoring_privilege': 'Access-Accept'}

def database_down():
    ident, token, _ = fixture()
    subprocess.run(['systemctl', 'stop', 'mariadb'], check=True, timeout=30)
    try:
        # Allow the exec timeout (10s), reject delay (1s), and scheduling margin.
        # A missing reply still fails; never treat a timeout as Access-Reject.
        reply = radius(ident, token, 'L07-database-down', response_timeout=15)
        check(reply == 'Access-Reject', 'Unavailable database accepted')
    finally:
        subprocess.run(['systemctl', 'start', 'mariadb'], check=True, timeout=30)
    check(not rows(ident), 'Unexpected row during outage')
    check(radius(ident, token, 'L07-database-restored') == 'Access-Accept', 'Recovery failed')
    return {'unavailable': reply, 'restored': 'Access-Accept', 'response_timeout_seconds': 15}

def wrong_password():
    ident, token, _ = fixture()
    env = ROOT / 'server/.env'
    original = env.read_text()
    try:
        env.write_text(re.sub(r'DB_PASSWORD=.*', 'DB_PASSWORD=deliberately-wrong-lab-password', original))
        reply = radius(ident, token, 'L07-wrong-db-password')
        check(reply == 'Access-Reject', 'Wrong DB password accepted')
    finally:
        env.write_text(original)
    check(not rows(ident), 'Unexpected row with wrong DB password')
    check(radius(ident, token, 'L07-password-restored') == 'Access-Accept', 'Recovery failed')
    return {'wrong_password': reply, 'restored': 'Access-Accept'}

def commit_disconnect(after_commit=False):
    ident, token, _ = fixture()
    db = mysql.connector.connect(**validator.get_db_config())
    killer = admin()
    class InterruptedCommit:
        def __getattr__(self, name):
            return getattr(db, name)
        def commit(self):
            if after_commit:
                db.commit()
            with killer.cursor() as cursor:
                cursor.execute(f'KILL CONNECTION {int(db.connection_id)}')
            if after_commit:
                # Simulate losing the application-visible confirmation of a committed transaction.
                db.ping(reconnect=False)
            else:
                db.commit()
    # Only the instant of the real connection kill is instrumented. SQL/locks/rollback are InnoDB.
    try:
        with patch.object(validator.mysql.connector, 'connect', return_value=InterruptedCommit()):
            accepted = validator.validate_token(ident, token)
    finally:
        killer.close()
    check(not accepted, 'Commit disconnect accepted')
    count = len(rows(ident))
    check(count == int(after_commit), 'Unexpected persistence after connection kill')
    expected = 'Access-Reject' if after_commit else 'Access-Accept'
    check(radius(ident, token, f'L07-after-commit-disconnect-{after_commit}') == expected, 'Unexpected retry result')
    return {'accepted_on_disconnect': accepted, 'rows_after_disconnect': count, 'retry': expected,
            'mode': 'real connection killed with commit hook', 'commit_already_persisted': after_commit}

def expiration_cleanup():
    active, active_token, _ = fixture()
    check(radius(active, active_token, 'cleanup-active') == 'Access-Accept', 'Active setup failed')
    past = validator.get_token_window_start() - timedelta(days=1)
    expired, expired_token, _ = fixture(past)
    check(validator.validate_token(expired, expired_token, current_time=past), 'Historical setup failed')
    fresh, fresh_token, _ = fixture()
    check(radius(fresh, fresh_token, 'cleanup-trigger') == 'Access-Accept', 'Cleanup trigger failed')
    check(not rows(expired), 'Expired usage row retained')
    check(len(rows(active)) == 1, 'Active usage row deleted')
    check(radius(active, active_token, 'cleanup-active-replay') == 'Access-Reject', 'Cleanup reenabled replay')
    return {'expired_rows': 0, 'active_rows': 1, 'active_replay': 'Access-Reject'}

def eap(ident, token, label, ca='ca.pem', domain='radius.tcc.test'):
    config = OUT / (label + '.conf')
    config.write_text(f'''network={{
 key_mgmt=WPA-EAP
 eap=TTLS
 anonymous_identity="anonymous@tcc.test"
 identity="{ident}"
 password="{token}"
 ca_cert="{LAB}/certs/{ca}"
 domain_match="{domain}"
 phase2="auth=PAP"
 eapol_flags=0
}}
''')
    config.chmod(0o600)
    before = len((OUT / 'radius-raw.txt').read_bytes())
    result = command(['eapol_test', '-c', str(config), '-a', '127.0.0.1', '-p', '1812', '-s', 'testing123', '-t', '10'])
    output = result.stdout + result.stderr
    (OUT / (label + '-client.txt')).write_text(sanitize(output))
    server_delta = (OUT / 'radius-raw.txt').read_text(errors='replace')[before:]
    (OUT / (label + '-server.txt')).write_text(sanitize(server_delta))
    config.unlink()
    return result.returncode == 0 and 'SUCCESS' in output, output, server_delta

def eap_positive_replay():
    ident, token, _ = fixture()
    accepted, output, _ = eap(ident, token, 'L08-ttls-valid')
    check(accepted, sanitize(output[-2000:]))
    check(len(rows(ident)) == 1, 'TTLS did not persist usage')
    replay, _, _ = eap(ident, token, 'L10-ttls-reconnect')
    check(not replay and len(rows(ident)) == 1, 'TTLS replay accepted')
    return {'ttls_pap': 'SUCCESS', 'immediate_reconnect': 'FAILURE', 'rows': 1, 'physical_wifi': False}

def certificate_failure(label, ca, domain, expected_error):
    ident, token, _ = fixture()
    accepted, output, server = eap(ident, token, label, ca, domain)
    check(not accepted, 'Invalid certificate accepted')
    check(expected_error.lower() in output.lower(), 'Expected TLS validation error missing')
    check('Auth-Type = token_validation' not in server, 'Validator invoked with invalid certificate')
    check('User-Password' not in server, 'Inner password transmitted before certificate validation')
    check(not rows(ident), 'Certificate failure consumed token')
    recovered, output, _ = eap(ident, token, label + '-corrected')
    check(recovered, sanitize(output[-1500:]))
    return {'invalid_certificate': 'FAILURE', 'inner_password_sent': False,
            'same_credential_with_correct_config': 'SUCCESS'}

def next_window():
    base = validator.get_token_window_start() - timedelta(days=3)
    ident, token, profile = fixture(base)
    check(validator.validate_token(ident, token, current_time=base), 'First window failed')
    check(not validator.validate_token(ident, token, current_time=base + timedelta(seconds=1)), 'Replay accepted')
    after = base + timedelta(seconds=600)
    next_token = validator.generate_token(*profile, current_time=after)
    check(validator.validate_token(ident, next_token, current_time=after), 'Next window failed')
    return {'first': True, 'same_window': False, 'next_window': True, 'mode': 'real DB, controlled validator clock'}

config_check = command(['freeradius', '-XC', '-d', str(LAB / 'raddb')])
(OUT / 'L01-config-check.txt').write_text(sanitize(config_check.stdout + config_check.stderr))
case('L01-configuration', lambda: check(config_check.returncode == 0, 'Configuration check failed'))
if config_check.returncode:
    raise SystemExit(1)
raw = (OUT / 'radius-raw.txt').open('w')
server = subprocess.Popen(['freeradius', '-X', '-d', str(LAB / 'raddb')], stdout=raw, stderr=subprocess.STDOUT)
try:
    for _ in range(100):
        if 'Ready to process requests' in (OUT / 'radius-raw.txt').read_text():
            break
        if server.poll() is not None:
            raise RuntimeError('FreeRADIUS failed to start; inspect root-only radius-raw.txt')
        time.sleep(0.1)
    else:
        raise RuntimeError('FreeRADIUS startup timed out')
    case('L02-L03-first-use-replay-storage', first_replay)
    case('L04-concurrent-radius', concurrency)
    case('L05-invalid-inputs', invalid_inputs)
    case('L06-real-db-boundaries', boundaries)
    case('L07-denied-insert', denied_write)
    case('L07-database-down', database_down)
    case('L07-wrong-db-password', wrong_password)
    case('L07-disconnect-before-commit', commit_disconnect)
    case('L07-disconnect-after-commit', lambda: commit_disconnect(after_commit=True))
    case('expired-row-cleanup', expiration_cleanup)
    case('L08-L10-ttls-reconnect', eap_positive_replay)
    case('L09-wrong-ca', lambda: certificate_failure('L09-wrong-ca', 'wrong-ca.pem', 'radius.tcc.test', 'Certificate verification failed'))
    case('L09-wrong-domain', lambda: certificate_failure('L09-wrong-domain', 'ca.pem', 'wrong.tcc.test', 'Domain mismatch'))
    case('L10-next-window-real-db', next_window)
finally:
    try:
        server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=10)
    finally:
        raw.close()
        case('cleanup-execution-users', cleanup_created_users)
    (OUT / 'radius-sanitized.txt').write_text(sanitize((OUT / 'radius-raw.txt').read_text(errors='replace')))
    versions = command(['dpkg-query', '-W', 'mariadb-server', 'freeradius', 'freeradius-utils', 'eapoltest', 'python3', 'openssl'])
    (OUT / 'versions.txt').write_text(versions.stdout + command([sys.executable, '-m', 'pip', 'freeze']).stdout)
    final = {'started_utc': START, 'finished_utc': datetime.now(timezone.utc).isoformat(),
             'passed': sum(item['passed'] for item in RESULTS), 'total': len(RESULTS), 'cases': RESULTS,
             'scope': 'loopback RADIUS and TTLS; no AP, DHCP, radio, roaming or Android Wi-Fi',
             'evidence_directory': str(OUT)}
    (OUT / 'results.json').write_text(json.dumps(final, indent=2))
    print(json.dumps({'report': str(OUT / 'results.json'), 'passed': final['passed'], 'total': final['total']}), flush=True)
sys.exit(0 if all(item['passed'] for item in RESULTS) else 1)
