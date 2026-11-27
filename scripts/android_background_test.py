"""Mede 610 segundos reais de segundo plano, sem alterar o relogio ou registrar outras telas."""
import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
OUT = args.output.resolve()
if OUT.exists():
    parser.error('Evidencia ja existe; use outro destino.')
OUT.parent.mkdir(parents=True, exist_ok=True)

def adb(*args):
    return subprocess.check_output(['adb', '-d', *args], timeout=30).decode('utf-8', errors='replace').strip()

def foreground():
    return any('br.ufjf.wifitoken/' in line for line in adb('shell', 'dumpsys', 'activity', 'activities').splitlines() if 'topResumedActivity=' in line)

if not foreground():
    raise SystemExit('O app precisa estar em primeiro plano antes do ensaio.')
report = {'startedUtc': datetime.now(timezone.utc).isoformat(), 'requestedSeconds': 610,
          'pidBefore': adb('shell', 'pidof', 'br.ufjf.wifitoken'),
          'autoTimeBefore': adb('shell', 'settings', 'get', 'global', 'auto_time'), 'samples': []}
adb('shell', 'input', 'keyevent', 'KEYCODE_HOME')
start = time.monotonic()
while True:
    elapsed = time.monotonic() - start
    report['samples'].append({'elapsedSeconds': round(elapsed, 3), 'targetForeground': foreground()})
    report['elapsedSeconds'] = round(time.monotonic() - start, 3)
    OUT.write_text(json.dumps(report, indent=2), encoding='utf-8')
    if report['samples'][-1]['targetForeground']:
        raise SystemExit('Ensaio interrompido: app retornou antes do comando de retomada.')
    if elapsed >= 610:
        break
    time.sleep(min(10, 610 - elapsed))
report.update({'completedUtc': datetime.now(timezone.utc).isoformat(),
               'pidAfter': adb('shell', 'pidof', 'br.ufjf.wifitoken'),
               'autoTimeAfter': adb('shell', 'settings', 'get', 'global', 'auto_time'), 'completed': True})
OUT.write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k != 'samples'}))
