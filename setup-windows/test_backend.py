"""Safety checks without installing packages or changing services."""
import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import backend


class BackendTests(unittest.TestCase):
    def test_physical_uses_script_shipped_with_assistant(self):
        with patch.object(Path, 'read_text', return_value='systemd\n'), patch.object(backend, 'require_lab'), patch.object(backend.subprocess, 'run', return_value=Mock(returncode=3)), patch.object(backend, 'run') as run:
            backend.execute(argparse.Namespace(action='physical', ap_ip='192.168.0.1'))
            script = Path(run.call_args.args[1])
            self.assertTrue(script.is_file())
            self.assertEqual(script, Path(backend.__file__).resolve().parent.parent / 'scripts/network_lab/stage_physical.py')
            self.assertNotEqual(script, backend.ROOT / 'scripts/network_lab/stage_physical.py')

    def test_refuses_unmarked_installation(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(backend, 'ROOT', Path(directory)):
            with self.assertRaisesRegex(RuntimeError, 'Instale primeiro'):
                backend.require_lab()

    def test_config_failure_does_not_expose_secret(self):
        result = Mock(returncode=1, stdout='secret = private', stderr='password')
        with patch.object(backend.subprocess, 'run', return_value=result):
            with self.assertRaises(RuntimeError) as error:
                backend.check_config(Path('/example'))
            self.assertNotIn('private', str(error.exception))
            self.assertNotIn('password', str(error.exception))

    def test_setup_refuses_running_assistant(self):
        with patch.object(Path, 'read_text', return_value='systemd\n'), patch.object(backend.subprocess, 'run', return_value=Mock(returncode=0)) as run:
            with self.assertRaisesRegex(RuntimeError, 'Pare o servidor'):
                backend.execute(argparse.Namespace(action='setup'))
            self.assertEqual(run.call_count, 1)

    def test_setup_refuses_external_radius(self):
        with patch.object(Path, 'read_text', return_value='systemd\n'), patch.object(backend.subprocess, 'run', side_effect=[Mock(returncode=3), Mock(returncode=0)]) as run:
            with self.assertRaisesRegex(RuntimeError, 'Existe um FreeRADIUS'):
                backend.execute(argparse.Namespace(action='setup'))
            self.assertEqual(run.call_count, 2)

    def test_stop_refuses_unowned_unit(self):
        with patch.object(Path, 'read_text', side_effect=['systemd\n', '# another service']), patch.object(Path, 'exists', return_value=True), patch.object(backend, 'require_lab'), patch.object(backend.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'ainda nao foi criado'):
                backend.execute(argparse.Namespace(action='stop'))
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
