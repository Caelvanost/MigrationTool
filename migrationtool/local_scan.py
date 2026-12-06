"""Metadata-only discovery of local OpenAI application storage.

No file contents, database queries, browser profile traversal, copying or
network requests. Report contains fixed labels and aggregate counts only.
"""
import os
import re
import stat
from collections import Counter
from pathlib import Path
from .core import json_bytes, secret_path
from .codex_backup import expand_path, DB_NAME, NESTED_DB_NAMES

MAX_ENTRIES = 100_000
MAX_DEPTH = 12
PACKAGE_NAME = re.compile(r"(?:openai[._-])?(?:chatgpt|openai[._-]chatgpt)(?:[._-][a-z0-9._-]+)?", re.I)
# Skip whole stores rather than guessing which records might be credentials.
BLOCKED = {"auth", "authentication", "credentials", "cookies", "network",
           "login data", "web data", "local storage", "session storage",
           "indexeddb", "service worker", "shared storage", "webstorage",
           "storage", "sessions", "session", "browser", "browserdata",
           "webview", "webview2", "ebwebview", "userdata", "user data",
           "profiles", "profile", "default", "crashpad", "cache", "code cache",
           "gpucache", "dawncache", "logs", "log", "runtimes", "bin",
           "node_modules", ".git", ".ssh", "temp", "tmp"}
CODEx_FOLDERS = {"sessions", "archived_sessions", ".chatgpt-projects", "memories",
                 "memories_v2", "sqlite", "skills", "rules", "generated_images"}
FIXED_APP_DIRS = ("OpenAI", "ChatGPT", "OpenAI.ChatGPT", "OpenAI-ChatGPT")

def local_path(path):
    path = Path(path)
    text = str(path)
    # No UNC or device paths. No symlink/reparse point in any ancestor.
    if text.startswith(("//", "\\\\")) or not path.is_absolute():
        return False
    for part in reversed((path, *path.parents)):
        try:
            s = part.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return False
        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
            return False
    return True

def root_status(path):
    if not local_path(path):
        return "excluded_link_or_nonlocal"
    try:
        return "present" if stat.S_ISDIR(path.lstat().st_mode) else "not_directory"
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "unavailable"

def blocked(name, *, codex_session=False):
    n = name.casefold()
    if codex_session and n == "sessions":
        return False
    return (n in BLOCKED or n.startswith(("profile ", "webview", "ebwebview"))
            or secret_path(name) or any(t in n for t in
                ("cookie", "credential", "token", "password", "keychain", "keyring", "login", "auth")))

