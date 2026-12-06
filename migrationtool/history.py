"""Opt-in local operation journal; no paths, titles, errors or secret values."""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

OPERATIONS = frozenset({"import", "backup", "verify", "restore", "compare", "delta",
                        "rebuild", "classification-save", "inspect", "profile-save",
                        "profile-run", "codex-schema", "prepare-migration", "account-compare", "library-open", "library-export", "library-handover", "local-scan", "encrypt", "decrypt", "verify-encrypted"})
LIMIT = 500

def default_path():
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "state")
    return root / "MigrationTool" / "history.sqlite3"

class History:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_path()

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=5)
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS operations (id INTEGER PRIMARY KEY, utc TEXT NOT NULL, operation TEXT NOT NULL, status TEXT NOT NULL)")
            return conn
        except BaseException:
            conn.close()
            raise

    def append(self, operation, success):
        if operation not in OPERATIONS or type(success) is not bool:
            raise ValueError("Événement non autorisé.")
        from contextlib import closing
        with closing(self._connect()) as conn, conn:
            conn.execute("INSERT INTO operations (utc, operation, status) VALUES (?, ?, ?)",
                         (datetime.now(timezone.utc).isoformat(timespec="seconds"), operation, "success" if success else "failure"))
            conn.execute("DELETE FROM operations WHERE id NOT IN (SELECT id FROM operations ORDER BY id DESC LIMIT ?)", (LIMIT,))

    def entries(self):
        if not self.path.exists():
            return []
        from contextlib import closing
        with closing(self._connect()) as conn:
            return conn.execute("SELECT utc, operation, status FROM operations ORDER BY id DESC LIMIT ?", (LIMIT,)).fetchall()

    def clear(self):
        if not self.path.exists():
            return
        from contextlib import closing
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM operations")
