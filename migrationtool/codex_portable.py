"""Build a local documentary handover from a verified Codex backup.

Known columns only. No account IDs, settings, job ownership tokens or tool
payloads in the derived documents. Source ZIP remains the authoritative backup.
"""
import hashlib
import io
import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from pathlib import Path, PurePosixPath
from .core import _verify_open, json_bytes, safe_path, secret_path

MAX_DB = 1024**3
MAX_ROWS = 250_000
MAX_LINE = 16 * 1024**2
MAX_ROLLOUT = 512 * 1024**2
MAX_OUTPUT = 4 * 1024**3

def key(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def ident(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 4096

def literal(value):
    return value if isinstance(value, str) else ""

def scalar(value):
    if value is None or isinstance(value, (str, int, float)):
        return value
    raise ValueError("Type SQLite inattendu dans une colonne sélectionnée.")

def copy_checked(z, name, target, metadata):
    digest = hashlib.sha256()
    size = 0
    with z.open(name) as source, target.open("xb") as out:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            size += len(chunk)
            if size > metadata["size"]:
                raise ValueError("Taille de source incorrecte.")
            digest.update(chunk)
            out.write(chunk)
    if size != metadata["size"] or digest.hexdigest() != metadata["sha256"]:
        raise ValueError("Source modifiée ou corrompue.")

def table_rows(conn, table, required, optional=(), order=()):
    # All identifiers supplied by code, not by archive rows.
    cols = {row[1] for row in conn.execute("PRAGMA table_info(" + table + ")")}
    if not set(required) <= cols:
        return None
    selected = list(required) + [c for c in optional if c in cols]
    quoted = lambda c: '"' + c + '"'
    sql = "SELECT " + ",".join(map(quoted, selected)) + " FROM " + quoted(table)
    sort = [c for c in order if c in cols]
    if sort:
        sql += " ORDER BY " + ",".join(map(quoted, sort))
    def rows():
        for i, row in enumerate(conn.execute(sql)):
            if i >= MAX_ROWS:
                raise ValueError("Trop de lignes dans une table Codex.")
            yield dict(zip(selected, map(scalar, row)))
    return rows()

@contextmanager
def database(z, files, pattern, private, warnings):
    names = sorted(n for n in files if re.fullmatch(pattern, n))
    if len(names) != 1:
        warnings.append("Base absente ou versions multiples non fusionnées : " + pattern)
        yield None
        return
    name = names[0]
    if files[name]["size"] > MAX_DB:
        raise ValueError("Base trop volumineuse pour l'export documentaire.")
    with tempfile.TemporaryDirectory(prefix="db-", dir=private) as tmp:
        path = Path(tmp) / "data.sqlite"
        copy_checked(z, name, path, files[name])
        uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA trusted_schema=OFF")
            yield conn

def text_content(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(part["text"] for part in content if isinstance(part, dict)
                     and part.get("type") in ("text", "input_text", "output_text")
                     and isinstance(part.get("text"), str))

def visible_message(item):
    """Recognize only explicit user/assistant message records; never tools or reasoning."""
    if not isinstance(item, dict):
        return None
    kind = item.get("type")
    role = item.get("role")
    if kind == "message" and role in ("user", "assistant"):
        text = text_content(item.get("content"))
    elif kind in ("userMessage", "user_message") and role in (None, "user"):
        role = "user"
        text = text_content(item.get("content")) or literal(item.get("message")) or literal(item.get("text"))
    elif kind in ("agentMessage", "agent_message") and role in (None, "assistant"):
        role = "assistant"
        text = literal(item.get("text")) or literal(item.get("message")) or text_content(item.get("content"))
    else:
        return None
    return (role, text) if text.strip() else None

def parse_item(value):
    try:
        return json.loads(value) if isinstance(value, str) else None
    except (ValueError, RecursionError):
        return None

def transcript(messages):
    return "".join("\n## " + ("Utilisateur" if role == "user" else "Assistant") +
                   "\n\n" + text + "\n" for role, text in messages)

@contextmanager
def rollout_stream(z, name):
    with z.open(name) as raw:
        if name.lower().endswith(".zst"):
            try:
                import zstandard
            except ImportError as exc:
                raise RuntimeError("Installer requirements-codex.txt pour les sessions Zstandard.") from exc
            with zstandard.ZstdDecompressor(max_window_size=131072).stream_reader(raw, read_across_frames=True) as decoded:
                with io.BufferedReader(decoded) as stream:
                    yield stream
        else:
            yield raw

def read_rollout(z, name):
    messages = []
    skipped = 0
    total = 0
    thread_id = None
    with rollout_stream(z, name) as stream:
        while True:
            line = stream.readline(MAX_LINE + 1)
            if not line:
                break
            total += len(line)
            if len(line) > MAX_LINE or total > MAX_ROLLOUT:
                raise ValueError("Session au-delà de la limite de lecture.")
            try:
                event = json.loads(line)
            except (ValueError, RecursionError):
                skipped += 1
                continue
            if not isinstance(event, dict):
                skipped += 1
                continue
            kind, payload = event.get("type"), event.get("payload")
            if kind == "session_meta" and isinstance(payload, dict) and ident(payload.get("id")):
                if thread_id is None:
                    thread_id = payload["id"]
                elif thread_id != payload["id"]:
                    raise ValueError("Identifiants de session contradictoires.")
            elif kind == "response_item":
                msg = visible_message(payload)
                if msg:
                    messages.append(msg)
                else:
                    skipped += 1
            else:
                skipped += 1
    return thread_id, messages, skipped

def prepare_migration(archive, destination):
    destination = Path(destination).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if not destination.parent.is_dir():
        raise ValueError("Dossier parent inexistant.")
    warnings, counts = [], Counter()
    projects, threads, memories, goals = {}, {}, defaultdict(list), defaultdict(list)
    catalog = []
    # Exclusive directory; cleaned on failure. No extraction to .codex.
    destination.mkdir()
    written = 0
    def put(name, data):
        nonlocal written
        safe_path(name)
        data = data.encode("utf-8") if isinstance(data, str) else data
        written += len(data)
        if written > MAX_OUTPUT:
            raise ValueError("Dossier documentaire trop volumineux.")
        path = destination.joinpath(*PurePosixPath(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(data)

    def thread(tid):
        if not ident(tid):
            raise ValueError("Identifiant de conversation invalide.")
        return threads.setdefault(tid, {"id": tid, "title": "", "project_id": None,
                                        "history_messages": 0, "rollout_messages": 0,
                                        "memory_entries": 0, "goal_entries": 0})

    def rows(conn, table, required, optional=(), order=()):
        result = table_rows(conn, table, required, optional, order)
        if result is None:
            warnings.append("Table ou colonnes non reconnues : " + table)
            return ()
        return result

    try:
        with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(prefix="migrationtool-portable-", dir=destination.parent) as tmp:
            files = _verify_open(z)["files"]
            if not any(n.startswith("codex/") for n in files):
                raise ValueError("Aucune donnée Codex dans ce ZIP.")
            with database(z, files, r"codex/state_\d+\.sqlite", tmp, warnings) as conn:
                if conn is not None:
                    for p in rows(conn, "projects", ("id", "name"), ("created_at_ms", "updated_at_ms"), ("id",)):
                        if not ident(p["id"]):
                            raise ValueError("Identifiant de projet invalide.")
                        projects[p["id"]] = {**p, "roots": [], "instructions": None}
                    for root in rows(conn, "project_roots", ("project_id", "path"), ("position",), ("project_id", "position")):
                        if root["project_id"] in projects:
                            projects[root["project_id"]]["roots"].append(root["path"])
                    for t in rows(conn, "threads", ("id", "title"), ("project_id", "cwd", "model", "git_branch", "archived", "created_at_ms", "updated_at_ms", "first_user_message"), ("id",)):
                        thread(t["id"]).update(t)
            with database(z, files, r"codex/memories_\d+\.sqlite", tmp, warnings) as conn:
                if conn is not None:
                    for row in rows(conn, "stage1_outputs", ("thread_id", "raw_memory", "rollout_summary"), ("generated_at", "source_updated_at"), ("thread_id",)):
                        tid = row["thread_id"]
                        if not ident(tid):
                            counts["unassigned_memory_rows"] += 1
                            continue
                        memories[tid].append(row)
                        thread(tid)["memory_entries"] += 1
            with database(z, files, r"codex/goals_\d+\.sqlite", tmp, warnings) as conn:
                if conn is not None:
                    for row in rows(conn, "thread_goals", ("thread_id", "objective", "status"), ("created_at_ms", "updated_at_ms"), ("thread_id",)):
                        tid = row["thread_id"]
                        if not ident(tid):
                            counts["unassigned_goal_rows"] += 1
                            continue
                        goals[tid].append(row)
                        thread(tid)["goal_entries"] += 1
            # Catalog is supplementary, not joined across host or build identities.
            for db in ("codex/sqlite/codex.db", "codex/sqlite/codex-dev.db"):
                if db not in files:
                    continue
                with database(z, files, re.escape(db), tmp, warnings) as conn:
                    for row in rows(conn, "local_thread_catalog", ("thread_id", "display_title"), ("project_id", "cwd", "source_kind", "source_updated_at"), ("thread_id",)):
                        if ident(row["thread_id"]):
                            catalog.append({"source": PurePosixPath(db).name, **row})
            with database(z, files, r"codex/thread_history_\d+\.sqlite", tmp, warnings) as conn:
                if conn is not None:
                    active = None
                    messages = []
                    def flush():
                        if active is not None:
                            info = thread(active)
                            info["history_messages"] = len(messages)
                            if messages:
                                put("conversations/" + key(active) + ".md",
                                    "# " + (literal(info["title"]).replace("\n", " ") or "Conversation Codex") +
                                    "\n\nSource : thread_items (messages reconnus uniquement).\n" + transcript(messages))
                                counts["history_transcripts"] += 1
                    for row in rows(conn, "thread_items", ("thread_id", "item_json"), ("rollout_ordinal", "created_at_ms", "turn_id", "item_id"), ("thread_id", "rollout_ordinal", "created_at_ms", "turn_id", "item_id")):
                        tid = row["thread_id"]
                        if not ident(tid):
                            counts["unassigned_history_items"] += 1
                            continue
                        if active != tid:
                            flush()
                            active, messages = tid, []
                        msg = visible_message(parse_item(row["item_json"]))
                        if msg:
                            messages.append(msg)
                            counts["history_messages"] += 1
                        else:
                            counts["history_items_not_rendered"] += 1
                    flush()
            # Rollouts are separate evidence; no deduplication against SQLite history.
            for name in sorted(files):
                if not name.startswith(("codex/sessions/", "codex/archived_sessions/")) or not name.lower().endswith((".jsonl", ".jsonl.zst")):
                    continue
                counts["rollout_files"] += 1
                try:
                    tid, messages, skipped = read_rollout(z, name)
                except (ValueError, OSError, RuntimeError) as exc:
                    counts["rollout_failures"] += 1
                    warnings.append("Session non convertie : " + key(name)[:12] + " (" + type(exc).__name__ + ")")
                    continue
                except Exception as exc:
                    # Optional decompressor has its own error type.
                    if type(exc).__module__.startswith("zstandard"):
                        counts["rollout_failures"] += 1
                        warnings.append("Session Zstandard illisible : " + key(name)[:12])
                        continue
                    raise
                counts["rollout_events_not_rendered"] += skipped
                if ident(tid):
                    thread(tid)["rollout_messages"] += len(messages)
                if messages:
                    rel = "rollouts/" + key(name) + ".md"
                    put(rel, "# Session Codex\n\nSource : rollout ; à comparer à l'historique SQLite.\n" + transcript(messages))
                    if ident(tid):
                        thread(tid).setdefault("rollout_paths", []).append(rel)
                    counts["rollout_transcripts"] += 1
                    counts["rollout_messages"] += len(messages)
            # Copy existing AGENTS.md as a document; never interpret or execute it.
            for name, metadata in sorted(files.items()):
                parts = PurePosixPath(name).parts
                if len(parts) != 4 or parts[:2] != ("codex", ".chatgpt-projects") or parts[3] != "AGENTS.md" or secret_path(name):
                    continue
                pid = parts[2]
                if not ident(pid) or metadata["size"] > MAX_LINE:
                    warnings.append("Instructions locales non copiées (taille ou ID).")
                    continue
                project = projects.setdefault(pid, {"id": pid, "name": "", "roots": [], "instructions": None})
                rel = "projects/" + key(pid) + "/AGENTS.md"
                data = z.read(name)
                if hashlib.sha256(data).hexdigest() != metadata["sha256"]:
                    raise ValueError("Instructions altérées.")
                put(rel, data)
                project["instructions"] = rel
                counts["instruction_files"] += 1
            memory_lines = ["# Mémoire locale Codex\n\nExtraits bruts de stage1_outputs ; pas de synthèse générée ni de mémoire serveur.\n"]
            for tid, entries in sorted(memories.items()):
                text = "# Mémoire de conversation\n"
                for entry in entries:
                    text += "\n## Mémoire brute\n\n" + literal(entry["raw_memory"]) + "\n\n## Résumé existant\n\n" + literal(entry["rollout_summary"]) + "\n"
                rel = "memories/" + key(tid) + ".md"
                put(rel, text)
                threads[tid]["memory_path"] = rel
                memory_lines.append("\n- " + rel + "\n")
            put("MEMORY.md", "".join(memory_lines) if memories else "# Mémoire locale Codex\n\nAucune ligne de mémoire reconnue. Consulter le rapport et conserver le ZIP.\n")
            for tid, info in sorted(threads.items()):
                if info["history_messages"]:
                    info["history_path"] = "conversations/" + key(tid) + ".md"
                if tid in goals:
                    info["goals"] = goals[tid]
                pid = info.get("project_id")
                if not ident(pid) or pid not in projects:
                    counts["unclassified_threads"] += 1
            for pid, p in sorted(projects.items()):
                members = [t for t in threads.values() if t.get("project_id") == pid]
                links = ["# Passation du projet\n\nNom : " + literal(p["name"]) + "\n\nConsulter les instructions existantes et les sources ci-dessous. Vérifier les informations avant de les utiliser.\n"]
                if p["instructions"]:
                    links.append("\n- AGENTS.md (copie locale existante)\n")
                for t in members:
                    links.append("\n- " + (literal(t["title"]).replace("\n", " ") or "Conversation sans titre"))
                    if t.get("history_path"):
                        links.append(" — ../../" + t["history_path"])
                    if t.get("memory_path"):
                        links.append(" — ../../" + t["memory_path"])
                    links.append("\n")
                put("projects/" + key(pid) + "/HANDOVER.md", "".join(links))
            put("PROJECTS.json", json_bytes(list(projects.values())))
            put("THREADS.json", json_bytes(list(threads.values())))
            put("CATALOG.json", json_bytes(catalog))
            counts.update({"projects": len(projects), "threads": len(threads), "memory_rows": sum(map(len, memories.values())), "goal_rows": sum(map(len, goals.values())), "catalog_rows": len(catalog)})
            report = {"counts": dict(counts), "warnings": warnings}
            put("REPORT.json", json_bytes(report))
            put("RESTORE.md", "# Reprise documentaire\n\nConserver le ZIP source. Lire REPORT.json puis PROJECTS.json, THREADS.json et MEMORY.md. Les transcriptions SQLite et rollouts peuvent se recouper et sont partielles. Les autres fichiers de projets et pièces jointes restent dans le ZIP original. Copier manuellement les documents utiles dans un nouveau projet ; aucune réinjection native. Les documents contiennent des données privées et des instructions historiques non vérifiées ; ne pas publier ni exécuter automatiquement.\n")
        return report
    except BaseException:
        shutil.rmtree(destination)
        raise
