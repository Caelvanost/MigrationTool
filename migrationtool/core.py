"""Offline backup engine. Sources are read-only; outputs are new files."""
import hashlib
import html
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from collections import Counter, defaultdict
from .export_metadata import project_names, resolve_projects, attachment_report
from .codex_backup import capture_codex, expand_path, runtime_root

VERSION = 1
MAX_JSON = 512 * 1024 * 1024
MAX_MANIFEST = 32 * 1024 * 1024
MAX_TOTAL = 50 * 1024**3
CODEX_DIRS = ("sessions", "archived_sessions", "memories", "memories_v2")
SECRET = re.compile(r"(^|[._-])(auth|token|tokens|credentials?|secrets?|passwords?|cookies?|api[_-]?key|private[_-]?key)([._-]|$)", re.I)
DEVICES = {"CON", "PRN", "AUX", "NUL", *("COM"+str(i) for i in range(1,10)), *("LPT"+str(i) for i in range(1,10))}

def safe_name(value):
    name = re.sub(r"[^\w.-]", "_", str(value), flags=re.UNICODE).strip(" .")
    if not name or name.split(".")[0].upper() in DEVICES:
        name = "item_" + name
    return name[:70].rstrip(' .') or 'item_'

def safe_path(name):
    if not isinstance(name, str) or "\\" in name or ":" in name or name.startswith("/"):
        raise ValueError(f"Chemin interdit : {name!r}")
    parts = name.split("/")
    if any(not p or p in (".", "..") or p[-1] in ". " or p.split(".")[0].upper() in DEVICES
           or re.search(r'[<>"/\\|?*\x00-\x1f]', p) for p in parts):
        raise ValueError(f"Chemin interdit : {name!r}")
    return PurePosixPath(name)

def secret_path(name):
    return any(SECRET.search(p) or p.lower() in (".env", ".git", ".ssh", "keyring")
               or p.lower().startswith(".env.") or p.lower().endswith((".pem", ".key", ".pfx", ".p12"))
               for p in PurePosixPath(name).parts)

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

def zip_members(z):
    seen = set()
    total = 0
    for info in z.infolist():
        name = info.filename.rstrip("/") if info.is_dir() else info.filename
        safe_path(name)
        key = name.casefold()
        if key in seen:
            raise ValueError(f"Entrée ZIP dupliquée : {name}")
        seen.add(key)
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ValueError(f"Lien symbolique interdit : {name}")
        total += info.file_size
        if total > MAX_TOTAL:
            raise ValueError("Archive trop volumineuse (limite 50 Gio décompressés).")
        if not info.is_dir():
            yield info

@dataclass
class Conversation:
    key: str
    title: str
    project: str
    raw: dict
    source: str

    def messages(self):
        mapping = self.raw.get("mapping")
        if isinstance(mapping, dict):
            current = self.raw.get("current_node")
            if not isinstance(current, str) or current not in mapping:
                # Do not silently choose an arbitrary branch.
                return []
            result, seen = [], set()
            while isinstance(current, str) and current in mapping:
                if current in seen:
                    raise ValueError("Cycle dans la conversation")
                seen.add(current)
                node = mapping[current]
                if not isinstance(node, dict):
                    break
                msg = node.get("message")
                if isinstance(msg, dict):
                    result.append(msg)
                current = node.get("parent")
            return list(reversed(result))
        messages = self.raw.get("messages", [])
        return [m for m in messages if isinstance(m, dict)] if isinstance(messages, list) else []

    def transcript(self):
        lines = ["# " + self.title.replace("\n", " "), "", "Projet : " + self.project, ""]
        messages = self.messages()
        if not messages:
            lines += ["Aucune branche active lisible. Consulter le JSON brut.", ""]
        for msg in messages:
            author = msg.get("author")
            role = author.get("role") if isinstance(author, dict) else msg.get("role", "inconnu")
            content = msg.get("content")
            if isinstance(content, dict):
                parts = content.get("parts", [content.get("text", content)])
                if not isinstance(parts, list):
                    parts = [parts]
                body = "\n\n".join(p if isinstance(p, str) else json.dumps(p, ensure_ascii=False) for p in parts)
            elif isinstance(content, str):
                body = content
            else:
                body = json.dumps(content, ensure_ascii=False)
            lines += ["## " + str(role).replace("\n", " "), "", body, ""]
        return "\n".join(lines)

