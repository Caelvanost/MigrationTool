import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from migrationtool.core import create_backup
from migrationtool.account_migration import compare_accounts
from migrationtool.codex_portable import key

class AccountMigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def capture(self, label, rows, sessions, with_state=True, creator=True):
        root = self.root / label
        root.mkdir()
        (root / "sessions").mkdir()
        for filename, value in sessions.items():
            (root / "sessions" / filename).write_text(value, encoding="utf-8")
        if with_state:
            with closing(sqlite3.connect(root / "state_5.sqlite")) as db:
                db.execute("CREATE TABLE threads(id TEXT PRIMARY KEY, project_id TEXT, archived INTEGER" +
                           (", creator_account_id TEXT" if creator else "") + ")")
                db.executemany("INSERT INTO threads VALUES (" + ("?,?,?,?" if creator else "?,?,?") + ")",
                               rows if creator else [r[:3] for r in rows])
                db.execute("CREATE TABLE projects(id TEXT PRIMARY KEY)")
                db.executemany("INSERT INTO projects VALUES (?)", [(p,) for p in sorted({r[1] for r in rows}) if p])
                db.commit()
            with closing(sqlite3.connect(root / "memories_1.sqlite")) as db:
                db.execute("CREATE TABLE stage1_outputs(thread_id TEXT, raw_memory TEXT)")
                db.executemany("INSERT INTO stage1_outputs VALUES (?,?)", [(r[0], "private memory") for r in rows])
                db.commit()
        output = self.root / (label + ".zip")
        create_backup(output, [], codex=root)
        return output

    def test_compare_and_privacy(self):
        a = self.capture("a", [("thread-a","p1",0,"old-account"),("thread-b","p1",0,None),
                               ("thread-c","p1",0,"old-account"),("thread-d","p1",0,"old-account")],
                         {"one.jsonl.zst":"old", "two.jsonl":"same"})
        b = self.capture("b", [("thread-a","p2",1,"new-account"),("thread-b","p1",0,None),
                               ("thread-d","p1",0,"old-account"),("thread-e","p2",0,"new-account")],
                         {"one.jsonl.zst":"changed", "three.jsonl":"new"})
        originals = (a.read_bytes(), b.read_bytes())
        out = self.root / "report.json"
        report = compare_accounts(a,b,out)
        threads = report["state"]["threads"]
        self.assertEqual((threads["before"],threads["after"],threads["missing"],threads["added"]), (4,4,1,1))
        self.assertEqual(threads["missing_refs"], [key("thread-c")])
        self.assertEqual(threads["project_id"]["changed"], 1)
        self.assertEqual(threads["archived"]["changed"], 1)
        self.assertEqual(threads["creator_metadata"]["creator_account_id"], {"status":"available","same":1,"changed":1,"unknown":1})
        self.assertEqual(report["files"]["sessions"]["changed"],1)
        self.assertEqual(report["files"]["sessions"]["missing"],1)
        self.assertEqual(report["memory"]["stage1_outputs"]["missing"],1)
        self.assertEqual(report["visibility"], "not_measured")
        data = out.read_text(encoding="utf-8")
        for value in ("old-account","new-account","private memory","thread-c","one.jsonl"):
            self.assertNotIn(value,data)
        self.assertEqual(originals, (a.read_bytes(), b.read_bytes()))
        with self.assertRaises(FileExistsError):
            compare_accounts(a,b,out)

    def test_missing_database_is_unknown_not_zero(self):
        a = self.capture("a", [("t","p",0,None)], {"a.jsonl":"a"})
        b = self.capture("b", [], {"a.jsonl":"a"}, with_state=False)
        r = compare_accounts(a,b,self.root/"report.json")
        self.assertEqual(r["state"]["threads"]["status"],"unavailable")
        self.assertEqual(r["files"]["sessions"]["retained"],1)

    def test_missing_creator_column(self):
        a = self.capture("a", [("t","p",0,None)], {"a.jsonl":"a"}, creator=False)
        b = self.capture("b", [("t","p",0,None)], {"a.jsonl":"a"})
        r = compare_accounts(a,b,self.root/"report.json")
        self.assertEqual(r["state"]["threads"]["creator_metadata"]["creator_account_id"]["status"],"unavailable")

    def test_technical_files_and_auxiliary_catalogs(self):
        def capture(label, ids, config):
            root = self.root / label
            (root / "sqlite").mkdir(parents=True)
            (root / ".codex-global-state.json").write_text(config, encoding="utf-8")
            (root / "session_index.jsonl").write_text("same", encoding="utf-8")
            (root / "skills").mkdir()
            (root / "skills" / "private-name.md").write_text(config, encoding="utf-8")
            with closing(sqlite3.connect(root / "sqlite" / "codex.db")) as db:
                db.execute("CREATE TABLE local_thread_catalog(thread_id TEXT, title TEXT)")
                db.executemany("INSERT INTO local_thread_catalog VALUES (?,?)",
                               [(tid, "private title") for tid in ids])
                db.commit()
            archive = self.root / (label + ".zip")
            create_backup(archive, [], codex=root)
            return archive
        a = capture("a", ["private-thread", "retained"], "private-before")
        b = capture("b", ["retained", "new"], "private-after")
        out = self.root / "report.json"
        report = compare_accounts(a, b, out)
        self.assertIn("codex/.codex-global-state.json", report["technical_files"]["changed"])
        self.assertIn("codex/session_index.jsonl", report["technical_files"]["unchanged"])
        self.assertEqual(report["technical_files"]["unlisted_changed"], 1)
        catalog = report["catalogs"]["codex.db"]["local_thread_catalog"]
        self.assertEqual((catalog["before"], catalog["after"], catalog["retained"]), (2, 2, 1))
        self.assertEqual(report["catalogs"]["codex-dev.db"]["local_thread_catalog"]["status"], "unavailable")
        self.assertEqual(report["catalogs"]["codex.db"]["thread_timeline_ledger"]["status"], "unavailable")
        for value in ("private-before", "private-after", "private-thread", "private title", "private-name"):
            self.assertNotIn(value, out.read_text(encoding="utf-8"))

    def test_same_file_and_live_directory_refused(self):
        a = self.capture("a", [], {"a.jsonl":"a"})
        b = self.capture("b", [], {"a.jsonl":"b"})
        with self.assertRaises(ValueError):
            compare_accounts(a,a,self.root/"report.json")
        live = self.root/".codex"
        live.mkdir()
        with self.assertRaises(ValueError):
            compare_accounts(a,b,live/"report.json")
        self.assertFalse((live/"report.json").exists())

if __name__ == "__main__":
    unittest.main()
