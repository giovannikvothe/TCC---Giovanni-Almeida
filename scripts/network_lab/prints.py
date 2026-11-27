#!/usr/bin/env python3
"""Read-only, paginated display of recorded evidence for report screenshots.

This does not run tests. Dates and results come from the saved run and its logs.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'docs/evidencias/2026-11-03/network-lab'
TITLES = [
    'Ambiente e configuração do servidor',
    'Primeiro uso e bloqueio de reutilização',
    'Requisições concorrentes',
    'Falhas de banco e persistência do consumo',
    'EAP-TTLS/PAP e tentativa de reconexão',
    'Validação de CA e nome do servidor',
    'Resumo dos cenários de integração',
]
NAMES = ['ambiente', 'primeiro-uso-replay', 'concorrencia', 'falhas-banco',
         'ttls-reconexao', 'certificados', 'resumo']


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, default=DEFAULT)
    parser.add_argument('--step', type=int, choices=range(1, 8))
    parser.add_argument('--all', action='store_true', help='Print all pages without interaction')
    args = parser.parse_args()
    folder = args.evidence.resolve()
    manifest = json.loads((folder / 'SHA256SUMS.json').read_text(encoding='utf-8'))
    for name, expected in manifest.items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise SystemExit(f'Evidência ausente ou alterada: {name}. Nenhum resultado será apresentado.')
    report = json.loads((folder / 'results.json').read_text(encoding='utf-8'))
    cases = {row['case']: row for row in report['cases']}
    local = datetime.fromisoformat(report['started_utc']).astimezone(timezone(timedelta(hours=-3)))

    def details(name):
        return cases[name]['details']

    def excerpt(filename, predicate):
        lines = (folder / filename).read_text(encoding='utf-8').splitlines()
        selected = [line.strip() for line in lines if predicate(line.strip())]
        if not selected:
            raise ValueError(f'Trecho esperado não encontrado: {filename}')
        print(f'[{filename}]')
        for line in selected:
            print(textwrap.fill(line, width=96, subsequent_indent='  '))

    def show(step):
        print('TCC - EVIDÊNCIAS REGISTRADAS DO LABORATÓRIO')
        print(f'Ensaio: {local:%d/%m/%Y %H:%M:%S} (UTC-03) | Consulta de registros; sem nova execução')
        print(f'Integridade: {len(manifest)} arquivos conferidos com o manifesto SHA-256')
        source_label = folder.relative_to(ROOT).as_posix() if folder.is_relative_to(ROOT) else str(folder)
        print(f'Fonte: {source_label}/')
        print('-' * 96)
        print(f'{step}/7 - {TITLES[step - 1]}\n')
        if step == 1:
            print('[versions.txt]')
            print((folder / 'versions.txt').read_text(encoding='utf-8').strip())
            print()
            excerpt('L01-config-check.txt', lambda s: s == 'Configuration appears to be OK')
            excerpt('radius-sanitized.txt', lambda s: s == 'Ready to process requests')
            print('\nTopologia: PAP 127.0.0.1:18130; EAP 127.0.0.1:1812; banco local.')
        elif step == 2:
            for filename in ('L02-radtest.txt', 'L03-replay.txt'):
                excerpt(filename, lambda s: s.startswith(('Received Access-', 'Reply-Message')))
                print()
            data = details('L02-L03-first-use-replay-storage')
            print(f"[results.json] Linhas de uso: {data['rows']}; armazenamento SHA-256: {data['stored_sha256']}")
            print('A segunda requisição utiliza a mesma credencial já consumida.')
        elif step == 3:
            data = details('L04-concurrent-radius')
            print('[results.json -> L04-concurrent-radius.details.groups]')
            print('Grupo       Aceitações       Rejeições       Linhas persistidas')
            for index, row in enumerate(data['groups'], 1):
                print(f"{index:<12}{row['accept']:<17}{row['reject']:<16}{row['rows']}")
            print(f"\nRequisições independentes: {data['independent_requests']}")
            print('Cada grupo: oito processos radclient com a mesma credencial inédita.')
            print('Logs individuais: L04-0-0.txt até L04-4-7.txt.')
        elif step == 4:
            print('[results.json -> casos L07; tabela derivada dos resultados registrados]')
            print('Falha                         Durante a falha       Após restauração')
            for label, key, field, restored in [
                ('INSERT negado', 'L07-denied-insert', 'denied', 'after_restoring_privilege'),
                ('Banco indisponível', 'L07-database-down', 'unavailable', 'restored'),
                ('Senha SQL incorreta', 'L07-wrong-db-password', 'wrong_password', 'restored'),
            ]:
                data = details(key)
                print(f"{label:<30}{data[field]:<22}{data[restored]}")
            print('\nInterrupção                   Liberou acesso?       Linhas    Nova tentativa')
            for label, key in [('Antes do commit', 'L07-disconnect-before-commit'),
                               ('Após commit persistido', 'L07-disconnect-after-commit')]:
                data = details(key)
                accepted = 'Sim' if data['accepted_on_disconnect'] else 'Não'
                print(f"{label:<30}{accepted:<22}{data['rows_after_disconnect']:<10}{data['retry']}")
            print('\nCommit: conexão MariaDB real encerrada por instrumentação de teste.')
            print('Falha após persistir pode consumir a credencial sem conceder acesso.')
        elif step == 5:
            for filename in ('L08-ttls-valid-client.txt', 'L10-ttls-reconnect-client.txt'):
                excerpt(filename, lambda s: s.startswith(('CTRL-EVENT-EAP-SUCCESS', 'CTRL-EVENT-EAP-FAILURE')) or s in ('SUCCESS', 'FAILURE'))
                print()
            data = details('L08-L10-ttls-reconnect')
            print(f"[results.json] Primeira sessão: {data['ttls_pap']}; reconexão: {data['immediate_reconnect']}")
            print('Cliente eapol_test; TTLS/PAP com CA e nome de servidor configurados.')
            print('Reconexão com token consumido falha. Sem associação Wi-Fi ou DHCP.')
        elif step == 6:
            for label in ('ca', 'domain'):
                excerpt(f'L09-wrong-{label}-client.txt', lambda s: s.startswith('CTRL-EVENT-EAP-TLS-CERT-ERROR') or s == 'FAILURE')
                excerpt(f'L09-wrong-{label}-corrected-client.txt', lambda s: s == 'SUCCESS')
                data = details('L09-wrong-' + label)
                print(f"[results.json] Credencial interna enviada na falha: {data['inner_password_sent']}\n")
            print('A configuração corrigida autentica com a mesma credencial não consumida.')
        else:
            print('[results.json -> cases; APROVADO significa atender ao critério do cenário]')
            for row in report['cases']:
                status = 'APROVADO' if row['passed'] else 'FALHOU'
                print(f"{status:<11}{row['case']}")
            print(f"\nTotal registrado: {report['passed']}/{report['total']} cenários aprovados.")
            print('Limites temporais: relógio explícito do validador e banco real.')
            print('Escopo: autenticação em loopback; sem AP, DHCP, roaming ou Android na rede.')
        print('\n' + '-' * 96)
        print(f'Salvar captura: fig{step:02d}-{NAMES[step - 1]}.png')

    if args.all:
        for step in range(1, 8):
            show(step)
            print()
        return
    if args.step:
        show(args.step)
        return
    step = 1
    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        show(step)
        choice = input('\nTire o print. Enter: próxima | 1-7: escolher tela | q: sair: ').strip().lower()
        if choice == 'q' or (not choice and step == 7):
            break
        if not choice:
            step += 1
        elif choice in {str(n) for n in range(1, 8)}:
            step = int(choice)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f'Não foi possível consultar as evidências: {error}')
