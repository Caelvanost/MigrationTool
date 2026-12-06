import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from migrationtool.core import create_backup, restore_backup, verify_backup
from migrationtool.codex_backup import snapshot_sqlite

class CodexBackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.codex = self.root / ".codex"
        self.codex.mkdir()

    def test_wal_snapshot_without_touching_source(self):
        db = self.codex / "memories_1.sqlite"
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA wal_autocheckpoint=0")
            conn.execute("CREATE TABLE memories (text TEXT)")
            conn.commit()
            conn.execute("INSERT INTO memories VALUES ('synthetic WAL record')")
            conn.commit()
            wal = db.with_name(db.name + "-wal")
            self.assertTrue(wal.exists())
            before = {p.name: p.read_bytes() for p in (db, wal)}
            out = self.root / "backup.zip"
            m = create_backup(out, [], codex=self.codex)
            self.assertEqual(m["codex"]["sqlite_databases"], 1)
            self.assertFalse(any("memory" in w.lower() or "stockage de mémoire" in w for w in m["warnings"]))
            self.assertEqual(before, {p.name: p.read_bytes() for p in (db, wal)})
            restored = self.root / "restored"
            restore_backup(out, restored)
            with closing(sqlite3.connect(restored / "codex" / db.name)) as saved:
                self.assertEqual(saved.execute("SELECT text FROM memories").fetchall(), [("synthetic WAL record",)])
            self.assertNotIn("codex/" + wal.name, m["files"])

    def test_allowlist_counts_and_secrets(self):
        for folder, name in (("sessions", "rollout.jsonl"), ("archived_sessions", "old.jsonl"),
                             (".chatgpt-projects", "project.json"), ("rules", "default.rules"),
                             ("generated_images", "image.png"), ("skills", "SKILL.md"),
                             ("cache", "unwanted.json")):
            path = self.codex / folder / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("synthetic", encoding="utf-8")
        for name in ("auth.json", "config.toml", "cap_sid", ".codex-global-state.json", "session_index.jsonl"):
            (self.codex / name).write_text("synthetic", encoding="utf-8")
        (self.codex / "sessions" / "auth.json").write_text("synthetic")
        archive = self.root / "backup.zip"
        m = create_backup(archive, [], codex=self.codex)
        self.assertEqual(m["codex"]["session_files"], 1)
        self.assertEqual(m["codex"]["archived_session_files"], 1)
        self.assertEqual(m["codex"]["project_files"], 1)
        self.assertFalse(any("auth.json" in k or "config.toml" in k or "cap_sid" in k or "cache/" in k for k in m["files"]))
        self.assertIn("codex/.codex-global-state.json", m["files"])
        self.assertEqual(verify_backup(archive), m)
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(json.loads(z.read("codex_inventory.json"))["counts"], m["codex"])

    def test_runtime_directory_rejected(self):
        runtime = self.root / "OpenAI" / "Codex"
        (runtime / "bin").mkdir(parents=True)
        (runtime / "runtimes").mkdir()
        for kwargs in ({"codex": runtime}, {"documents": runtime}):
            with self.assertRaises(ValueError):
                create_backup(self.root / "backup.zip", [], **kwargs)

    def test_corrupt_database_aborts(self):
        (self.codex / "state_5.sqlite").write_bytes(b"not a database")
        output = self.root / "backup.zip"
        with self.assertRaises(ValueError):
            create_backup(output, [], codex=self.codex)
        self.assertFalse(output.exists())

    def test_nested_codex_databases_and_table_inventory(self):
        folder = self.codex / "sqlite"
        folder.mkdir()
        with closing(sqlite3.connect(folder / "codex.db")) as a, closing(sqlite3.connect(folder / "codex-dev.db")) as b:
            for conn in (a, b):
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA wal_autocheckpoint=0")
                conn.execute("CREATE TABLE example (value TEXT)")
                conn.execute("INSERT INTO example VALUES ('private synthetic row')")
                conn.commit()
            for name in ("logs_2.sqlite", "queue_1.sqlite", "auth.json"):
                (self.codex / name).write_bytes(b"excluded")
            archive = self.root / "backup.zip"
            m = create_backup(archive, [], codex=self.codex)
            self.assertEqual(m["codex"]["sqlite_databases"], 2)
            self.assertFalse(any("logs_2" in k or "queue_1" in k or "auth.json" in k or k.endswith(("-wal", "-shm")) for k in m["files"]))
            with zipfile.ZipFile(archive) as z:
                inventory = json.loads(z.read("codex_inventory.json"))
            self.assertEqual(inventory["databases"], [
                {"path": "codex/sqlite/codex-dev.db", "tables": ["example"]},
                {"path": "codex/sqlite/codex.db", "tables": ["example"]}])
            self.assertNotIn("private synthetic row", json.dumps(inventory))
            restored = self.root / "restored"
            restore_backup(archive, restored)
            for name in ("codex.db", "codex-dev.db"):
                with closing(sqlite3.connect(restored / "codex" / "sqlite" / name)) as saved:
                    self.assertEqual(saved.execute("SELECT value FROM example").fetchall(), [("private synthetic row",)])

    def test_compressed_session_count(self):
        for folder in ("sessions", "archived_sessions"):
            (self.codex / folder).mkdir()
            (self.codex / folder / "rollout.jsonl.zst").write_bytes(b"synthetic compressed file")
            (self.codex / folder / "old.jsonl").write_bytes(b"{}")
        m = create_backup(self.root / "backup.zip", [], codex=self.codex)
        self.assertEqual(m["codex"]["session_files"], 2)
        self.assertEqual(m["codex"]["archived_session_files"], 2)
        self.assertEqual(m["codex"]["other_files"], 0)
        self.assertFalse(any("Aucun fichier de session" in w for w in m["warnings"]))

    def test_unrecognized_db_not_copied(self):
        folder = self.codex / "sqlite"
        folder.mkdir()
        (folder / "unknown.sqlite").write_bytes(b"synthetic")
        (self.codex / "sessions").mkdir()
        m = create_backup(self.root / "backup.zip", [], codex=self.codex)
        self.assertNotIn("codex/sqlite/unknown.sqlite", m["files"])
        self.assertTrue(any("non reconnue" in w for w in m["warnings"]))

if __name__ == "__main__":
    unittest.main()
