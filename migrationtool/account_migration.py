"""Read-only comparison of local Codex snapshots across a user-controlled account switch.

No auth files, account credentials, settings values or active-account inference.
Creator metadata, if available, is compared inside SQLite; only counts leave SQL.
"""
import os
import re
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path
from .core import _verify_open, json_bytes
from .codex_backup import expand_path
from .codex_portable import copy_checked, key, MAX_DB, MAX_ROWS

GROUPS = {
    "sessions": lambda n: n.startswith("codex/sessions/") and n.lower().endswith((".jsonl", ".jsonl.zst")),
    "archived_sessions": lambda n: n.startswith("codex/archived_sessions/") and n.lower().endswith((".jsonl", ".jsonl.zst")),
    "project_files": lambda n: n.startswith("codex/.chatgpt-projects/"),
    "memory_files": lambda n: n.startswith(("codex/memories/", "codex/memories_v2/")),
    "other_codex_files": lambda n: n.startswith("codex/"),
}
CREATOR_FIELDS = ("creator_account_id", "creator_user_id")
# Report only fixed technical filenames or recognized versioned DB names.
TECHNICAL_FILE = re.compile(
    r"codex/(?:\.codex-global-state\.(?:json|sqlite)|session_index\.jsonl|"
    r"(?:state|memories|thread_history|goals)_\d+\.sqlite|sqlite/codex(?:-dev)?\.db)"
)

def technical_changes(old, new):
    result = {"changed": [], "added": [], "missing": [], "unchanged": [],
              "unlisted_changed": 0}
    for name in sorted(old.keys() | new.keys()):
        if not TECHNICAL_FILE.fullmatch(name):
            if name.startswith("codex/") and name in old and name in new and old[name] != new[name]:
                result["unlisted_changed"] += 1
            continue
        status = ("added" if name not in old else "missing" if name not in new
                  else "changed" if old[name] != new[name] else "unchanged")
        result[status].append(name)
    return result

def compare_inventory(old, new):
    shared = old.keys() & new.keys()
    return {"before": len(old), "after": len(new),
            "retained": len(shared), "missing": len(old.keys() - new.keys()),
            "added": len(new.keys() - old.keys()),
            "changed": sum(old[n] != new[n] for n in shared)}

def select_db(z, manifest, pattern, target):
    matches = [n for n in manifest["files"] if re.fullmatch(pattern, n)]
    if len(matches) != 1:
        return None
    name = matches[0]
    meta = manifest["files"][name]
    if meta["size"] > MAX_DB:
        raise ValueError("Base trop volumineuse pour le diagnostic.")
    copy_checked(z, name, target, meta)
    return target.resolve().as_uri() + "?mode=ro&immutable=1"

def columns(conn, schema, table):
    # Only ordinary tables and fixed identifiers supplied by the program.
    kind = conn.execute(f"SELECT type FROM {schema}.sqlite_master WHERE name=?", (table,)).fetchone()
    if not kind or kind[0] != "table":
        return set()
    return {r[1] for r in conn.execute(f"PRAGMA {schema}.table_info({table})")}

def valid_ids(conn, schema, table, column, unique=True):
    total, valid, distinct = conn.execute(
        f"SELECT count(*), count(CASE WHEN typeof({column})='text' AND length({column}) BETWEEN 1 AND 4096 AND trim({column})!='' THEN 1 END), "
        f"count(DISTINCT {column} COLLATE BINARY) FROM {schema}.{table}").fetchone()
    return total <= MAX_ROWS and total == valid and (not unique or total == distinct)

def compare_tables(conn, table, id_col, *, unique=True, thread_details=False):
    a = columns(conn, "old", table)
    b = columns(conn, "new", table)
    if id_col not in a or id_col not in b:
        return {"status": "unavailable", "reason": "table_or_column_missing"}
    if not all(valid_ids(conn, s, table, id_col, unique) for s in ("old", "new")):
        return {"status": "unavailable", "reason": "invalid_duplicate_or_excessive_ids"}
    before = {r[0] for r in conn.execute(f"SELECT DISTINCT {id_col} FROM old.{table}")}
    after = {r[0] for r in conn.execute(f"SELECT DISTINCT {id_col} FROM new.{table}")}
    result = {"status": "available", **compare_inventory(dict.fromkeys(before), dict.fromkeys(after))}
    # These are ID presence counts; there is no generic content comparison.
    result.pop("changed")
    if not unique:
        for schema, label in (("old", "before_rows"), ("new", "after_rows")):
            result[label] = conn.execute(f"SELECT count(*) FROM {schema}.{table}").fetchone()[0]
    if thread_details:
        # Compatible with the hashed transcript filenames of prepare-migration.
        # No raw IDs, account IDs, titles or paths in the report.
        result["missing_refs"] = sorted(key(i) for i in before - after)
        result["added_refs"] = sorted(key(i) for i in after - before)
        join = f" FROM old.{table} a JOIN new.{table} b ON a.{id_col} COLLATE BINARY = b.{id_col} COLLATE BINARY"
        for field in ("project_id", "archived"):
            if field not in a or field not in b:
                result[field] = {"status": "unavailable"}
                continue
            changed = conn.execute(f"SELECT count(*){join} WHERE a.{field} IS NOT b.{field}").fetchone()[0]
            result[field] = {"status": "available", "changed": changed}
        result["creator_metadata"] = {}
        for field in CREATOR_FIELDS:
            if field not in a or field not in b:
                result["creator_metadata"][field] = {"status": "unavailable"}
                continue
            known = (f"typeof(a.{field})='text' AND typeof(b.{field})='text' "
                     f"AND trim(a.{field})!='' AND trim(b.{field})!=''")
            same, changed, unknown = conn.execute(
                f"SELECT count(CASE WHEN {known} AND a.{field} COLLATE BINARY = b.{field} COLLATE BINARY THEN 1 END), "
                f"count(CASE WHEN {known} AND a.{field} COLLATE BINARY != b.{field} COLLATE BINARY THEN 1 END), "
                f"count(CASE WHEN NOT ({known}) THEN 1 END){join}").fetchone()
            result["creator_metadata"][field] = {"status": "available", "same": same,
                "changed": changed, "unknown": unknown}
    return result

