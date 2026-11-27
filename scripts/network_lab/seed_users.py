"""Reproducible fictional enrollment seed. Never overwrites existing users."""
import argparse
from datetime import date
import html
import json
from pathlib import Path
import random

COURSES = ('01', '02', '03')  # Fictional course/shift codes, not an official catalog.


def profiles():
    rng = random.Random(2050)
    first = ['Ana', 'Bruno', 'Camila', 'Daniel', 'Elisa', 'Felipe', 'Gabriela', 'Henrique', 'Isabela', 'Joao']
    middle = ['Almeida', 'Barbosa', 'Costa', 'Dias', 'Ferreira', 'Gomes', 'Lima', 'Martins']
    last = ['Oliveira', 'Pereira', 'Ribeiro', 'Santos', 'Silva', 'Souza']
    records, used = [], set()
    for course in COURSES:
        for sequence in range(1, 11):
            name = f'{rng.choice(first)} {rng.choice(middle)} {rng.choice(last)}'
            # Dates already accepted by today's app; only enrollment is in 2050.
            birth = date(rng.randint(1998, 2007), rng.randint(1, 12), rng.randint(1, 28))
            while True:
                digits = [rng.randrange(10) for _ in range(9)]
                for size in (9, 10):
                    remainder = sum(n * weight for n, weight in zip(digits, range(size + 1, 1, -1))) % 11
                    digits.append(0 if remainder < 2 else 11 - remainder)
                cpf = ''.join(map(str, digits))
                if cpf not in used:
                    used.add(cpf)
                    break
            records.append(dict(matricula=f'2050{course}{sequence:03d}', nome=name, cpf=cpf, data_nascimento=birth.isoformat()))
    return records


def populate(db, records):
    inserted = existing = 0
    db.start_transaction()
    try:
        with db.cursor(dictionary=True) as cursor:
            for user in records:
                cursor.execute('SELECT matricula,nome,cpf,data_nascimento FROM usuarios WHERE matricula=%s OR cpf=%s FOR UPDATE', (user['matricula'], user['cpf']))
                matches = cursor.fetchall()
                if matches:
                    expected = dict(user)
                    actual = dict(matches[0])
                    actual['data_nascimento'] = str(actual['data_nascimento'])
                    if len(matches) != 1 or actual != expected:
                        raise RuntimeError(f"Conflito na matricula {user['matricula']}; nenhum cadastro desta execucao sera alterado.")
                    existing += 1
                else:
                    cursor.execute('INSERT INTO usuarios (matricula,nome,cpf,data_nascimento) VALUES (%s,%s,%s,%s)', tuple(user[key] for key in ('matricula', 'nome', 'cpf', 'data_nascimento')))
                    inserted += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return inserted, existing


def export(records, destination):
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'usuarios-2050.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    rows = ''
    for user in records:
        birth = date.fromisoformat(user['data_nascimento']).strftime('%d/%m/%Y')
        rows += '<tr>' + ''.join(f'<td>{html.escape(value)}</td>' for value in (user['matricula'], user['matricula'][4:6], user['nome'], user['cpf'], birth)) + '</tr>'
    document = '''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Usuarios ficticios 2050</title>
<style>body{font:16px/1.5 Segoe UI,sans-serif;margin:35px}table{border-collapse:collapse}th,td{padding:10px;border:1px solid #ccd}th{background:#edf3fa}</style>
<h1>Usuarios ficticios — ingresso 2050</h1><p>30 perfis sinteticos reproduziveis. Cursos/turnos 01, 02 e 03 sao codigos ficticios, sem correspondencia oficial. CPF gerado para testes, sem vinculo conhecido com pessoas reais.</p>
<p>Matricula: <b>2050 + CC + SSS</b>. Sequencial 001 a 010 por curso/turno. Exemplo: <b>205001001</b>.</p>
<p>No app, preencha nome, CPF e nascimento exatamente como na tabela. Na rede Wi-Fi, use a matricula como identidade e o token atual como senha. Nao use o CPF como senha.</p>
<p>Somente o ano de ingresso foi simulado como 2050. Datas de nascimento permanecem anteriores a hoje para permitir testes no app atual; o relogio do servidor nao foi alterado.</p>
<table><tr><th>Matricula / identidade</th><th>Curso/turno</th><th>Nome no app</th><th>CPF ficticio</th><th>Nascimento</th></tr>'''
    (destination / 'usuarios-2050.html').write_text(document + rows + '</table></html>', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Insert into the isolated lab; otherwise export only.')
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[2] / 'docs/fixtures/2050')
    args = parser.parse_args()
    records = profiles()
    if args.apply:
        if not Path('/opt/wifi-token/.isolated-network-lab').is_file():
            raise SystemExit('Requer o laboratorio isolado /opt/wifi-token.')
        import mysql.connector
        with mysql.connector.connect(user='root', unix_socket='/run/mysqld/mysqld.sock', database='wifi_token_lab', autocommit=True) as db:
            inserted, existing = populate(db, records)
        print(f'Inseridos: {inserted}; ja existentes e identicos: {existing}. Demais usuarios preservados.')
    export(records, args.output)
    print(f'Perfis ficticios: {args.output / "usuarios-2050.html"}')


if __name__ == '__main__':
    main()
