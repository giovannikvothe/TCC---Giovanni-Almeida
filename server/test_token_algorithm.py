import unittest
import hashlib
import io
import os
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
from datetime import datetime, timedelta, timezone

from token_validator import (
    apply_caesar_cipher,
    generate_token,
    get_matching_token_window,
    get_validation_times,
    get_token_window_expiration,
    js_iso_now_utc,
    pad_end_cycle,
    record_token_usage,
    token_matches_user_data,
    validate_token,
    get_db_config,
    get_token_grace_seconds,
    get_token_replay_protection_enabled,
    main,
)


class FakeReplayCursor:
    def __init__(self, connection):
        self.connection = connection
        self.result = None
        self.closed = False

    def execute(self, query, params=None):
        normalized_query = " ".join(query.lower().split())
        params = params or ()

        if normalized_query.startswith("delete from tokens"):
            cutoff = params[0]
            self.connection.tokens = {
                token_hash: row
                for token_hash, row in self.connection.tokens.items()
                if not row.get("expires_at") or row["expires_at"] >= cutoff
            }
            self.result = None
            return

        if normalized_query.startswith("select nome, cpf, data_nascimento"):
            if not self.connection.autocommit:
                self.connection.in_transaction = True
            self.result = self.connection.user
            return

        if normalized_query.startswith("select id from tokens"):
            self.result = [self.connection.tokens[value] for value in params if value in self.connection.tokens]
            return

        if normalized_query.startswith("insert into tokens"):
            matricula, token_hash, created_at, expires_at, used_at = params
            row = {
                "id": self.connection.next_id,
                "matricula": matricula,
                "token_hash": token_hash,
                "created_at": created_at,
                "expires_at": expires_at,
                "used_at": used_at,
                "is_revoked": False,
            }
            self.connection.next_id += 1
            self.connection.tokens[token_hash] = row
            self.result = None
            return

        if normalized_query.startswith("update tokens"):
            matricula, expires_at, used_at, row_id = params
            for row in self.connection.tokens.values():
                if row["id"] == row_id:
                    row["matricula"] = matricula
                    row["expires_at"] = expires_at
                    row["used_at"] = used_at
                    break
            self.result = None
            return

        raise AssertionError(f"Query inesperada no fake: {query}")

    def fetchone(self):
        return self.result

    def fetchall(self):
        return self.result

    def close(self):
        self.closed = True


class FakeReplayConnection:
    def __init__(self):
        self.tokens = {}
        self.next_id = 1
        self.transactions = 0
        self.commits = 0
        self.rollbacks = 0
        self.autocommit = False
        self.in_transaction = False
        self.closed = False
        self.user = {'nome': 'Maria Silva Santos', 'cpf': '12345678901', 'data_nascimento': '1995-05-15'}

    def cursor(self, dictionary=False):
        self.dictionary = dictionary
        return FakeReplayCursor(self)

    def start_transaction(self, isolation_level=None):
        if self.in_transaction:
            raise RuntimeError('Transaction already in progress')
        self.in_transaction = True
        self.transactions += 1

    def commit(self):
        self.in_transaction = False
        self.commits += 1

    def rollback(self):
        self.in_transaction = False
        self.rollbacks += 1

    def close(self):
        self.closed = True