def compare_databases(a, b, am, bm, pattern, temp, tables):
    with tempfile.TemporaryDirectory(prefix="compare-db-", dir=temp) as td:
        old = select_db(a, am, pattern, Path(td) / "old.sqlite")
        new = select_db(b, bm, pattern, Path(td) / "new.sqlite")
        if not old or not new:
            return {table: {"status": "unavailable", "reason": "database_missing_or_ambiguous"}
                    for table, _, _, _ in tables}
        with closing(sqlite3.connect(":memory:", uri=True)) as conn:
            conn.execute("ATTACH DATABASE ? AS old", (old,))
            conn.execute("ATTACH DATABASE ? AS new", (new,))
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA trusted_schema=OFF")
            return {table: compare_tables(conn, table, col, unique=unique, thread_details=details)
                    for table, col, unique, details in tables}

def compare_accounts(before, after, output):
    output = Path(output).expanduser().absolute()
    root = expand_path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    if output.resolve().is_relative_to(root) or ".codex" in [p.casefold() for p in output.parts]:
        raise ValueError("Enregistrer le rapport en dehors de Codex.")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if Path(before).resolve() == Path(after).resolve():
        raise ValueError("Choisir deux sauvegardes distinctes.")
    report = {"schema": 2, "kind": "codex-account-switch-diagnostic",
              "visibility": "not_measured", "active_account": "not_determined",
              "notes": [
                  "Les deux ZIP sont des instantanés locaux fournis par l'utilisateur.",
                  "Les fichiers sont comparés par chemin et empreinte : un déplacement peut apparaître comme retrait et ajout.",
                  "Une ligne présente ne prouve pas sa visibilité dans le nouveau compte.",
                  "Les métadonnées de créateur ne désignent pas nécessairement le compte actif.",
                  "Les références de conversations sont des SHA-256 compatibles avec les transcriptions locales.",
                  "Les différences binaires SQLite peuvent résulter de la consolidation ou de la maintenance ; elles ne prouvent pas un changement d'association.",
                  "Les catalogues auxiliaires ne sont pas assimilés à la liste visible dans l'interface.",
                  "Aucune base ou identité n'est modifiée ; aucune restauration native."
              ]}
    with zipfile.ZipFile(before) as a, zipfile.ZipFile(after) as b:
        am, bm = _verify_open(a), _verify_open(b)
        for manifest in (am, bm):
            if not any(n.startswith("codex/") for n in manifest["files"]):
                raise ValueError("Chaque ZIP doit contenir des données Codex.")
        report["same_manifest"] = am == bm
        report["technical_files"] = technical_changes(am["files"], bm["files"])
        report["files"] = {}
        for group, match in GROUPS.items():
            def select(m):
                return {n: v for n, v in m["files"].items() if match(n)
                        and (group != "other_codex_files" or not any(
                            pred(n) for g, pred in GROUPS.items() if g != group))}
            report["files"][group] = compare_inventory(select(am), select(bm))
        with tempfile.TemporaryDirectory(prefix="migrationtool-account-", dir=output.parent) as tmp:
            report["state"] = compare_databases(a, b, am, bm, r"codex/state_\d+\.sqlite", tmp,
                (("threads", "id", True, True), ("projects", "id", True, False)))
            report["memory"] = compare_databases(a, b, am, bm, r"codex/memories_\d+\.sqlite", tmp,
                (("stage1_outputs", "thread_id", False, False),))
            report["history"] = compare_databases(a, b, am, bm, r"codex/thread_history_\d+\.sqlite", tmp,
                (("thread_items", "thread_id", False, False), ("thread_turns", "thread_id", False, False)))
            report["catalogs"] = {}
            for name in ("codex.db", "codex-dev.db"):
                report["catalogs"][name] = compare_databases(a, b, am, bm,
                    re.escape("codex/sqlite/" + name), tmp,
                    (("local_thread_catalog", "thread_id", False, False),
                     ("thread_timeline_ledger", "thread_id", False, False)))
    data = json_bytes(report)
    with output.open("xb") as dst:
        try:
            dst.write(data)
        except BaseException:
            dst.close()
            output.unlink(missing_ok=True)
            raise
    return report