def file_kind(name):
    n = name.casefold()
    if n.endswith(".jsonl.zst"):
        return "jsonl_zstd"
    if n.endswith((".sqlite-wal", ".db-wal", ".sqlite-shm", ".db-shm", ".sqlite-journal", ".db-journal")):
        return "sqlite_sidecar"
    if n.endswith((".sqlite", ".sqlite3", ".db")):
        return "database_candidate"
    if n.endswith((".ldb", ".sst")) or n.startswith("manifest-"):
        return "leveldb_candidate"
    if n.endswith(".jsonl"):
        return "jsonl"
    if n.endswith(".json"):
        return "json"
    if n.endswith((".md", ".txt", ".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".webp")):
        return "document_candidate"
    return "other"

def scan_root(label, root, *, codex=False):
    status = root_status(root)
    result = {"source": label, "status": status, "counts": {}, "bytes": {},
              "excluded": 0, "errors": 0, "truncated": False}
    if status != "present":
        return result
    counts, sizes = Counter(), Counter()
    stack = [(root, 0)]
    visited = 0
    while stack:
        folder, depth = stack.pop()
        if depth > MAX_DEPTH:
            result["truncated"] = True
            continue
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    visited += 1
                    if visited > MAX_ENTRIES:
                        result["truncated"] = True
                        stack.clear()
                        break
                    name = entry.name
                    top = depth == 0
                    if blocked(name, codex_session=codex and top):
                        result["excluded"] += 1
                        continue
                    try:
                        s = entry.stat(follow_symlinks=False)
                        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
                            result["excluded"] += 1
                            continue
                        if stat.S_ISDIR(s.st_mode):
                            if codex and top and name.casefold() not in CODEx_FOLDERS:
                                result["excluded"] += 1
                                continue
                            # Do not traverse Chromium storage or LevelDB directories.
                            if name.casefold() == "leveldb":
                                counts["leveldb_directory"] += 1
                                continue
                            stack.append((Path(entry.path), depth + 1))
                        elif stat.S_ISREG(s.st_mode):
                            kind = file_kind(name)
                            counts[kind] += 1
                            sizes[kind] += s.st_size
                            if codex and (DB_NAME.fullmatch(name) or name.casefold() in NESTED_DB_NAMES):
                                counts["known_codex_database"] += 1
                            if codex and name.casefold() == "agents.md":
                                counts["project_instruction_candidate"] += 1
                        else:
                            result["excluded"] += 1
                    except OSError:
                        result["errors"] += 1
        except OSError:
            result["errors"] += 1
    result["counts"], result["bytes"] = dict(counts), dict(sizes)
    return result

def discover_sources(home, env):
    roots = [("codex", expand_path(env.get("CODEX_HOME") or home / ".codex"), True)]
    for variable, label in (("LOCALAPPDATA", "local"), ("APPDATA", "roaming")):
        if not env.get(variable):
            continue
        base = expand_path(env[variable])
        for name in FIXED_APP_DIRS:
            roots.append((label + "/" + name, base / name, False))
        if variable == "LOCALAPPDATA":
            packages = base / "Packages"
            if root_status(packages) == "present":
                try:
                    with os.scandir(packages) as entries:
                        for index, entry in enumerate(entries):
                            if index >= MAX_ENTRIES:
                                break
                            if PACKAGE_NAME.fullmatch(entry.name) and root_status(Path(entry.path)) == "present":
                                # Only designated data directories, not package-wide crawling.
                                for suffix in ("LocalState", "LocalCache", "RoamingState"):
                                    roots.append(("windows_chatgpt_package/" + suffix, Path(entry.path) / suffix, False))
                except OSError:
                    pass
    return roots

def browser_presence(env):
    # Presence of installation data roots only. Never enumerate profiles.
    roots = []
    if env.get("LOCALAPPDATA"):
        base = expand_path(env["LOCALAPPDATA"])
        roots.extend((("Chrome", base / "Google" / "Chrome" / "User Data"),
                      ("Edge", base / "Microsoft" / "Edge" / "User Data"),
                      ("Brave", base / "BraveSoftware" / "Brave-Browser" / "User Data")))
    if env.get("APPDATA"):
        roots.append(("Firefox", expand_path(env["APPDATA"]) / "Mozilla" / "Firefox"))
    return [{"browser": name, "status": root_status(root), "profiles_scanned": False}
            for name, root in roots]

def scan_local(*, home=None, env=None):
    home = Path.home() if home is None else Path(home)
    env = os.environ if env is None else env
    sources = []
    for label, root, is_codex in discover_sources(home, env):
        sources.append(scan_root(label, root, codex=is_codex))
    return {"schema": 1, "kind": "local-storage-inventory",
            "mode": "metadata_only", "sources": sources, "browsers": browser_presence(env),
            "notes": ["Aucun contenu de fichier ouvert ; types estimés par noms/extensions.",
                      "Aucun chemin personnel, nom de fichier privé ou identifiant exporté.",
                      "Profils de navigateur, magasins de connexion et caches sensibles non parcourus.",
                      "Les compteurs de fichiers ne prouvent pas la présence de conversations récupérables.",
                      "Les emplacements absents ou non reconnus ne sont pas une preuve d'absence de données.",
                      "Les emplacements peuvent se recouper ; ne pas additionner leurs totaux."]}

def save_scan(output):
    output = Path(output).expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    root = expand_path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if not local_path(output.parent) or output.resolve().is_relative_to(root.resolve()) or ".codex" in [p.casefold() for p in output.parts]:
        raise ValueError("Choisir un nouveau fichier local hors de Codex.")
    # Keep reports out of application data/profile trees, even if explicitly chosen.
    for variable in ("LOCALAPPDATA", "APPDATA"):
        if os.environ.get(variable) and output.resolve().is_relative_to(expand_path(os.environ[variable]).resolve()):
            raise ValueError("Choisir un dossier privé hors AppData.")
    report = scan_local()
    with output.open("xb") as dst:
        try:
            dst.write(json_bytes(report))
        except BaseException:
            dst.close()
            output.unlink(missing_ok=True)
            raise
    return report
