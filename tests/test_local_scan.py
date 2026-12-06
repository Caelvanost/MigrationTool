import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from migrationtool.local_scan import scan_local, save_scan, scan_root

class LocalScanTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "private-home"
        self.home.mkdir()
        self.local = self.home / "Local"
        self.roaming = self.home / "Roaming"
        self.env = {"LOCALAPPDATA": str(self.local), "APPDATA": str(self.roaming)}

    def file(self, path, text="synthetic"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_inventory_no_content_or_private_names(self):
        self.file(self.home / ".codex" / "sessions" / "private-thread.jsonl.zst")
        self.file(self.home / ".codex" / "state_5.sqlite")
        self.file(self.home / ".codex" / "auth.json")
        self.file(self.home / ".codex" / "browser" / "hidden.json")
        self.file(self.local / "OpenAI" / "private-project.json")
        self.file(self.local / "OpenAI" / "Network" / "Cookies")
        self.file(self.local / "OpenAI" / "IndexedDB" / "secret.ldb")
        self.file(self.local / "Google" / "Chrome" / "User Data" / "Default" / "private.json")
        # No file open/read permitted during scan.
        with patch.object(Path, "open", side_effect=AssertionError("content read")):
            report = scan_local(home=self.home, env=self.env)
        rows = {r["source"]: r for r in report["sources"]}
        self.assertEqual(rows["codex"]["counts"]["jsonl_zstd"], 1)
        self.assertEqual(rows["codex"]["counts"]["known_codex_database"], 1)
        self.assertEqual(rows["local/OpenAI"]["counts"], {"json": 1})
        self.assertEqual(report["browsers"][0]["status"], "present")
        self.assertFalse(report["browsers"][0]["profiles_scanned"])
        rendered = json.dumps(report)
        for private in ("private-home", "private-thread", "private-project", "synthetic", "hidden.json"):
            self.assertNotIn(private, rendered)

    def test_windows_package_candidates_only(self):
        self.file(self.local / "Packages" / "OpenAI.ChatGPT-abc" / "LocalState" / "data.db")
        self.file(self.local / "Packages" / "Unrelated" / "LocalState" / "other.json")
        report = scan_local(home=self.home, env=self.env)
        rows = [r for r in report["sources"] if r["source"].startswith("windows_chatgpt_package/")]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["counts"], {"database_candidate": 1})
        self.assertNotIn("abc", json.dumps(report))

    def test_depth_and_symlinks(self):
        root = self.home / "root"
        self.file(root / "file.json")
        self.file(self.home / "outside" / "secret.json")
        try:
            (root / "link").symlink_to(self.home / "outside", target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks not available")
        row = scan_root("fixture", root)
        self.assertEqual(row["counts"], {"json": 1})
        self.assertEqual(row["excluded"], 1)
        self.assertEqual(scan_root("fixture", root / "link")["status"], "excluded_link_or_nonlocal")

    def test_save_exclusive_and_outside_codex(self):
        output = self.root / "report.json"
        with patch.dict("os.environ", self.env, clear=False), patch("migrationtool.local_scan.scan_local", return_value={"schema":1,"sources":[]}):
            save_scan(output)
            with self.assertRaises(FileExistsError):
                save_scan(output)
            codex = self.home / ".codex"
            codex.mkdir()
            with self.assertRaises(ValueError):
                save_scan(codex / "report.json")

if __name__ == "__main__":
    unittest.main()