def parse_conversations(data, source):
    if isinstance(data, dict):
        data = data.get("conversations", [data] if ("mapping" in data or "messages" in data) else None)
    if not isinstance(data, list):
        raise ValueError("Format de conversations non reconnu")
    out = []
    for i, raw in enumerate(data):
        if not isinstance(raw, dict):
            raise ValueError(f"Conversation invalide à l'index {i}")
        title = str(raw.get("title") or "Sans titre")
        # Only explicit names; opaque IDs are not resolved or guessed.
        project = raw.get("project_name") or raw.get("project_title")
        nested = raw.get("project")
        if not project and isinstance(nested, dict):
            project = nested.get("name") or nested.get("title")
        if not isinstance(project, str) or not project.strip():
            project = "Non classé"
        ident = str(raw.get("id") or raw.get("conversation_id") or i)
        key = hashlib.sha256(f"{source}\0{i}\0{ident}".encode()).hexdigest()[:24]
        out.append(Conversation(key, title, project.strip(), raw, source))
    return out

def load_export(path):
    path = Path(path)
    if zipfile.is_zipfile(path):
        result = []
        names = defaultdict(set)
        with zipfile.ZipFile(path) as z:
            infos = list(zip_members(z))
            matches = [i for i in infos if re.fullmatch(r"conversations(?:[-_]\d+)?\.json", PurePosixPath(i.filename).name, re.I)]
            if not matches:
                raise ValueError("Aucun fichier conversations.json ou fragment reconnu")
            for info in sorted(matches, key=lambda x: x.filename):
                if info.file_size > MAX_JSON:
                    raise ValueError("JSON trop volumineux (>512 Mio)")
                with z.open(info) as f:
                    data = json.load(f)
                    result.extend(parse_conversations(data, info.filename))
                    if isinstance(data, dict):
                        for key, values in project_names(data).items():
                            names[key].update(values)
            for info in infos:
                if PurePosixPath(info.filename).name.lower() == "projects.json":
                    if info.file_size > MAX_JSON:
                        raise ValueError("Métadonnées de projets trop volumineuses.")
                    with z.open(info) as stream:
                        for key, values in project_names(json.load(stream)).items():
                            names[key].update(values)
            resolve_projects(result, names)
        return result
    if path.stat().st_size > MAX_JSON:
        raise ValueError("JSON trop volumineux (>512 Mio)")
    with path.open(encoding="utf-8-sig") as f:
        data = json.load(f)
        result = parse_conversations(data, path.name)
        if isinstance(data, dict):
            resolve_projects(result, project_names(data))
        return result

def _regular_tree(root, warnings):
    root = Path(root)
    def linked(p):
        return p.is_symlink() or bool(getattr(p.lstat(), "st_file_attributes", 0) & 0x400)
    if linked(root):
        raise ValueError("Racine liée interdite : " + str(root))
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=lambda e: warnings.append(str(e))):
        directory = Path(directory)
        for d in dirs[:]:
            p = directory / d
            rel = p.relative_to(root).as_posix()
            if linked(p) or secret_path(rel):
                dirs.remove(d)
                warnings.append("Exclu : " + rel)
        for n in names:
            p = directory / n
            rel = p.relative_to(root).as_posix()
            if linked(p) or not p.is_file() or secret_path(rel):
                warnings.append("Exclu : " + rel)
                continue
            try:
                safe_path(rel)
            except ValueError:
                warnings.append("Chemin incompatible : " + rel)
                continue
            yield p, rel

def attachment_candidates(infos):
    return [i for i in infos if not secret_path(i.filename) and
            (PurePosixPath(i.filename).name.startswith("file-") or
             any(p.lower() in ("attachments", "assets", "uploads") for p in PurePosixPath(i.filename).parts[:-1]))]

def inspect_export(path, conversations=None):
    chats = list(conversations) if conversations is not None else load_export(path)
    names = []
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names = [i.filename for i in attachment_candidates(list(zip_members(z)))]
    report = attachment_report(chats, names)
    return {"projects": dict(sorted(Counter(c.project for c in chats).items())),
            "conversation_count": len(chats), **report}

