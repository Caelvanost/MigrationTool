import tempfile
import unittest
import zipfile
from pathlib import Path
from migrationtool.core import create_backup, parse_conversations, verify_backup
from migrationtool.differential import create_differential, rebuild_full, restore_differential

class DifferentialTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "base.zip"
        self.latest = self.root / "latest.zip"
        self.delta = self.root / "delta.zip"
        a = [{"id": "a", "title": "A", "messages": [{"content": "old"}]},
             {"id": "b", "title": "B", "messages": []}]
        b = [{"id": "a", "title": "A", "messages": [{"content": "new"}]},
             {"id": "c", "title": "C", "messages": []}]
        create_backup(self.base, parse_conversations(a, "source"))
        create_backup(self.latest, parse_conversations(b, "source"))

    def test_roundtrip(self):
        result = create_differential(self.base, self.latest, self.delta)
        self.assertGreater(result["removed"], 0)
        self.assertGreater(result["changed"], 0)
        self.assertGreater(result["unchanged"], 0)
        recovered = self.root / "recovered.zip"
        rebuild_full(self.base, self.delta, recovered)
        self.assertEqual(verify_backup(recovered), verify_backup(self.latest))
        restore_differential(self.base, self.delta, self.root / "restored")
        self.assertTrue((self.root / "restored" / "manifest.json").is_file())
        with self.assertRaises(FileExistsError):
            rebuild_full(self.base, self.delta, recovered)

    def test_wrong_base(self):
        create_differential(self.base, self.latest, self.delta)
        output = self.root / "wrong.zip"
        with self.assertRaises(ValueError):
            rebuild_full(self.latest, self.delta, output)
        self.assertFalse(output.exists())

    def test_tampering(self):
        create_differential(self.base, self.latest, self.delta)
        corrupt = self.root / "corrupt.zip"
        with zipfile.ZipFile(self.delta) as source, zipfile.ZipFile(corrupt, "w") as target:
            for name in source.namelist():
                data = source.read(name)
                target.writestr(name, data + b"x" if name.startswith("payload/") else data)
        with self.assertRaises(ValueError):
            rebuild_full(self.base, corrupt, self.root / "broken.zip")
        self.assertFalse((self.root / "broken.zip").exists())

    def test_empty_delta(self):
        result = create_differential(self.base, self.base, self.delta)
        self.assertEqual(result["changed"], 0)
        output = self.root / "same.zip"
        rebuild_full(self.base, self.delta, output)
        self.assertEqual(verify_backup(output), verify_backup(self.base))

if __name__ == "__main__":
    unittest.main()
