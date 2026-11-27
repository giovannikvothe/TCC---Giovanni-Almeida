#!/usr/bin/env python3
"""Stage and check a separate RADIUS config; never start it or change networking."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--ap-ip', required=True)
parser.add_argument('--name', required=True)
args = parser.parse_args()
ap = ipaddress.IPv4Address(args.ap_ip)
if not ap.is_private or ap.is_loopback or ap.is_unspecified or ap.is_multicast:
    parser.error('Expected the private unicast address of the lab AP')
if not args.name.replace('-', '').isalnum():
    parser.error('Use an alphanumeric name with optional hyphens')
root = Path('/opt/wifi-token')
if os.geteuid() != 0 or not (root / '.isolated-network-lab').exists():
    raise SystemExit('Run as root in the dedicated lab')
dest = root / ('staged-' + args.name)
if dest.exists():
    raise SystemExit('Destination exists; refuse to overwrite it')
dest.mkdir(mode=0o750)
shutil.chown(dest, user='root', group='freerad')
conf = dest / 'raddb'
shutil.copytree(root / 'lab/raddb', conf, symlinks=True)
secret = secrets.token_hex(32)
secret_file = dest / 'ap-radius-secret.txt'
secret_file.write_text(secret + '\n')
secret_file.chmod(0o600)
(conf / 'clients.conf').write_text(f'''client physical_lab_ap {{
 ipaddr = {ap}
 secret = {secret}
 require_message_authenticator = yes
}}
''')
site = conf / 'sites-enabled/ttls-lab'
text = site.read_text()
if text.count('ipaddr = 127.0.0.1') != 1:
    raise SystemExit('Unexpected TTLS template; manual inspection needed')
site.write_text(text.replace('ipaddr = 127.0.0.1', 'ipaddr = 0.0.0.0'))
for directory, _, files in os.walk(conf):
    shutil.chown(directory, user='root', group='freerad')
    os.chmod(directory, 0o750)
    for name in files:
        file = Path(directory) / name
        if not file.is_symlink():
            shutil.chown(file, user='root', group='freerad')
            file.chmod(0o640)
result = subprocess.run(['freeradius', '-XC', '-d', str(conf)], capture_output=True, text=True, timeout=30)
log = dest / 'config-check-private.txt'
log.write_text(result.stdout + result.stderr)
log.chmod(0o600)
report = {'configuration_valid': result.returncode == 0, 'exit_code': result.returncode,
          'ap_ipv4': str(ap), 'radius_port_udp': 1812, 'ttls_bind_if_started': '0.0.0.0',
          'server_started': False, 'firewall_changed': False, 'modem_changed': False,
          'android_changed': False, 'secret_exported': False,
          'configuration_path': str(conf), 'requires_network_path_and_user_present': True}
(dest / 'preparation.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report))
raise SystemExit(result.returncode)