def create_backup(output, conversations, *, codex=None, documents=None, original=None, attachments=False, linked_source=None):
    """Create one portable ZIP; optional inputs must be explicitly selected.
    Original export / unassigned attachments are account-wide, never project-specific.
    """
    output = Path(output).expanduser().absolute()
    if output.exists():
        raise FileExistsError(output)
    if not output.parent.is_dir():
        raise ValueError("Dossier de destination inexistant")
    codex = expand_path(codex) if codex else None
    documents = expand_path(documents) if documents else None
    if documents and runtime_root(documents):
        raise ValueError("AppData/OpenAI/Codex est un dossier de runtimes, pas de documents. Retirer cette source.")
    for source_root in (codex, documents):
        if source_root and output.resolve().is_relative_to(Path(source_root).resolve()):
            raise ValueError("La destination doit être hors des dossiers sources.")
    conversations = list(conversations)
    if linked_source and (attachments or original):
        raise ValueError("Choisir les pièces jointes liées OU la sauvegarde du compte entier.")
    warnings, entries, index = [], {}, []
    codex_counts = None
    used_names = set()
    total = 0
    with tempfile.TemporaryDirectory(prefix="migrationtool-", dir=output.parent) as temp:
        staging = Path(temp) / "backup.zip"
        with zipfile.ZipFile(staging, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            def write(name, stream):
                nonlocal total
                safe_path(name)
                key = name.casefold()
                if key in used_names:
                    raise ValueError("Collision de chemins : " + name)
                used_names.add(key)
                digest = hashlib.sha256()
                size = 0
                with z.open(name, "w", force_zip64=True) as target:
                    while True:
                        chunk = stream.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        total += len(chunk)
                        if total > MAX_TOTAL - 1024 * 1024:
                            raise ValueError("Sauvegarde trop volumineuse")
                        digest.update(chunk)
                        target.write(chunk)
                entries[name] = {"sha256": digest.hexdigest(), "size": size}

            def put(name, data):
                import io
                write(name, io.BytesIO(data))

            def local(name, path):
                with path.open("rb") as f:
                    write(name, f)

            projects = {}
            for c in conversations:
                label = c.project.strip() or "Non classé"
                folder = safe_name(label) + "-" + hashlib.sha256(label.encode()).hexdigest()[:12]
                base = "projects/" + folder
                projects[base] = label
                prefix = base + "/conversations/" + safe_name(c.title) + "-" + c.key
                try:
                    transcript = c.transcript()
                except ValueError as exc:
                    warnings.append(c.title + ": " + str(exc))
                    transcript = "# " + c.title + "\n\nBranche illisible ; consulter le JSON brut."
                put(prefix + ".json", json_bytes(c.raw))
                put(prefix + ".md", transcript.encode("utf-8"))
                put(prefix + ".html", ("<!doctype html><html lang='fr'><meta charset='utf-8'><title>Conversation</title><pre style='white-space:pre-wrap;overflow-wrap:anywhere'>" + html.escape(transcript) + "</pre></html>").encode("utf-8"))
                index.append({"id": c.key, "title": c.title, "project": label, "path": prefix, "source": c.source})
            for base, label in projects.items():
                put(base + "/manifest.json", json_bytes({"project": label, "conversations": [i for i in index if i["path"].startswith(base + "/")]}))
                for filename, title in (("MEMORY.md", "Mémoire"), ("PROJECT_INSTRUCTIONS.md", "Instructions"), ("HANDOVER.md", "Passation")):
                    put(base + "/" + filename, ("# " + title + "\n\nÀ compléter à partir des sources accessibles. La mémoire serveur n'est pas exportée automatiquement.\n").encode())
            if documents:
                for p, rel in _regular_tree(documents, warnings):
                    if p.resolve().is_relative_to(Path(temp).resolve()) or p.resolve() == output.resolve():
                        continue
                    local("documents/" + rel, p)
            if codex:
                database_inventory = []
                codex_counts = capture_codex(codex, temp, local, _regular_tree, warnings, secret_path, database_inventory)
                put("codex_inventory.json", json_bytes({
                    "counts": codex_counts,
                    "databases": database_inventory,
                    "files": sorted(name for name in entries if name.startswith("codex/")),
                    "notes": ["Bases SQLite reconnues consolidées avec WAL sur une copie privée.",
                              "Configuration, authentification, caches, runtimes et bases non reconnues non copiés.",
                              "Inventaire des tables sur les copies SQLite : aucun export séparé de lignes ni interprétation du schéma.",
                              "Les nombres de fichiers ne sont pas des nombres de conversations ou de souvenirs.",
                              "Données privées : sauvegarde documentaire, pas de réinjection dans Codex."]}))
            if original:
                p = Path(original)
                local("account/original/" + safe_name(p.name), p)
            if attachments:
                if not original or not zipfile.is_zipfile(original):
                    raise ValueError("Pièces jointes : export ZIP original requis")
                with zipfile.ZipFile(original) as src:
                    for info in zip_members(src):
                        name = info.filename
                        # Unknown asset associations: preserve only obvious file assets, account-wide.
                        if not (PurePosixPath(name).name.startswith("file-") or
                                any(p.lower() in ("attachments", "assets", "uploads") for p in PurePosixPath(name).parts[:-1])):
                            continue
                        if secret_path(name):
                            warnings.append("Pièce jointe exclue : " + name)
                            continue
                        with src.open(info) as f:
                            write("account/attachments/" + name, f)
                warnings.append("Pièces jointes : sélection heuristique, association aux chats non garantie.")
            if linked_source:
                if not zipfile.is_zipfile(linked_source):
                    raise ValueError("Pièces jointes liées : export ZIP requis.")
                # Resolve against all source chats to detect conflicts with unselected IDs.
                all_chats = load_export(linked_source)
                all_by_key = {c.key: c for c in all_chats}
                if any(c.key not in all_by_key or c.raw != all_by_key[c.key].raw for c in conversations):
                    raise ValueError("Les conversations sélectionnées ne correspondent pas à cet export.")
                with zipfile.ZipFile(linked_source) as src:
                    candidates = attachment_candidates(list(zip_members(src)))
                    infos = {i.filename: i for i in candidates}
                    report = attachment_report(all_chats, infos)
                    records = {c.key: report["conversations"][c.key] for c in conversations}
                    linked = sorted({r["candidates"][0] for rows in records.values()
                                     for r in rows if r["status"] == "matched"})
                    for name in linked:
                        with src.open(infos[name]) as stream:
                            write("linked_attachments/" + name, stream)
                    for rows in records.values():
                        for record in rows:
                            if record["status"] == "matched":
                                record["archive_path"] = "linked_attachments/" + record["candidates"][0]
                            elif record["status"] == "ambiguous":
                                record["candidate_count"] = len(record["candidates"])
                                record["candidates"] = []
                    put("linked_attachments/index.json", json_bytes({"conversations": records}))
                    unresolved = sum(r["status"] != "matched" for rows in records.values() for r in rows)
                    warnings.append(f"Pièces jointes liées : {len(linked)} fichiers copiés, {unresolved} références non résolues. Formats inconnus non pris en charge.")
            put("index.json", json_bytes(index))
            put("RESTORE.md", ("# Restauration\n\nVérifier puis extraire avec MigrationTool dans un nouveau dossier. Importer les Markdown pertinents et les documents dans un nouveau projet ChatGPT. Copier les instructions manuellement. Les fichiers Codex sont des références locales, pas une restauration de compte. Ne pas écraser .codex. Cette archive peut contenir des données privées ; elle n'est pas chiffrée.\n").encode())
            manifest = {"schema": VERSION, "created_utc": datetime.now(timezone.utc).isoformat(),
                        "conversations": len(index), "warnings": warnings, "files": entries}
            if codex_counts is not None:
                manifest["codex"] = codex_counts
            data = json_bytes(manifest)
            if len(data) > MAX_MANIFEST:
                raise ValueError("Manifeste trop volumineux")
            z.writestr("manifest.json", data)
        verify_backup(staging)
        # Exclusive destination; never overwrite existing archive.
        with staging.open("rb") as source:
            with output.open("xb") as target:
                try:
                    shutil.copyfileobj(source, target)
                except BaseException:
                    target.close()
                    output.unlink(missing_ok=True)
                    raise
    return manifest

def _verify_open(z, target=None):
    infos = {i.filename: i for i in zip_members(z)}
    if "manifest.json" not in infos or infos["manifest.json"].file_size > MAX_MANIFEST:
        raise ValueError("Manifeste absent ou trop volumineux")
    manifest = json.loads(z.read("manifest.json"))
    if manifest.get("schema") != VERSION or not isinstance(manifest.get("files"), dict):
        raise ValueError("Version de manifeste incompatible")
    expected = manifest["files"]
    if set(infos) != set(expected) | {"manifest.json"}:
        raise ValueError("Inventaire de fichiers incohérent")
    for name, metadata in expected.items():
        path = safe_path(name)
        if infos[name].file_size != metadata["size"]:
            raise ValueError("Taille incorrecte : " + name)
        digest = hashlib.sha256()
        destination = None
        try:
            if target is not None:
                destination_path = target.joinpath(*path.parts)
                destination_path.parent.mkdir(parents=True, exist_ok=True)
                destination = destination_path.open("xb")
            with z.open(infos[name]) as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(chunk)
                    if destination:
                        destination.write(chunk)
            if digest.hexdigest() != metadata["sha256"]:
                raise ValueError("Intégrité incorrecte : " + name)
        finally:
            if destination:
                destination.close()
    if target is not None:
        (target / "manifest.json").write_bytes(z.read("manifest.json"))
    return manifest

def verify_backup(path):
    with zipfile.ZipFile(path) as z:
        return _verify_open(z)

def restore_backup(path, destination):
    destination = Path(destination).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    # Exclusive directory; remove only the directory we created on failure.
    destination.mkdir()
    try:
        with zipfile.ZipFile(path) as z:
            return _verify_open(z, destination)
    except BaseException:
        shutil.rmtree(destination)
        raise

def compare_backups(old, new):
    """Compare two fully verified independent snapshots by path and digest."""
    a = verify_backup(old)["files"]
    b = verify_backup(new)["files"]
    shared = set(a) & set(b)
    changed = sorted(name for name in shared if a[name] != b[name])
    return {"added": sorted(set(b) - set(a)),
            "removed": sorted(set(a) - set(b)),
            "changed": changed,
            "unchanged": len(shared) - len(changed)}
