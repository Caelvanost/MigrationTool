import json
import tempfile
import unittest
from pathlib import Path
from migrationtool.backup_profiles import save_backup_profile, load_backup_profile, run_backup_profile

class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.json"
        self.source.write_text(json.dumps([{"id": "a", "title": "A", "project_name": "A"},
                                           {"id": "b", "title": "B", "project_name": "B"}]), encoding="utf-8")
        self.settings = {"export": str(self.source), "codex": None, "documents": None,
                         "classification": None, "project": "A", "attachment_mode": "none"}

    def test_roundtrip(self):
        profile = self.root / "profile.json"
        save_backup_profile(profile, self.settings)
        self.assertEqual(load_backup_profile(profile), self.settings)
        result = run_backup_profile(load_backup_profile(profile), self.root / "backup.zip")
        self.assertEqual(result["conversations"], 1)
        with self.assertRaises(FileExistsError):
            save_backup_profile(profile, self.settings)

    def test_no_project_match(self):
        self.settings["project"] = "missing"
        with self.assertRaises(ValueError):
            run_backup_profile(self.settings, self.root / "backup.zip")

    def test_invalid_mode(self):
        self.settings["attachment_mode"] = "unknown"
        with self.assertRaises(ValueError):
            save_backup_profile(self.root / "profile.json", self.settings)

    def test_export_override(self):
        new = self.root / "new.json"
        new.write_text(json.dumps([{"id": "c", "project_name": "A", "title": "C"},
                                   {"id": "d", "project_name": "A", "title": "D"}]), encoding="utf-8")
        result = run_backup_profile(self.settings, self.root / "backup.zip", export_override=new)
        self.assertEqual(result["conversations"], 2)

if __name__ == "__main__":
    unittest.main()
