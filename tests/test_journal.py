import json
import tempfile
import unittest
from pathlib import Path
from bot.journal import Journal, IntegrityError, verify


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = Journal(self.tmp.name)
        self.log.append('case1', 'knowledge', 'received')
        self.log.append('case1', 'knowledge', 'answered')

    def test_valid_chain_and_export(self):
        rows = self.log.read()
        self.assertEqual(rows[1]['prev_hash'], rows[0]['hash'])
        self.assertEqual(len(rows[0]['hash']), 64)
        self.assertIn('prev_hash', self.log.export().read_text(encoding='utf-8-sig'))

    def test_transient_windows_replace_lock(self):
        from unittest.mock import patch
        original = Path.replace
        attempts = []
        def replace(path, destination):
            attempts.append(1)
            if len(attempts) < 3: raise PermissionError('temporary sharing violation')
            return original(path, destination)
        with patch.object(Path, 'replace', replace):
            self.log.append('case2', 'knowledge', 'received')
        self.assertEqual(len(attempts), 3)
        self.assertEqual(len(self.log.read()), 3)

    def test_change(self):
        rows = self.log.read()
        rows[0]['category'] = 'tampered'
        self.log.path.write_text(''.join(json.dumps(row)+'\n' for row in rows), encoding='utf-8')
        with self.assertRaises(IntegrityError): self.log.read()
        with self.assertRaises(IntegrityError): self.log.append('x', 'unknown', 'received')

    def test_truncation(self):
        row = self.log.path.read_text(encoding='utf-8').splitlines()[0]
        self.log.path.write_text(row+'\n', encoding='utf-8')
        with self.assertRaises(IntegrityError): self.log.read()

    def test_reordering(self):
        lines = self.log.path.read_text(encoding='utf-8').splitlines()
        self.log.path.write_text('\n'.join(reversed(lines))+'\n', encoding='utf-8')
        with self.assertRaises(IntegrityError): self.log.read()

    def test_malformed(self):
        self.log.path.write_text('{broken', encoding='utf-8')
        with self.assertRaises(IntegrityError): self.log.read()

    def test_deleted_file(self):
        self.log.path.unlink()
        with self.assertRaises(IntegrityError): self.log.read()

    def test_missing_checkpoint(self):
        self.log.checkpoint.unlink()
        with self.assertRaises(IntegrityError): self.log.read()
