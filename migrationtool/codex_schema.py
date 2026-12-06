"""Inspect structure only, directly from a verified backup, not live Codex."""
import hashlib
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath
from .core import _verify_open, json_bytes
from .codex_backup import DB_NAME, NESTED_DB_NAMES

MAX_REPORT = 8 * 1024**2
MAX_DATABASE = 1024**3

def recognized_database(name):
    parts = PurePosixPath(name).parts
    return (len(parts) == 2 and parts[0] == "codex" and DB_NAME.fullmatch(parts[1])
            or len(parts) == 3 and parts[:2] == ("codex", "sqlite")
            and (DB_NAME.fullmatch(parts[2]) or parts[2].casefold() in NESTED_DB_NAMES))

def schema_of(snapshot):
    uri = Path(snapshot).resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        tables = []
        for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND substr(name,1,7) != 'sqlite_' ORDER BY name"):
            columns = [{"name": n, "type": t, "not_null": bool(nn), "primary_key_order": pk}
                       for n,t,nn,pk in conn.execute('SELECT name,type,"notnull",pk FROM pragma_table_info(?) ORDER BY cid', (name,))]
            foreign = [{"group": i, "sequence": seq, "table": target, "from": src, "to": dst}
                       for i,seq,target,src,dst in conn.execute('SELECT id,seq,"table","from","to" FROM pragma_foreign_key_list(?) ORDER BY id,seq', (name,))]
            tables.append({"name": name, "columns": columns, "foreign_keys": foreign})
        return tables

def diagnose_backup(archive, output):
    output = Path(output).expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if not output.parent.is_dir():
        raise ValueError("Dossier de destination inexistant.")
    report = {"schema": 1, "databases": [], "session_files": {}}
    with zipfile.ZipFile(archive) as z:
        manifest = _verify_open(z)
        files = manifest["files"]
        names = sorted(n for n in files if recognized_database(n))
        if not names:
            raise ValueError("Aucune base Codex reconnue dans cette archive.")
        for folder in ("sessions", "archived_sessions"):
            prefix = "codex/" + folder + "/"
            report["session_files"][folder] = {
                "jsonl": sum(n.startswith(prefix) and n.lower().endswith(".jsonl") for n in files),
                "jsonl_zst": sum(n.startswith(prefix) and n.lower().endswith(".jsonl.zst") for n in files)}
        # No original paths or identifiers in the report; no data rows or defaults.
        # Extract one DB at a time under a fixed private temporary name.
        with tempfile.TemporaryDirectory(prefix="migrationtool-schema-", dir=output.parent) as tmp:
            snapshot = Path(tmp) / "database.sqlite"
            for name in names:
                if files[name]["size"] > MAX_DATABASE:
                    raise ValueError("Base trop volumineuse pour le diagnostic structurel (1 Gio).")
                digest = hashlib.sha256()
                with z.open(name) as src, snapshot.open("xb") as dst:
                    for chunk in iter(lambda: src.read(1024 * 1024), b""):
                        digest.update(chunk)
                        dst.write(chunk)
                if digest.hexdigest() != files[name]["sha256"]:
                    raise ValueError("Intégrité de la base incorrecte.")
                # Keep only allowlisted path categories and basenames.
                label = "sqlite/" + PurePosixPath(name).name if name.startswith("codex/sqlite/") else PurePosixPath(name).name
                report["databases"].append({"database": label, "tables": schema_of(snapshot)})
                snapshot.unlink()
    data = json_bytes(report)
    if len(data) > MAX_REPORT:
        raise ValueError("Rapport structurel trop volumineux.")
    with output.open("xb") as dst:
        try:
            dst.write(data)
        except BaseException:
            dst.close()
            output.unlink(missing_ok=True)
            raise
    return report
