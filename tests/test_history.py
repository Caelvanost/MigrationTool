import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from migrationtool.history import History

class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "journal.sqlite3"
        self.history = History(self.path)

    def test_read_does_not_create(self):
        self.assertEqual(self.history.entries(), [])
        self.history.clear()
        self.assertFalse(self.path.exists())

    def test_persistence_and_clear(self):
        self.history.append("backup", True)
        self.history.append("restore", False)
        rows = History(self.path).entries()
        self.assertEqual([r[1:] for r in rows], [("restore", "failure"), ("backup", "success")])
        self.assertEqual(len(rows[0]), 3)
        self.history.clear()
        self.assertEqual(self.history.entries(), [])

    def test_invalid_operation(self):
        with self.assertRaises(ValueError):
            self.history.append("secret/path.txt", True)
        self.assertFalse(self.path.exists())

    def test_bound(self):
        with patch("migrationtool.history.LIMIT", 2):
            for op in ("backup", "verify", "restore"):
                self.history.append(op, True)
            self.assertEqual([r[1] for r in self.history.entries()], ["restore", "verify"])

if __name__ == "__main__":
    unittest.main()