class TokenAlgorithmTests(unittest.TestCase):
    fixed_time = datetime(2026, 7, 26, 16, 34, 45, 123000, tzinfo=timezone.utc)

    def test_js_iso_timestamp_matches_javascript_shape(self):
        self.assertEqual(
            js_iso_now_utc(self.fixed_time),
            "2026-07-26T16:34:45.123Z",
        )

    def test_caesar_cipher_adds_ten_minute_window_timestamp(self):
        self.assertEqual(
            apply_caesar_cipher("rlumabcdsou", "11122233344", self.fixed_time),
            "smvocdfgvsy20260726T163000000Z",
        )

    def test_generates_known_token_vectors(self):
        self.assertEqual(
            generate_token(
                "Rafael Souza Lima",
                "09/03/2001",
                "11122233344",
                self.fixed_time,
            ),
            "e21e8096a1d2f1a3cf597107ffc9a86311afd851629cb9da89bbed6134d9189b",
        )
        self.assertEqual(
            generate_token(
                "Maria Silva Santos",
                "15/05/1995",
                "12345678901",
                self.fixed_time,
            ),
            "8fbc1447e763070a82709a491e88be7137b954a00fa4c0c40a2e97daed7bd551",
        )

    def test_validation_accepts_previous_window_inside_grace_period(self):
        token_from_previous_window = generate_token(
            "Rafael Souza Lima",
            "09/03/2001",
            "11122233344",
            datetime(2026, 7, 26, 16, 29, 55, tzinfo=timezone.utc),
        )

        self.assertTrue(
            token_matches_user_data(
                "Rafael Souza Lima",
                "09/03/2001",
                "11122233344",
                token_from_previous_window,
                datetime(2026, 7, 26, 16, 30, 10, tzinfo=timezone.utc),
                grace_seconds=30,
            )
        )

    def test_validation_rejects_previous_window_outside_grace_period(self):
        token_from_previous_window = generate_token(
            "Rafael Souza Lima",
            "09/03/2001",
            "11122233344",
            datetime(2026, 7, 26, 16, 29, 55, tzinfo=timezone.utc),
        )

        self.assertFalse(
            token_matches_user_data(
                "Rafael Souza Lima",
                "09/03/2001",
                "11122233344",
                token_from_previous_window,
                datetime(2026, 7, 26, 16, 31, 0, tzinfo=timezone.utc),
                grace_seconds=30,
            )
        )

    def test_matching_token_window_returns_accepted_window_start(self):
        token = generate_token(
            "Rafael Souza Lima",
            "09/03/2001",
            "11122233344",
            self.fixed_time,
        )

        self.assertEqual(
            get_matching_token_window(
                "Rafael Souza Lima",
                "09/03/2001",
                "11122233344",
                token,
                self.fixed_time,
            ),
            datetime(2026, 7, 26, 16, 30, tzinfo=timezone.utc),
        )

    def test_replay_protection_records_first_use_and_rejects_reuse(self):
        db = FakeReplayConnection()
        token = generate_token(
            "Rafael Souza Lima",
            "09/03/2001",
            "11122233344",
            self.fixed_time,
        )
        window_start = get_matching_token_window(
            "Rafael Souza Lima",
            "09/03/2001",
            "11122233344",
            token,
            self.fixed_time,
        )

        self.assertTrue(
            record_token_usage(
                db,
                "202012345",
                token,
                window_start,
                self.fixed_time,
                grace_seconds=30,
            )
        )
        self.assertFalse(
            record_token_usage(
                db,
                "202012345",
                token,
                window_start,
                self.fixed_time,
                grace_seconds=30,
            )
        )
        self.assertEqual(db.commits, 1)
        self.assertEqual(db.rollbacks, 1)

    def test_token_window_expiration_includes_grace_period(self):
        self.assertEqual(
            get_token_window_expiration(
                datetime(2026, 7, 26, 16, 30, tzinfo=timezone.utc),
                grace_seconds=30,
            ),
            datetime(2026, 7, 26, 16, 40, 30, tzinfo=timezone.utc),
        )

    def test_validation_times_include_next_window_near_boundary(self):
        validation_times = get_validation_times(
            datetime(2026, 7, 26, 16, 39, 45, tzinfo=timezone.utc),
            grace_seconds=30,
        )

        self.assertEqual(len(validation_times), 2)
        self.assertEqual(
            [time.minute for time in validation_times],
            [39, 49],
        )

    def test_pad_end_cycle_matches_javascript_padend_behavior(self):
        self.assertEqual(pad_end_cycle("a", 3, "xyz"), "axy")
        self.assertEqual(pad_end_cycle("ab", 3, "xyz"), "abx")
        self.assertEqual(pad_end_cycle("abc", 3, "xyz"), "abc")

    def test_full_name_requires_at_least_two_parts(self):
        with self.assertRaises(ValueError):
            generate_token("Rafael", "09/03/2001", "11122233344", self.fixed_time)


