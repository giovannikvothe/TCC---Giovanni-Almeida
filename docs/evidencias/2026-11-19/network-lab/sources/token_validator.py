#!/usr/bin/env python3
"""Validador experimental de tokens. Dados pessoais nao sao chaves secretas."""

import argparse
import hashlib
import hmac
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name('.env'), override=False)

TOKEN_WINDOW_SECONDS = 600
DEFAULT_REPLAY_PROTECTION = True
DIGIT_TO_WORD = dict(enumerate(('zero', 'um', 'dois', 'tres', 'quatro',
                                'cinco', 'seis', 'sete', 'oito', 'nove')))


def as_utc_datetime(current_time=None):
    now = current_time if current_time is not None else datetime.now(timezone.utc)
    return now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now.astimezone(timezone.utc)


def get_db_port():
    port = int(os.getenv('DB_PORT', '3306'))
    if not 1 <= port <= 65535:
        raise ValueError('DB_PORT invalida')
    return port


def get_db_config():
    return {
        'host': os.getenv('DB_HOST', '127.0.0.1'),
        'user': os.getenv('DB_USER', 'radius'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'radius'),
        'port': get_db_port(),
        'charset': 'utf8mb4',
        'time_zone': '+00:00',
        'connection_timeout': 5,
        # A consulta de usuario nao pode deixar uma transacao aberta antes do replay.
        'autocommit': True,
    }


def normalize_grace_seconds(value):
    grace = int(value)
    if not 0 <= grace < TOKEN_WINDOW_SECONDS // 2:
        raise ValueError('TOKEN_GRACE_SECONDS deve estar entre 0 e 299')
    return grace


def get_token_grace_seconds():
    return normalize_grace_seconds(os.getenv('TOKEN_GRACE_SECONDS', '30'))


def get_env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip().lower()
    if value in ('1', 'true', 'yes', 'on'):
        return True
    if value in ('0', 'false', 'no', 'off'):
        return False
    raise ValueError(f'{name} deve ser um booleano valido')


def get_token_replay_protection_enabled():
    return get_env_bool('TOKEN_REPLAY_PROTECTION', DEFAULT_REPLAY_PROTECTION)


def digit_to_word(digit):
    return DIGIT_TO_WORD.get(int(digit), 'zero')


