#!/usr/bin/env python3
"""Real wall-clock rollover over loopback TTLS/PAP; run alone in the isolated lab."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

ROOT = Path('/opt/wifi-token')
LAB = ROOT / 'lab'
sys.path.insert(0, str(ROOT / 'server'))
import token_validator as validator
import mysql.connector


def now():
    return datetime.now(timezone.utc)


def main():
    if os.geteuid() != 0 or not (ROOT / '.isolated-network-lab').exists():
        raise SystemExit('Dedicated isolated lab and root required')
    if validator.get_db_config()['database'] != 'wifi_token_lab':
        raise SystemExit('Wrong database')
    out = LAB / ('run-realtime-' + now().strftime('%Y%m%dT%H%M%SZ'))
    out.mkdir(mode=0o700)
    results = []
    start = now()
    mono = time.monotonic()
    boundary = validator.get_token_window_start(start) + timedelta(seconds=600)
    if (boundary - start).total_seconds() < 50:
        raise SystemExit('Start at least 50 seconds before rollover')

    def save():
        report = {'started_utc': start.isoformat(), 'updated_utc': now().isoformat(),
                  'boundary_utc': boundary.isoformat(), 'cases': results,
                  'passed': sum(c['passed'] for c in results), 'total': len(results),
                  'elapsed_monotonic_seconds': round(time.monotonic() - mono, 3),
                  'scope': 'real system clock, loopback PAP and TTLS; no physical Wi-Fi'}
        (out / 'results.json').write_text(json.dumps(report, indent=2))

    def sql(query, params=()):
        with mysql.connector.connect(user='root', unix_socket='/run/mysqld/mysqld.sock',
                                     database='wifi_token_lab', autocommit=True) as db:
            with db.cursor() as cursor:
                cursor.execute(query, params)
                return cursor.fetchall() if cursor.with_rows else []

    def fixture():
        ident = str(900000000000 + secrets.randbelow(99999999999))
        profile = ('Maria Silva Santos', '1995-05-15', str(secrets.randbelow(10**11)).zfill(11))
        sql('INSERT INTO usuarios(matricula,nome,cpf,data_nascimento) VALUES (%s,%s,%s,%s)',
            (ident, profile[0], profile[2], profile[1]))
        return ident, profile

    def auth(label, ident, token, expected, ttls=False):
        began = now()
        if ttls:
            config = out / (label + '.conf')
            config.write_text('network={\n key_mgmt=WPA-EAP\n eap=TTLS\n'
                              f' identity="{ident}"\n password="{token}"\n'
                              f' ca_cert="{LAB}/certs/ca.pem"\n'
                              ' domain_match="radius.tcc.test"\n phase2="auth=PAP"\n}\n')
            config.chmod(0o600)
            try:
                result = subprocess.run(['eapol_test', '-c', str(config), '-a', '127.0.0.1',
                                         '-p', '1812', '-s', 'testing123', '-t', '10'],
                                        capture_output=True, text=True, timeout=20)
            finally:
                config.unlink(missing_ok=True)
            observed = 'accept' if result.returncode == 0 and 'SUCCESS' in result.stdout else (
                'reject' if 'FAILURE' in result.stdout else 'no-result')
        else:
            attrs = f'User-Name = "{ident}"\nUser-Password = "{token}"\nMessage-Authenticator = 0x00\n'
            result = subprocess.run(['radclient', '-x', '-r', '1', '-t', '5', '127.0.0.1:18130',
                                     'auth', 'testing123'], input=attrs, capture_output=True,
                                    text=True, timeout=10)
            observed = 'accept' if 'Received Access-Accept' in result.stdout else (
                'reject' if 'Received Access-Reject' in result.stdout else 'no-result')
        ended = now()
        stored = sql('SELECT COUNT(*) FROM tokens WHERE matricula=%s AND token_hash=%s',
                     (ident, hashlib.sha256(token.encode()).hexdigest()))[0][0]
        item = {'case': label, 'expected': expected, 'observed': observed,
                'passed': expected == observed, 'started_utc': began.isoformat(),
                'ended_utc': ended.isoformat(), 'offset_from_boundary_seconds': (began-boundary).total_seconds(),
                'protocol': 'TTLS/PAP' if ttls else 'RADIUS/PAP', 'stored_rows': stored}
        results.append(item)
        save()
        print(json.dumps(item), flush=True)
        if not item['passed']:
            raise RuntimeError('Unexpected authentication result; inspect root-only server log')

    def wait_until(target):
        print(json.dumps({'waiting_until_utc': target.isoformat()}), flush=True)
        while now() < target:
            drift = abs((now() - start).total_seconds() - (time.monotonic() - mono))
            if drift > 2:
                raise RuntimeError('System clock jumped; run invalid')
            save()
            time.sleep(min(5, max(0, (target-now()).total_seconds())))

    # Never terminate an unrelated server or reuse a busy listener.
    listeners = subprocess.check_output(['ss', '-H', '-lun'], text=True)
    if re.search(r':(?:1812|18130)\s', listeners):
        raise SystemExit('RADIUS listener busy; run one lab runner at a time')
    with (out / 'radius-raw.txt').open('w') as raw:
        server = subprocess.Popen(['freeradius', '-X', '-d', str(LAB/'raddb')], stdout=raw, stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                if 'Ready to process requests' in (out/'radius-raw.txt').read_text():
                    break
                if server.poll() is not None:
                    raise RuntimeError('FreeRADIUS failed to start')
                time.sleep(0.1)
            else:
                raise RuntimeError('FreeRADIUS startup timeout')
            ident, profile = fixture()
            old = validator.generate_token(*profile)
            fresh_ident, fresh_profile = fixture()
            untouched_old = validator.generate_token(*fresh_profile)
            future_ident, future_profile = fixture()
            future = validator.generate_token(*future_profile, current_time=boundary)
            auth('ttls-first', ident, old, 'accept', True)
            auth('ttls-replay', ident, old, 'reject', True)
            wait_until(boundary - timedelta(seconds=40))
            auth('future-before-grace', future_ident, future, 'reject')
            wait_until(boundary - timedelta(seconds=20))
            auth('future-inside-grace', future_ident, future, 'accept')
            wait_until(boundary + timedelta(seconds=2))
            auth('ttls-new-window', ident, validator.generate_token(*profile), 'accept', True)
            auth('ttls-new-window-replay', ident, validator.generate_token(*profile), 'reject', True)
            wait_until(boundary + timedelta(seconds=40))
            auth('untouched-old-expired', fresh_ident, untouched_old, 'reject')
            auth('fresh-current-control', fresh_ident, validator.generate_token(*fresh_profile), 'accept')
        finally:
            server.terminate()
            server.wait(timeout=20)
            save()
    print(json.dumps({'report': str(out/'results.json'), 'passed': len(results), 'total': 8}), flush=True)


if __name__ == '__main__':
    main()
