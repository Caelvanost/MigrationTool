import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from migrationtool.core import create_backup
from migrationtool.codex_schema import diagnose_backup

class SchemaTests(unittest.TestCase):
    def test_structure_without_data_and_old_count_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            codex = root / ".codex"
            (codex / "sessions").mkdir(parents=True)
            (codex / "sessions" / "private-id.jsonl.zst").write_bytes(b"compressed")
            db = codex / "state_5.sqlite"
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("CREATE TABLE projects (id INTEGER PRIMARY KEY)")
                conn.execute("CREATE TABLE threads (id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES projects(id), message TEXT DEFAULT 'sensitive-default')")
                conn.execute("INSERT INTO threads VALUES (1,NULL,'sensitive-row')")
                conn.commit()
            archive = root / "backup.zip"
            create_backup(archive, [], codex=codex)
            before = archive.read_bytes()
            out = root / "schema.json"
            report = diagnose_backup(archive, out)
            self.assertEqual(report["session_files"]["sessions"]["jsonl_zst"], 1)
            tables = {t["name"]: t for t in report["databases"][0]["tables"]}
            self.assertEqual(tables["threads"]["foreign_keys"][0]["table"], "projects")
            self.assertEqual(tables["threads"]["columns"][0]["primary_key_order"], 1)
            data = out.read_text(encoding="utf-8")
            self.assertNotIn("sensitive-row", data)
            self.assertNotIn("sensitive-default", data)
            self.assertNotIn("private-id", data)
            self.assertEqual(before, archive.read_bytes())
            with self.assertRaises(FileExistsError):
                diagnose_backup(archive, out)

    def test_no_codex_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "empty.zip"
            output = Path(tmp) / "schema.json"
            create_backup(archive, [])
            with self.assertRaises(ValueError):
                diagnose_backup(archive, output)
            self.assertFalse(output.exists())

if __name__ == "__main__":
    unittest.main()
