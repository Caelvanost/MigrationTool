import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from migrationtool.core import create_backup, Conversation
from migrationtool.project_library import ProjectLibrary
from migrationtool.handover import create_handover, digest_file

class HandoverTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_project_scope_and_integrity(self):
        archive = self.root / "backup.zip"
        create_backup(archive, [
            Conversation("a"*64, "First", "Selected", {"messages":[]}, "fixture"),
            Conversation("b"*64, "Private other project", "Other", {"messages":[]}, "fixture"),
        ])
        before = archive.read_bytes()
        lib = ProjectLibrary(archive)
        self.addCleanup(lib.close)
        project = next(k for k,v in lib.projects.items() if v == "ChatGPT — Selected")
        dest = self.root / "handover"
        report = create_handover(lib, project, dest, ["Conversation"])
        self.assertEqual(len(report["sources"]), 1)
        self.assertEqual(report["goal_count"], 0)
        source = report["sources"][0]
        self.assertEqual(source["title"], "First")
        self.assertEqual(digest_file(dest / source["path"])["sha256"], source["sha256"])
        self.assertNotIn("Private other project", (dest / "INDEX.json").read_text(encoding="utf-8"))
        self.assertTrue((dest / "PROMPT.md").is_file())
        self.assertEqual(before, archive.read_bytes())
        with self.assertRaises(FileExistsError):
            create_handover(lib, project, dest)
        live = self.root / ".codex"
        live.mkdir()
        with self.assertRaises(ValueError):
            create_handover(lib, project, live / "handover")
        with self.assertRaises(ValueError):
            create_handover(lib, project, self.root / "invalid", ["Fichier"])

    def test_codex_goals_and_historical_instructions(self):
        codex = self.root / ".codex"
        project = codex / ".chatgpt-projects" / "p"
        project.mkdir(parents=True)
        (project / "AGENTS.md").write_text("Historical instructions", encoding="utf-8")
        (project / "asset.pdf").write_bytes(b"fixture")
        with closing(sqlite3.connect(codex / "state_5.sqlite")) as db:
            db.executescript("CREATE TABLE projects(id TEXT,name TEXT); INSERT INTO projects VALUES('p','Example'); CREATE TABLE threads(id TEXT,title TEXT,project_id TEXT); INSERT INTO threads VALUES('t','Thread','p');")
            db.commit()
        with closing(sqlite3.connect(codex / "goals_1.sqlite")) as db:
            db.executescript("CREATE TABLE thread_goals(thread_id TEXT,objective TEXT,status TEXT); INSERT INTO thread_goals VALUES('t','Historical goal','active');")
            db.commit()
        archive = self.root / "backup.zip"
        create_backup(archive, [], codex=codex)
        lib = ProjectLibrary(archive)
        self.addCleanup(lib.close)
        group = next(k for k,v in lib.projects.items() if v == "Codex — Example")
        dest = self.root / "handover"
        report = create_handover(lib, group, dest)
        self.assertEqual(report["goal_count"], 1)
        self.assertEqual(json.loads((dest / "GOALS.json").read_text(encoding="utf-8"))[0]["objective"], "Historical goal")
        self.assertEqual(len(report["sources"]), 1)
        self.assertIn("Historical instructions", (dest / report["sources"][0]["path"]).read_text(encoding="utf-8"))
        self.assertFalse(any(dest.rglob("*.pdf")))
        self.assertIn("non vérifiées", (dest / "PROMPT.md").read_text(encoding="utf-8"))

    def test_failed_export_cleans_new_directory(self):
        archive = self.root / "backup.zip"
        create_backup(archive, [Conversation("a"*64, "First", "P", {"messages":[]}, "fixture")])
        lib = ProjectLibrary(archive)
        self.addCleanup(lib.close)
        project = next(iter(lib.projects))
        def fail(*args):
            raise OSError("synthetic failure")
        lib.export = fail
        dest = self.root / "handover"
        with self.assertRaises(OSError):
            create_handover(lib, project, dest)
        self.assertFalse(dest.exists())

if __name__ == "__main__":
    unittest.main()