def pad_end_cycle(value, length, fill):
    needed = max(0, length - len(value))
    return value + (fill * (needed // len(fill) + 1))[:needed]


def js_iso_now_utc(current_time=None):
    return as_utc_datetime(current_time).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def get_token_window_start(current_time=None):
    now = as_utc_datetime(current_time)
    epoch = int(now.timestamp() // TOKEN_WINDOW_SECONDS) * TOKEN_WINDOW_SECONDS
    return datetime.fromtimestamp(epoch, timezone.utc)


def get_validation_times(current_time=None, grace_seconds=None):
    now = as_utc_datetime(current_time)
    grace = get_token_grace_seconds() if grace_seconds is None else normalize_grace_seconds(grace_seconds)
    elapsed = (now - get_token_window_start(now)).total_seconds()
    candidates = [now]
    if grace and elapsed <= grace:
        candidates.append(now - timedelta(seconds=TOKEN_WINDOW_SECONDS))
    if grace and TOKEN_WINDOW_SECONDS - elapsed <= grace:
        candidates.append(now + timedelta(seconds=TOKEN_WINDOW_SECONDS))
    return candidates


def normalize_user_inputs(full_name, birth_date, cpf):
    if not all(isinstance(value, str) for value in (full_name, birth_date, cpf)):
        raise ValueError('Dados pessoais devem ser texto')
    if len(full_name) > 255:
        raise ValueError('Nome muito longo')
    name = unicodedata.normalize('NFKD', full_name.strip().lower())
    name = re.sub(r'[\u0300-\u036f]', '', name)
    name = re.sub(r"[-'\u2019]", '', name)
    parts = name.split()
    if len(parts) < 2 or any(not re.fullmatch('[a-z]+', part) for part in parts):
        raise ValueError('Informe nome e sobrenome com letras latinas')

    birth = birth_date.strip()
    if re.fullmatch(r'[0-9]{4}', birth):
        year = int(birth)
        date(year, 1, 1)
    else:
        if re.fullmatch(r'[0-9]{2}/[0-9]{2}/[0-9]{4}', birth):
            day, month, year = map(int, birth.split('/'))
        elif re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', birth):
            year, month, day = map(int, birth.split('-'))
        else:
            raise ValueError('Data de nascimento invalida')
        date(year, month, day)

    if not re.fullmatch(r'[0-9.\-\s]+', cpf):
        raise ValueError('CPF invalido')
    digits = re.sub('[^0-9]', '', cpf)
    if len(digits) != 11:
        raise ValueError('CPF deve ter 11 digitos')
    return parts, str(year).zfill(4), digits


def apply_caesar_cipher(value, cpf, current_time=None):
    shifted = ''.join(chr(97 + (ord(char) - 97 + int(digit)) % 26)
                      for char, digit in zip(value, cpf))
    timestamp = get_token_window_start(current_time).strftime('%Y%m%dT%H%M%S') + '000Z'
    return shifted + timestamp


def generate_token(full_name, birth_date, cpf, current_time=None):
    parts, year, digits = normalize_user_inputs(full_name, birth_date, cpf)
    year_word = pad_end_cycle(digit_to_word(year[-1]), 6, 'abcdef')
    surname = pad_end_cycle(parts[1][:3], 3, 'xyz')
    combined = parts[0][0] + parts[0][-1] + year_word + surname
    payload = apply_caesar_cipher(combined, digits, current_time)
    return hashlib.sha256(payload.encode('ascii')).hexdigest()


def get_matching_token_window(full_name, birth_date, cpf, provided_token, current_time=None, grace_seconds=None):
    if not isinstance(provided_token, str) or not re.fullmatch('[0-9a-fA-F]{64}', provided_token):
        return None
    for candidate in get_validation_times(current_time, grace_seconds):
        generated = generate_token(full_name, birth_date, cpf, candidate)
        if hmac.compare_digest(generated, provided_token.lower()):
            return get_token_window_start(candidate)
    return None


def token_matches_user_data(full_name, birth_date, cpf, provided_token, current_time=None, grace_seconds=None):
    return get_matching_token_window(full_name, birth_date, cpf, provided_token,
                                     current_time, grace_seconds) is not None


def get_token_window_expiration(window_start, grace_seconds=None):
    grace = get_token_grace_seconds() if grace_seconds is None else normalize_grace_seconds(grace_seconds)
    return as_utc_datetime(window_start) + timedelta(seconds=TOKEN_WINDOW_SECONDS + grace)


def mysql_datetime(value):
    return as_utc_datetime(value).replace(tzinfo=None)


def get_user_data(matricula, db_connection):
    cursor = db_connection.cursor(dictionary=True)
    try:
        cursor.execute('SELECT nome, cpf, data_nascimento FROM usuarios WHERE matricula = %s', (matricula,))
        result = cursor.fetchone()
        if not result:
            return None
        birth = result['data_nascimento']
        return result['nome'], birth if isinstance(birth, str) else birth.isoformat(), result['cpf']
    finally:
        cursor.close()


def record_token_usage(db_connection, matricula, provided_token, window_start, current_time=None, grace_seconds=None):
    now = as_utc_datetime(current_time)
    expires_at = get_token_window_expiration(window_start, grace_seconds)
    token = provided_token.lower()
    fingerprint = hashlib.sha256(token.encode('ascii')).hexdigest()
    cursor = None
    try:
        db_connection.start_transaction(isolation_level='READ COMMITTED')
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute('DELETE FROM tokens WHERE expires_at IS NOT NULL AND expires_at < %s',
                       (mysql_datetime(now),))
        # Aceita registros legados sem reabrir a possibilidade de uso apos atualizar.
        cursor.execute('SELECT id FROM tokens WHERE token_hash IN (%s, %s) FOR UPDATE',
                       (fingerprint, token))
        if cursor.fetchall():
            db_connection.rollback()
            return False
        cursor.execute('''INSERT INTO tokens
                          (matricula, token_hash, created_at, expires_at, used_at, is_revoked)
                          VALUES (%s, %s, %s, %s, %s, FALSE)''',
                       (matricula, fingerprint, mysql_datetime(now),
                        mysql_datetime(expires_at), mysql_datetime(now)))
        db_connection.commit()
        return True
    except mysql.connector.IntegrityError:
        db_connection.rollback()
        return False
    except Exception as error:
        db_connection.rollback()
        print(f'Falha no registro anti-replay ({type(error).__name__})', file=sys.stderr)
        return False
    finally:
        if cursor is not None:
            cursor.close()


def validate_token(matricula, provided_token, current_time=None, enforce_replay_protection=None):
    if not isinstance(matricula, str) or not re.fullmatch('[0-9]{1,20}', matricula):
        return False
    if not isinstance(provided_token, str) or not re.fullmatch('[0-9a-fA-F]{64}', provided_token):
        return False
    db = None
    try:
        now = as_utc_datetime(current_time)
        grace = get_token_grace_seconds()
        replay = (get_token_replay_protection_enabled() if enforce_replay_protection is None
                  else enforce_replay_protection)
        db = mysql.connector.connect(**get_db_config())
        user_data = get_user_data(matricula, db)
        if not user_data:
            return False
        window = get_matching_token_window(*user_data, provided_token, now, grace)
        if window is None:
            return False
        return not replay or record_token_usage(db, matricula, provided_token, window, now, grace)
    except Exception as error:
        print(f'Falha na validacao ({type(error).__name__})', file=sys.stderr)
        return False
    finally:
        if db is not None:
            db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--radius-env', action='store_true')
    parser.add_argument('matricula', nargs='?')
    parser.add_argument('token', nargs='?')
    args = parser.parse_args()
    if args.radius_env:
        # shell_escape=yes pode incluir aspas nos valores exportados.
        matricula = os.getenv('USER_NAME', '').strip('"')
        token = os.getenv('USER_PASSWORD', '').strip('"')
    else:
        matricula, token = args.matricula, args.token
    accepted = validate_token(matricula, token)
    if args.radius_env:
        print('Reply-Message := "Token valido"' if accepted else 'Reply-Message := "Token invalido"')
    else:
        print('Access-Accept' if accepted else 'Access-Reject')
    return 0 if accepted else 1


if __name__ == '__main__':
    sys.exit(main())
