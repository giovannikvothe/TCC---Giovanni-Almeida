#!/usr/bin/env python3
"""Export selected evidence only. Never copy raw logs, .env or private keys."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

source = Path(sys.argv[1]).resolve()
destination = Path(sys.argv[2]).resolve()
root = Path('/opt/wifi-token')
if source.parent != root / 'lab' or not source.name.startswith('run-'):
    raise SystemExit('Expected one lab run directory')
destination.mkdir(parents=True, exist_ok=True)

def sanitize(text):
    text = re.sub(r'(?m)^\s*(?:[0-9a-fA-F]{2} ){2,}.*$', '[hex dump removed]', text)
    text = re.sub(r'(?m)^\s*Value:.*$', '[attribute value removed]', text)
    text = re.sub(r'(?im)^.*(?:password|secret|MS-MPPE|keying material|master secret|key_block|key block|MSK|EMSK|hexdump|random:).*$','[sensitive line removed]', text)
    return re.sub(r'\b(?:0x)?[0-9a-fA-F]{32,}\b', '[hex value masked]', text)

for path in source.glob('*.txt'):
    if path.name == 'radius-raw.txt':
        continue
    (destination / path.name).write_text(sanitize(path.read_text()), encoding='utf-8')
shutil.copyfile(source / 'results.json', destination / 'results.json')
if (root / 'lab/python-linux.txt').exists():
    shutil.copyfile(root / 'lab/python-linux.txt', destination / 'python-linux.txt')
sources = destination / 'sources'
sources.mkdir(exist_ok=True)
for relative in ('server/token_validator.py', 'server/schema.sql', 'server/freeradius_wrapper.sh',
                 'server/freeradius_config/exec_token_validation.conf',
                 'server/freeradius_config/sites-available/token-auth', 'scripts/network_lab/run.py',
                 'scripts/network_lab/setup.py'):
    path = root / relative
    shutil.copyfile(path, sources / path.name)
for name in ('clients.conf', 'sites-enabled/ttls-lab', 'mods-enabled/eap'):
    path = root / 'lab/raddb' / name
    (sources / path.name).write_text(sanitize(path.read_text()), encoding='utf-8')
for label, args in [('listeners-after', ['ss', '-lntup']), ('kernel', ['uname', '-a']),
                    ('os-release', ['cat', '/etc/os-release']),
                    ('certificate', ['openssl', 'x509', '-in', str(root / 'lab/certs/server.pem'), '-noout', '-subject', '-issuer', '-dates', '-ext', 'subjectAltName'])]:
    result = subprocess.run(args, capture_output=True, text=True, check=True)
    (destination / (label + '.txt')).write_text(result.stdout, encoding='utf-8')
hashes = {str(p.relative_to(destination)): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(destination.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS.json'}
(destination / 'SHA256SUMS.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
print(f'Exported {len(hashes)} files to {destination}')