class ValidatorIntegrationBoundaryTests(unittest.TestCase):
    now = datetime(2026, 7, 26, 16, 34, tzinfo=timezone.utc)

    def setUp(self):
        self.environment = patch.dict(os.environ, {'TOKEN_GRACE_SECONDS': '30', 'TOKEN_REPLAY_PROTECTION': '1'})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.db = FakeReplayConnection()
        self.token = generate_token('Maria Silva Santos', '15/05/1995', '12345678901', self.now)

    def connect(self, **config):
        self.assertTrue(config['autocommit'])
        self.assertEqual(config['time_zone'], '+00:00')
        self.db.autocommit = config['autocommit']
        return self.db

    def test_full_validation_does_not_start_nested_transaction_and_rejects_replay(self):
        with patch('token_validator.mysql.connector.connect', side_effect=self.connect):
            self.assertTrue(validate_token('999000001', self.token, self.now))
            self.assertFalse(validate_token('999000001', self.token.upper(), self.now))
        fingerprint = hashlib.sha256(self.token.encode('ascii')).hexdigest()
        self.assertIn(fingerprint, self.db.tokens)
        self.assertNotIn(self.token, self.db.tokens)
        self.assertTrue(self.db.closed)

    def test_legacy_used_or_revoked_tokens_remain_rejected_after_upgrade(self):
        self.db.tokens[self.token] = {'id': 1, 'used_at': None, 'is_revoked': True}
        with patch('token_validator.mysql.connector.connect', side_effect=self.connect):
            self.assertFalse(validate_token('999000001', self.token, self.now))

    def test_unknown_user_is_rejected(self):
        self.db.user = None
        with patch('token_validator.mysql.connector.connect', side_effect=self.connect):
            self.assertFalse(validate_token('999000001', self.token, self.now))
        self.assertTrue(self.db.closed)

    def test_malformed_requests_are_rejected_before_database_access(self):
        with patch('token_validator.mysql.connector.connect') as connect:
            for identity, token in [(None, self.token), ('abc', self.token), ('9' * 21, self.token),
                                    ('999000001', None), ('999000001', 'g' * 64), ('9\n', self.token)]:
                self.assertFalse(validate_token(identity, token, self.now))
            connect.assert_not_called()

    def test_database_failure_rejects_without_logging_secrets(self):
        with patch('token_validator.mysql.connector.connect', side_effect=RuntimeError(self.token)), redirect_stderr(io.StringIO()) as output:
            self.assertFalse(validate_token('999000001', self.token, self.now))
        self.assertNotIn(self.token, output.getvalue())

    def test_commit_failure_is_rejected(self):
        with patch('token_validator.mysql.connector.connect', side_effect=self.connect), \
             patch.object(self.db, 'commit', side_effect=RuntimeError('commit failed')), redirect_stderr(io.StringIO()):
            self.assertFalse(validate_token('999000001', self.token, self.now))
        self.assertEqual(self.db.rollbacks, 1)

    def test_bad_replay_configuration_does_not_disable_protection(self):
        with patch.dict(os.environ, {'TOKEN_REPLAY_PROTECTION': 'flase'}):
            with self.assertRaises(ValueError):
                get_token_replay_protection_enabled()
            with patch('token_validator.mysql.connector.connect') as connect, redirect_stderr(io.StringIO()):
                self.assertFalse(validate_token('999000001', self.token, self.now))
                connect.assert_not_called()

    def test_grace_bounds_are_explicit(self):
        for value in ('-1', '300', 'invalid'):
            with patch.dict(os.environ, {'TOKEN_GRACE_SECONDS': value}), self.assertRaises(ValueError):
                get_token_grace_seconds()

    def test_previous_window_expires_after_exact_grace_boundary(self):
        previous = generate_token('Maria Silva Santos', '1995-05-15', '12345678901',
                                  datetime(2026, 7, 26, 16, 29, tzinfo=timezone.utc))
        for micros, accepted in [(0, True), (1, False)]:
            self.assertEqual(token_matches_user_data('Maria Silva Santos', '1995-05-15', '12345678901', previous,
                             datetime(2026, 7, 26, 16, 30, 30, micros, tzinfo=timezone.utc), 30), accepted)

    def test_future_window_starts_at_exact_grace_boundary(self):
        profile = ('Maria Silva Santos', '1995-05-15', '12345678901')
        start = datetime(2026, 7, 26, 16, 30, tzinfo=timezone.utc)
        token = generate_token(*profile, start)
        for delta, accepted in [(timedelta(seconds=30, microseconds=1), False),
                                (timedelta(seconds=30), True),
                                (timedelta(seconds=29, microseconds=999999), True)]:
            with self.subTest(delta=delta):
                # Comparacao pura: replay nao pode mascarar o limite temporal.
                self.assertEqual(token_matches_user_data(*profile, token, start - delta, 30), accepted)

    def test_zero_grace_accepts_only_the_current_window(self):
        profile = ('Maria Silva Santos', '1995-05-15', '12345678901')
        start = datetime(2026, 7, 26, 16, 30, tzinfo=timezone.utc)
        token = generate_token(*profile, start)
        for now, accepted in [(start - timedelta(microseconds=1), False),
                              (start, True),
                              (start + timedelta(seconds=600, microseconds=-1), True),
                              (start + timedelta(seconds=600), False)]:
            with self.subTest(now=now):
                self.assertEqual(token_matches_user_data(*profile, token, now, 0), accepted)

    def test_radius_env_accepts_exported_attributes_without_password_in_argv(self):
        with patch.dict(os.environ, {'USER_NAME': '"999000001"', 'USER_PASSWORD': f'"{self.token}"'}), \
             patch('sys.argv', ['token_validator.py', '--radius-env']), \
             patch('token_validator.validate_token', return_value=True) as validate, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(), 0)
        validate.assert_called_once_with('999000001', self.token)
        self.assertEqual(output.getvalue().strip(), 'Reply-Message := "Token valido"')

    def test_cleartext_control_password_is_not_accepted_as_user_input(self):
        with patch.dict(os.environ, {'USER_NAME': '999000001', 'USER_PASSWORD': '', 'CLEARTEXT_PASSWORD': self.token}), \
             patch('sys.argv', ['token_validator.py', '--radius-env']), redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 1)


if __name__ == "__main__":
    unittest.main()
