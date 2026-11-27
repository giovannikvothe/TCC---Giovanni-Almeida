"""Capture somente o app do TCC; use exclusivamente cadastros ficticios nos ensaios."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def adb(*args):
    return subprocess.check_output(['adb', '-d', *args], timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--compare-maria', action='store_true')
    parser.add_argument('--profile-name', default='Maria Silva Santos', help='Nome ficticio para comparar o perfil editado')
    parser.add_argument('--image', action='store_true')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', args.name):
        parser.error('Use um nome simples para a evidencia')
    activity = adb('shell', 'dumpsys', 'activity', 'activities').decode('utf-8', errors='replace')
    top = [line for line in activity.splitlines() if 'topResumedActivity=' in line]
    if not any('br.ufjf.wifitoken/' in line for line in top):
        raise SystemExit('O app TCC nao esta em primeiro plano; captura recusada para preservar outras telas.')
    output = args.output_dir.resolve()
    if any((output / (args.name + suffix)).exists() for suffix in ('.json', '.xml', '.png')):
        parser.error('Evidencia ja existe; use outro nome ou diretorio.')
    output.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    adb('shell', 'rm', '-f', '/data/local/tmp/local/tmp/tcc-ui-fast.xml')
    dump_result = adb('shell', 'uiautomator', 'runtest', '/system/framework/android.test.runner.jar',
                      '/system/framework/android.test.base.jar', '/data/local/tmp/tcc-ui.jar', '-c', 'lab.UiDump')
    if b'OK (1 test)' not in dump_result or b'aborted' in dump_result or b'shortMsg' in dump_result:
        raise SystemExit('Falha na captura UI; nenhum XML antigo sera usado: ' + dump_result.decode('utf-8', errors='replace'))
    raw = adb('exec-out', 'cat', '/data/local/tmp/local/tmp/tcc-ui-fast.xml').decode('utf-8')
    nodes = [n.attrib for n in ET.fromstring(raw).iter('node')]
    tokens = sorted({a.get('text', '') for a in nodes if re.fullmatch('[0-9a-f]{64}', a.get('text', ''))})
    ended = datetime.now(timezone.utc)
    report = {'uiDumpValid': True, 'startedUtc': started.isoformat(), 'endedUtc': ended.isoformat(),
              'tokenFingerprints': [hashlib.sha256(t.encode()).hexdigest() for t in tokens]}
    if args.compare_maria:
        sys.path.insert(0, str(ROOT / 'server'))
        from token_validator import generate_token, get_token_window_start
        profile = (args.profile_name, '15/05/1995', '12345678901')
        report['fictionalProfileName'] = args.profile_name
        report['crossedWindowDuringCapture'] = get_token_window_start(started) != get_token_window_start(ended)
        report['matchesPython'] = len(tokens) == 1 and tokens[0] == generate_token(*profile, started)
        report['windowStartUtc'] = get_token_window_start(started).isoformat()
    def redact(text):
        return re.sub('[0-9a-f]{64}', '[TOKEN_MASCARADO]', text)
    (output / (args.name + '.xml')).write_text(redact(raw), encoding='utf-8')
    (output / (args.name + '.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.image:
        # Imagem original: somente app com cadastro ficticio; nao modificar evidencia.
        (output / (args.name + '.png')).write_bytes(adb('exec-out', 'screencap', '-p'))
    for a in nodes:
        if a.get('text') or a.get('content-desc') or a.get('class') == 'android.widget.EditText':
            print(redact(json.dumps({k: a.get(k) for k in ('class', 'text', 'content-desc', 'bounds', 'focused')}, ensure_ascii=False)))
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    main()
