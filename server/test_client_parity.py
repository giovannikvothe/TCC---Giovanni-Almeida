import json
import shutil
import subprocess
import unittest
from datetime import datetime
from pathlib import Path

from token_validator import generate_token

ROOT = Path(__file__).resolve().parent.parent
VECTORS = json.loads((ROOT / 'test-vectors/token-vectors.json').read_text(encoding='utf-8'))


class ClientParityTests(unittest.TestCase):
    def test_shared_known_vectors(self):
        for vector in VECTORS['valid']:
            with self.subTest(vector=vector['name']):
                self.assertEqual(generate_token(vector['fullName'], vector['birthDate'], vector['cpf'],
                                                datetime.fromisoformat(vector['time'])), vector['token'])

    def test_shared_invalid_inputs(self):
        for vector in VECTORS['invalid']:
            with self.subTest(vector=vector):
                with self.assertRaises(ValueError):
                    generate_token(vector['fullName'], vector['birthDate'], vector['cpf'])

    @unittest.skipUnless(shutil.which('node'), 'Node.js necessario para comparar o cliente real')
    def test_actual_client_payload_matches_python_across_dates_and_names(self):
        profiles = [
            ('Maria Silva', '1995-05-15', '12345678901'),
            ('Anne-Marie D\'Avila', '29/02/2000', '98765432100'),
            ('Jo\u00e3o A', '01/01/2001', '12345678901'),
        ]
        times = ['2026-12-31T23:59:59.999Z', '2027-01-01T00:00:00Z', '2026-07-26T13:30:00-03:00']
        cases = [dict(fullName=name, birthDate=birth, cpf=cpf, time=time)
                 for name, birth, cpf in profiles for time in times]
        script = """
            import { buildTokenPayload } from './app/src/utils/tokenAlgorithm.js';
            import { createHash } from 'node:crypto';
            let input = '';
            for await (const chunk of process.stdin) input += chunk;
            const tokens = JSON.parse(input).map(v => createHash('sha256').update(
                buildTokenPayload(v.fullName, v.birthDate, v.cpf, new Date(v.time))).digest('hex'));
            process.stdout.write(JSON.stringify(tokens));
        """
        result = subprocess.run(['node', '--input-type=module', '-e', script], cwd=ROOT,
                                input=json.dumps(cases), capture_output=True, text=True, encoding='utf-8', timeout=20, check=True)
        expected = [generate_token(v['fullName'], v['birthDate'], v['cpf'], datetime.fromisoformat(v['time']))
                    for v in cases]
        self.assertEqual(json.loads(result.stdout), expected)
