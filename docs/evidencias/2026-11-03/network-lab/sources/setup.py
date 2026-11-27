#!/usr/bin/env python3
"""Prepare an isolated Debian lab. Run as root; never points at a home router."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

SOURCE = Path(sys.argv[1]).resolve()
ROOT = Path('/opt/wifi-token')
LAB = ROOT / 'lab'

def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)

if os.geteuid() != 0:
    raise SystemExit('Run as root inside the dedicated Debian WSL distribution.')
if ROOT.exists() and not (ROOT / '.isolated-network-lab').exists():
    raise SystemExit('Refusing to overwrite an existing /opt/wifi-token installation.')
ROOT.mkdir(exist_ok=True)
(ROOT / '.isolated-network-lab').touch()
LAB.mkdir(exist_ok=True)
for folder in ('server', 'test-vectors', 'scripts/network_lab', 'app/src/utils'):
    shutil.copytree(SOURCE / folder, ROOT / folder, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('.venv', '__pycache__', '.env'))
wrapper = ROOT / 'server/freeradius_wrapper.sh'
wrapper.write_text(wrapper.read_text().replace('\r\n', '\n'))
wrapper.chmod(0o755)
run('python3', '-m', 'venv', str(ROOT / 'server/.venv'))
run(str(ROOT / 'server/.venv/bin/pip'), 'install', '-r', str(ROOT / 'server/requirements.txt'))
run('systemctl', 'stop', 'freeradius')
run('systemctl', 'disable', 'freeradius')
run('systemctl', 'start', 'mariadb')
schema = (ROOT / 'server/schema.sql').read_text().replace('`radius`', '`wifi_token_lab`')
run('mariadb', input=schema)
env = ROOT / 'server/.env'
if not env.exists():
    password = secrets.token_hex(24)
    run('mariadb', input=f"""
CREATE USER 'wifi_token_lab'@'127.0.0.1' IDENTIFIED BY '{password}';
GRANT SELECT ON wifi_token_lab.usuarios TO 'wifi_token_lab'@'127.0.0.1';
GRANT SELECT, INSERT, DELETE ON wifi_token_lab.tokens TO 'wifi_token_lab'@'127.0.0.1';
""")
    env.write_text(f'DB_HOST=127.0.0.1\nDB_USER=wifi_token_lab\nDB_PASSWORD={password}\n'
                   'DB_NAME=wifi_token_lab\nTOKEN_GRACE_SECONDS=30\nTOKEN_REPLAY_PROTECTION=true\n')
shutil.chown(env, user='root', group='freerad')
env.chmod(0o640)
conf = LAB / 'raddb'
if not conf.exists():
    shutil.copytree('/etc/freeradius/3.0', conf, symlinks=True)
for entry in (conf / 'sites-enabled').iterdir():
    if entry.is_symlink() or entry.is_file():
        entry.unlink()
shutil.copyfile(ROOT / 'server/freeradius_config/sites-available/token-auth', conf / 'sites-enabled/token-auth')
shutil.copyfile(ROOT / 'server/freeradius_config/exec_token_validation.conf', conf / 'mods-enabled/token_validation')
(conf / 'clients.conf').write_text('''client loopback_lab {
 ipaddr = 127.0.0.1
 secret = testing123
 require_message_authenticator = yes
}
''')
(conf / 'sites-enabled/ttls-lab').write_text('''server ttls-lab {
 listen {
  type = auth
  ipaddr = 127.0.0.1
  port = 1812
 }
 authorize {
  eap
 }
 authenticate {
  eap
 }
}
''')
certs = LAB / 'certs'
certs.mkdir(exist_ok=True)
if not (certs / 'server.pem').exists():
    run('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '30',
        '-subj', '/CN=TCC Isolated Lab CA', '-keyout', str(certs / 'ca.key'), '-out', str(certs / 'ca.pem'),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run('openssl', 'req', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=radius.tcc.test',
        '-keyout', str(certs / 'server.key'), '-out', str(certs / 'server.csr'),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    (certs / 'server.ext').write_text('subjectAltName=DNS:radius.tcc.test\nextendedKeyUsage=serverAuth\n'
                                     'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n')
    run('openssl', 'x509', '-req', '-in', str(certs / 'server.csr'), '-CA', str(certs / 'ca.pem'),
        '-CAkey', str(certs / 'ca.key'), '-CAcreateserial', '-days', '30',
        '-extfile', str(certs / 'server.ext'), '-out', str(certs / 'server.pem'))
    run('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '30',
        '-subj', '/CN=Wrong Lab CA', '-keyout', str(certs / 'wrong-ca.key'), '-out', str(certs / 'wrong-ca.pem'),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for key in certs.glob('*.key'):
    shutil.chown(key, user='root', group='freerad')
    key.chmod(0o640 if key.name == 'server.key' else 0o600)
eap = conf / 'mods-enabled/eap'
if eap.is_symlink():
    eap.unlink()
eap.write_text(f'''eap {{
 default_eap_type = ttls
 timer_expire = 60
 ignore_unknown_eap_types = no
 tls-config tls-lab {{
  private_key_file = {certs}/server.key
  certificate_file = {certs}/server.pem
  ca_file = {certs}/ca.pem
  tls_min_version = "1.2"
  tls_max_version = "1.2"
  cipher_list = "DEFAULT"
  ecdh_curve = "prime256v1"
  cache {{
   enable = no
  }}
 }}
 ttls {{
  tls = tls-lab
  default_eap_type = md5
  copy_request_to_tunnel = no
  use_tunneled_reply = yes
  virtual_server = token-auth
 }}
}}
''')
for directory, _, files in os.walk(conf):
    shutil.chown(directory, user='root', group='freerad')
    os.chmod(directory, 0o750)
    for filename in files:
        path = Path(directory) / filename
        if not path.is_symlink():
            shutil.chown(path, user='root', group='freerad')
print('Lab installed at /opt/wifi-token; RADIUS listeners are loopback only.')
