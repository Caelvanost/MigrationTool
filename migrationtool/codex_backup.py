"""Read-only capture of selected Codex data, including SQLite WAL snapshots.

Never open a live source database with SQLite: opening the private copy avoids
creating sidecars or checkpointing the source. Close Codex before capture.
"""
import os
import re
import shutil
import sqlite3
import stat
import tempfile
from contextlib import closing
from pathlib import Path

SESSION_DIRS = ("sessions", "archived_sessions")
MEMORY_DIRS = ("memories", "memories_v2")
EXTRA_DIRS = (".chatgpt-projects", "skills", "rules", "generated_images")
META_FILES = (".codex-global-state.json", "session_index.jsonl")
DB_NAME = re.compile(r"(?:memories|state|thread_history|goals)_\d+\.sqlite|\.codex-global-state\.sqlite", re.I)
NESTED_DB_NAMES = frozenset({"codex.db", "codex-dev.db"})
MAX_DB_BYTES = 50 * 1024**3

def expand_path(value):
    return Path(os.path.expandvars(str(value))).expanduser().absolute()

def linked(path):
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)

def ordinary(path):
    return not linked(path) and stat.S_ISREG(path.lstat().st_mode)

def exists(path):
    return path.exists() or path.is_symlink()

def runtime_root(path):
    return (path.name.casefold() == "codex" and path.parent.name.casefold() == "openai"
            and (path / "runtimes").is_dir() and (path / "bin").is_dir())

def signature(path):
    if not exists(path):
        return None
    if not ordinary(path):
        raise ValueError("Fichier SQLite lié ou non ordinaire.")
    s = path.stat()
    return (s.st_size, s.st_mtime_ns, s.st_ino)

def snapshot_sqlite(source, target):
    """Copy the DB and its WAL, check stability, consolidate in a private folder."""
    source, target = Path(source), Path(target)
    wal = source.with_name(source.name + "-wal")
    journal = source.with_name(source.name + "-journal")
    paths = (source, wal, journal)
    before = [signature(p) for p in paths]
    if before[0] is None:
        raise ValueError("Base SQLite absente.")
    if before[2] is not None and before[2][0]:
        raise ValueError("Journal SQLite actif : fermer complètement Codex avant de réessayer.")
    if sum(s[0] for s in before if s is not None) > MAX_DB_BYTES:
        raise ValueError("Base SQLite trop volumineuse.")
    with tempfile.TemporaryDirectory(prefix="sqlite-copy-", dir=target.parent) as tmp:
        copy = Path(tmp) / "source.sqlite"
        shutil.copyfile(source, copy)
        if before[1] is not None:
            shutil.copyfile(wal, copy.with_name(copy.name + "-wal"))
        if before != [signature(p) for p in paths]:
            raise ValueError("Base modifiée pendant la copie : fermer Codex avant de réessayer.")
        # SQLite operates on the isolated copy only. Its WAL is incorporated
        # through SQLite's backup API rather than concatenated or discarded.
        with closing(sqlite3.connect(str(copy), timeout=5)) as src:
            src.execute("PRAGMA query_only=ON")
            with closing(sqlite3.connect(str(target), timeout=5)) as dst:
                src.backup(dst)
                dst.execute("PRAGMA journal_mode=DELETE")
                if dst.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise ValueError("Contrôle SQLite quick_check en échec.")
        if target.with_name(target.name + "-wal").exists():
            raise ValueError("Snapshot SQLite non autonome.")

def table_inventory(snapshot):
    """Only table names from the private snapshot; never query application rows."""
    uri = Path(snapshot).resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND substr(name,1,7) != 'sqlite_' ORDER BY name").fetchall()
    return [row[0] for row in rows]

def capture_codex(root, temp, write_local, tree, warnings, secret_path, database_inventory=None):
    """Return inventory of copied files, not counts of unique chats or memories."""
    root = expand_path(root)
    if not root.is_dir() or linked(root):
        raise ValueError("Dossier Codex absent ou lié.")
    if runtime_root(root):
        raise ValueError("AppData/OpenAI/Codex contient les runtimes : choisir le dossier .codex.")
    counts = {"session_files": 0, "archived_session_files": 0, "memory_files": 0,
              "sqlite_databases": 0, "project_files": 0, "other_files": 0}
    recognized = False
    for name in SESSION_DIRS + MEMORY_DIRS + EXTRA_DIRS:
        folder = root / name
        if not exists(folder):
            continue
        if not folder.is_dir() or linked(folder):
            raise ValueError("Dossier Codex non ordinaire : " + name)
        recognized = True
        for path, rel in tree(folder, warnings):
            # Never copy SQLite sidecars or DBs embedded in arbitrary trees;
            # unknown schemas need explicit review, not blind copying.
            if re.search(r"\.(?:sqlite3?|db)(?:-(?:wal|shm|journal))?$", rel, re.I):
                warnings.append("Base imbriquée non prise en charge : " + name + "/" + rel)
                continue
            write_local("codex/" + name + "/" + rel, path)
            key = ("session_files" if name == "sessions" and path.name.lower().endswith((".jsonl", ".jsonl.zst"))
                   else "archived_session_files" if name == "archived_sessions" and path.name.lower().endswith((".jsonl", ".jsonl.zst"))
                   else "memory_files" if name in MEMORY_DIRS
                   else "project_files" if name == ".chatgpt-projects" else "other_files")
            counts[key] += 1
    for name in META_FILES:
        path = root / name
        if exists(path):
            if not ordinary(path):
                raise ValueError("Métadonnée Codex non ordinaire : " + name)
            recognized = True
            write_local("codex/" + name, path)
            counts["other_files"] += 1

    databases = []
    for path in root.iterdir():
        if DB_NAME.fullmatch(path.name):
            databases.append((path, path.name))
    sql_dir = root / "sqlite"
    if exists(sql_dir):
        if linked(sql_dir) or not sql_dir.is_dir():
            raise ValueError("Dossier sqlite non ordinaire.")
        for path, rel in tree(sql_dir, warnings):
            if (DB_NAME.fullmatch(path.name) or rel.casefold() in NESTED_DB_NAMES) and not secret_path(rel):
                databases.append((path, "sqlite/" + rel))
            elif re.search(r"\.(sqlite3?|db)$", path.name, re.I):
                warnings.append("Base SQLite non reconnue (non copiée) : sqlite/" + rel)
    for source, rel in sorted(databases, key=lambda x: x[1]):
        recognized = True
        with tempfile.TemporaryDirectory(prefix="codex-snapshot-", dir=temp) as tmp:
            snapshot = Path(tmp) / "snapshot.sqlite"
            try:
                snapshot_sqlite(source, snapshot)
                if database_inventory is not None:
                    database_inventory.append({"path": "codex/" + rel, "tables": table_inventory(snapshot)})
            except (OSError, sqlite3.Error, ValueError) as exc:
                raise ValueError("Impossible de sauvegarder la base " + rel + " : " + str(exc)) from exc
            write_local("codex/" + rel, snapshot)
            counts["sqlite_databases"] += 1
    if not recognized:
        raise ValueError("Aucune donnée Codex reconnue dans le dossier choisi.")
    if counts["session_files"] + counts["archived_session_files"] == 0:
        warnings.append("Aucun fichier de session Codex JSONL ou JSONL.ZST sauvegardé.")
    if counts["memory_files"] == 0 and not any(re.fullmatch(r"memories_\d+\.sqlite", p.name, re.I) for p, _ in databases):
        warnings.append("Aucun stockage de mémoire Codex reconnu.")
    return counts
