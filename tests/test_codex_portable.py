import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
import zstandard
from migrationtool.core import create_backup
from migrationtool.codex_portable import prepare_migration, key, visible_message

class PortableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.codex = self.root / ".codex"
        self.codex.mkdir()

    def db(self, name, statements):
        with closing(sqlite3.connect(self.codex / name)) as conn:
            conn.executescript(statements)
            conn.commit()

    def test_roundtrip(self):
        self.db("state_5.sqlite", """
          CREATE TABLE projects(id TEXT PRIMARY KEY, name TEXT);
          INSERT INTO projects VALUES('p','Example');
          CREATE TABLE project_roots(project_id TEXT,path TEXT,position INTEGER);
          INSERT INTO project_roots VALUES('p','example',0);
          CREATE TABLE threads(id TEXT PRIMARY KEY,title TEXT,project_id TEXT,creator_account_id TEXT);
          INSERT INTO threads VALUES('t','Title','p','private-account');
        """)
        self.db("memories_1.sqlite", """
          CREATE TABLE stage1_outputs(thread_id TEXT, raw_memory TEXT,rollout_summary TEXT);
          INSERT INTO stage1_outputs VALUES('t','synthetic memory','synthetic summary');
        """)
        self.db("goals_1.sqlite", """
          CREATE TABLE thread_goals(thread_id TEXT,objective TEXT,status TEXT);
          INSERT INTO thread_goals VALUES('t','example goal','active');
        """)
        self.db("thread_history_1.sqlite", """
          CREATE TABLE thread_items(thread_id TEXT,item_json TEXT,rollout_ordinal INTEGER);
          INSERT INTO thread_items VALUES('t','{"type":"agentMessage","text":"answer"}',2);
          INSERT INTO thread_items VALUES('t','{"type":"userMessage","content":[{"type":"text","text":"question"}]}',1);
          INSERT INTO thread_items VALUES('t','{"type":"reasoning","text":"excluded reasoning"}',3);
        """)
        project = self.codex / ".chatgpt-projects" / "p"
        project.mkdir(parents=True)
        (project / "AGENTS.md").write_text("Example instructions", encoding="utf-8")
        folder = self.codex / "sessions"
        folder.mkdir()
        events = [{"type":"session_meta","payload":{"id":"t"}},
                  {"type":"response_item","payload":{"type":"message","role":"user","content":[{"type":"input_text","text":"rollout message"}]}}]
        (folder / "test.jsonl.zst").write_bytes(zstandard.ZstdCompressor().compress(("\n".join(map(json.dumps,events))+"\n").encode()))
        archive = self.root / "backup.zip"
        create_backup(archive, [], codex=self.codex)
        before = archive.read_bytes()
        dest = self.root / "migration"
        result = prepare_migration(archive, dest)
        c = result["counts"]
        self.assertEqual(c["projects"], 1)
        self.assertEqual(c["threads"], 1)
        self.assertEqual(c["memory_rows"], 1)
        self.assertEqual(c["history_messages"], 2)
        self.assertEqual(c["history_items_not_rendered"], 1)
        self.assertEqual(c["rollout_messages"], 1)
        self.assertEqual(c["instruction_files"], 1)
        history = (dest / "conversations" / (key("t")+".md")).read_text(encoding="utf-8")
        self.assertLess(history.index("question"), history.index("answer"))
        self.assertNotIn("excluded reasoning", history)
        self.assertIn("synthetic memory", (dest / "memories" / (key("t")+".md")).read_text(encoding="utf-8"))
        self.assertNotIn("private-account", (dest / "THREADS.json").read_text(encoding="utf-8"))
        self.assertTrue((dest / "projects" / key("p") / "AGENTS.md").exists())
        self.assertEqual(before, archive.read_bytes())
        with self.assertRaises(FileExistsError):
            prepare_migration(archive, dest)

    def test_unsupported_messages(self):
        self.assertIsNone(visible_message({"type":"message","role":"system","content":"not visible"}))
        self.assertIsNone(visible_message({"type":"function_call","role":"assistant","content":"not a chat"}))
        self.assertIsNone(visible_message({"type":"unknown","text":"unknown"}))

    def test_no_codex_cleanup(self):
        archive = self.root / "empty.zip"
        create_backup(archive, [])
        dest = self.root / "migration"
        with self.assertRaises(ValueError):
            prepare_migration(archive, dest)
        self.assertFalse(dest.exists())

if __name__ == "__main__":
    unittest.main()
