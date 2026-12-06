import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from migrationtool.core import load_export, inspect_export, create_backup, verify_backup
from migrationtool.export_metadata import file_references

class MetadataTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source.zip"
        self.chats = [
            {"id": "a", "project_id": "p1", "title": "A", "messages": [
                {"content": "file-secretprose", "metadata": {"attachments": [
                    {"id": "file-abc"}, {"id": "file-missing"}, {"id": "file-duplicate"}]}},
                {"content": {"parts": [{"asset_pointer": "file-service://file-image"}]}}]},
            {"id": "b", "project_id": "p2", "title": "B", "messages": [
                {"metadata": {"attachments": [{"id": "file-other"}]}}]},
            {"id": "c", "project_id": "p1", "project_name": "Prioritaire", "messages": []},
        ]
        with zipfile.ZipFile(self.source, "w") as z:
            z.writestr("conversations.json", json.dumps(self.chats))
            z.writestr("projects.json", json.dumps({"projects": [
                {"id": "p1", "name": "Projet A"}, {"id": "p2", "name": "Projet B"},
                {"id": "p2", "name": "Conflit"}]}))
            for name in ("file-abc-note.txt", "file-image.png", "file-other.txt",
                         "file-duplicate-one.txt", "file-duplicate-two.txt",
                         "file-secretprose.txt", "auth.json"):
                z.writestr("attachments/" + name, "synthetic")

    def test_project_resolution(self):
        a,b,c = load_export(self.source)
        self.assertEqual(a.project, "Projet A")
        self.assertEqual(b.project, "Non classé")
        self.assertEqual(c.project, "Prioritaire")

    def test_inventory(self):
        chats = load_export(self.source)
        self.assertNotIn("file-secretprose", file_references(chats[0]))
        report = inspect_export(self.source, chats)
        statuses = {r["file_id"]: r["status"] for r in report["conversations"][chats[0].key]}
        self.assertEqual(statuses, {"file-abc": "matched", "file-image": "matched",
                                    "file-duplicate": "ambiguous", "file-missing": "missing"})
        self.assertNotIn("attachments/auth.json", report["unassociated"])

    def test_selected_only(self):
        chats = load_export(self.source)
        archive = self.root / "backup.zip"
        create_backup(archive, chats[:1], linked_source=self.source)
        files = verify_backup(archive)["files"]
        self.assertIn("linked_attachments/attachments/file-abc-note.txt", files)
        self.assertIn("linked_attachments/attachments/file-image.png", files)
        self.assertFalse(any("file-other" in k or "file-duplicate" in k or "account/original" in k for k in files))
        with zipfile.ZipFile(archive) as z:
            report = json.loads(z.read("linked_attachments/index.json"))
        self.assertEqual(set(report["conversations"]), {chats[0].key})

    def test_conflicting_modes(self):
        with self.assertRaises(ValueError):
            create_backup(self.root / "invalid.zip", load_export(self.source)[:1],
                          original=self.source, linked_source=self.source)

    def test_embedded_project_metadata(self):
        path = self.root / "embedded.json"
        path.write_text(json.dumps({"conversations": self.chats, "projects": [{"id": "p1", "name": "Intégré"}]}), encoding="utf-8")
        self.assertEqual(load_export(path)[0].project, "Intégré")

if __name__ == "__main__":
    unittest.main()
