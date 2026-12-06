import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from migrationtool.core import load_export, create_backup, verify_backup, restore_backup

FIXTURE = [{"id": "test", "title": "Projet / test", "project_name": "Test", "current_node": "b",
            "mapping": {"a": {"parent": None, "message": {"author": {"role": "user"}, "content": {"parts": ["Bonjour <script>"]}}},
                        "b": {"parent": "a", "message": {"author": {"role": "assistant"}, "content": {"parts": ["Réponse"]}}},
                        "c": {"parent": "a", "message": {"content": {"parts": ["Autre branche"]}}}}}]

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "conversations.json"
        self.source.write_text(json.dumps(FIXTURE), encoding="utf-8")

    def test_roundtrip(self):
        chats = load_export(self.source)
        self.assertIn("Réponse", chats[0].transcript())
        self.assertNotIn("Autre branche", chats[0].transcript())
        archive = self.root / "backup.zip"
        manifest = create_backup(archive, chats)
        self.assertEqual(verify_backup(archive), manifest)
        destination = self.root / "restored"
        restore_backup(archive, destination)
        raw = next((destination / "projects").rglob("conversations/*.json"))
        self.assertEqual(json.loads(raw.read_text(encoding="utf-8")), FIXTURE[0])
        page = next(destination.rglob("*.html")).read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", page)
        with self.assertRaises(FileExistsError):
            restore_backup(archive, destination)
        with self.assertRaises(FileExistsError):
            create_backup(archive, chats)

    def test_codex_secret_exclusion(self):
        codex = self.root / "codex"
        (codex / "sessions").mkdir(parents=True)
        (codex / "sessions" / "session.jsonl").write_text("{}", encoding="utf-8")
        (codex / "sessions" / "auth.json").write_text("private", encoding="utf-8")
        (codex / "auth.json").write_text("private", encoding="utf-8")
        (codex / "config.toml").write_text("secret", encoding="utf-8")
        manifest = create_backup(self.root / "backup.zip", [], codex=codex)
        self.assertIn("codex/sessions/session.jsonl", manifest["files"])
        self.assertFalse(any("auth.json" in k or "config.toml" in k for k in manifest["files"]))

    def test_zip_input_and_attachments(self):
        source = self.root / "source.zip"
        with zipfile.ZipFile(source, "w") as z:
            z.writestr("conversations-000.json", json.dumps(FIXTURE))
            z.writestr("attachments/file-one.txt", "asset")
        manifest = create_backup(self.root / "backup.zip", load_export(source), original=source, attachments=True)
        self.assertIn("account/attachments/attachments/file-one.txt", manifest["files"])

    def test_reject_traversal(self):
        source = self.root / "malicious.zip"
        with zipfile.ZipFile(source, "w") as z:
            z.writestr("../bad.txt", "bad")
            z.writestr("conversations.json", json.dumps(FIXTURE))
        with self.assertRaises(ValueError):
            load_export(source)

    def test_tampering(self):
        source = self.root / "backup.zip"
        create_backup(source, load_export(self.source))
        bad = self.root / "bad.zip"
        with zipfile.ZipFile(source) as a, zipfile.ZipFile(bad, "w") as b:
            for name in a.namelist():
                data = a.read(name)
                b.writestr(name, b"x" * len(data) if name == "index.json" else data)
        with self.assertRaises(ValueError):
            verify_backup(bad)
        with self.assertRaises(ValueError):
            restore_backup(bad, self.root / "failed")
        self.assertFalse((self.root / "failed").exists())

if __name__ == "__main__":
    unittest.main()
