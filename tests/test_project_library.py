import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from migrationtool.core import create_backup, Conversation
from migrationtool.project_library import ProjectLibrary

class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_codex_projects_search_and_export(self):
        codex = self.root / ".codex"
        project = codex / ".chatgpt-projects" / "p"
        project.mkdir(parents=True)
        (project / "AGENTS.md").write_text("Instructions", encoding="utf-8")
        (project / "asset.pdf").write_bytes(b"synthetic pdf")
        with closing(sqlite3.connect(codex / "state_5.sqlite")) as db:
            db.executescript("CREATE TABLE projects(id TEXT,name TEXT); INSERT INTO projects VALUES('p','Démo'); CREATE TABLE threads(id TEXT,title TEXT,project_id TEXT); INSERT INTO threads VALUES('t','Échange','p'); CREATE TABLE project_roots(project_id TEXT,path TEXT); INSERT INTO project_roots VALUES('p','local folder');")
            db.commit()
        folder = codex / "sessions"
        folder.mkdir()
        (folder / "test.jsonl").write_text("\n".join(map(json.dumps, [
            {"type":"session_meta","payload":{"id":"t"}},
            {"type":"response_item","payload":{"type":"message","role":"user","content":[{"type":"input_text","text":"réponse test"}]}}
        ])), encoding="utf-8")
        archive = self.root / "backup.zip"
        create_backup(archive, [], codex=codex)
        before = archive.read_bytes()
        lib = ProjectLibrary(archive)
        self.addCleanup(lib.close)
        group = next(p for p in lib.projects if lib.projects[p] == "Codex — Démo")
        results = lib.search(group, "reponse test", True)
        self.assertEqual(len(results), 1)
        entry = lib.entries[results[0]]
        self.assertEqual(entry.source, "Session JSONL/ZST")
        self.assertIn("réponse test", lib.preview(entry))
        self.assertEqual(lib.roots[group], ["local folder"])
        file = next(e for e in lib.entries if e.title == "asset.pdf")
        out = self.root / "copy.pdf"
        lib.export(file, out)
        self.assertEqual(out.read_bytes(), b"synthetic pdf")
        with self.assertRaises(FileExistsError):
            lib.export(file, out)
        with self.assertRaises(ValueError):
            lib.export(file, codex / "copy.pdf")
        self.assertEqual(before, archive.read_bytes())
        cache = lib.derived.parent
        lib.close()
        self.assertFalse(cache.exists())

    def test_chatgpt_project(self):
        chat = Conversation("a"*64, "Example", "My project", {"messages":[]}, "fixture")
        archive = self.root / "backup.zip"
        create_backup(archive, [chat])
        lib = ProjectLibrary(archive)
        self.addCleanup(lib.close)
        self.assertIn("ChatGPT — My project", lib.projects.values())
        self.assertEqual(len(lib.search(query="Example")), 1)

    def test_catalog_only_is_not_transcript(self):
        codex = self.root / ".codex"
        (codex / "sqlite").mkdir(parents=True)
        with closing(sqlite3.connect(codex / "sqlite" / "codex.db")) as db:
            db.execute("CREATE TABLE local_thread_catalog(thread_id TEXT,display_title TEXT)")
            db.execute("INSERT INTO local_thread_catalog VALUES('t','Catalogue seul')")
            db.commit()
        archive = self.root / "backup.zip"
        create_backup(archive, [], codex=codex)
        lib = ProjectLibrary(archive)
        self.addCleanup(lib.close)
        e = lib.entries[lib.search(query="Catalogue seul")[0]]
        self.assertEqual(e.category, "Catalogue")
        self.assertFalse(e.path)
        self.assertIn("non garanti", lib.preview(e))

if __name__ == "__main__":
    unittest.main()
