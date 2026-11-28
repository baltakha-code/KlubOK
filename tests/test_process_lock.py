import tempfile
import unittest
from pathlib import Path
from bot.process_lock import ProcessLock, AlreadyRunning

class ProcessLockTests(unittest.TestCase):
    def test_second_instance_denied_and_release(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bot.lock'
            with ProcessLock(path):
                with self.assertRaises(AlreadyRunning):
                    with ProcessLock(path):pass
            with ProcessLock(path):pass
