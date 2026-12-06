import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from scripts import supervise_bot as service
from bot.process_lock import ProcessLock


class SupervisorTests(unittest.TestCase):
    def test_control_defaults_and_pause_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'control.json'
            with patch.object(service, 'CONTROL', path):
                self.assertTrue(service.enabled())
                path.write_text('{"enabled":false}', encoding='utf-8')
                self.assertFalse(service.enabled())
                path.write_text('broken', encoding='utf-8')
                self.assertFalse(service.enabled())
                path.write_text('{"enabled":true}', encoding='utf-8')
                self.assertTrue(service.enabled())

    def test_existing_bot_is_detected_without_termination(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(service, 'RUNTIME', Path(folder)):
            with ProcessLock(Path(folder) / 'bot.lock'):
                self.assertTrue(service.bot_lock_busy())
            self.assertFalse(service.bot_lock_busy())

    def test_pause_stops_only_owned_child(self):
        child = Mock()
        child.poll.return_value = None
        service.stop_child(child)
        child.terminate.assert_called_once()
        child.wait.assert_called_once_with(timeout=10)
        child.kill.assert_not_called()
        service.stop_child(None)

    def test_status_is_written_without_credentials(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'status.json'
            with patch.object(service, 'STATUS', path):
                service.status(state='running', restarts=2)
            result = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(result['restarts'], 2)
            self.assertIn('updated_at', result)
            self.assertNotIn('token', result)
