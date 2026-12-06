"""Read-only local project browser for a verified MigrationTool ZIP.

Derived text is generated in a temporary private directory beside the ZIP.
No native account import, automatic launching of archived files or persistent index.
"""
import hashlib
import json
import os
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from .core import _verify_open, safe_path, secret_path
from .codex_portable import prepare_migration, copy_checked, key

MAX_PREVIEW = 2 * 1024**2
MAX_INDEX = 64 * 1024**2
TEXT_SUFFIXES = {".md", ".txt", ".json", ".jsonl", ".csv", ".yaml", ".yml", ".toml", ".py", ".js", ".ts", ".xml", ".ini", ".rst", ".log"}

def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))

@dataclass(frozen=True)
class Entry:
    project: str
    category: str
    title: str
    source: str
    path: str = ""
    derived: bool = False
    note: str = ""

class ProjectLibrary:
    def __init__(self, archive):
        self.archive = Path(archive).resolve()
        self._tmp = None
        self._closed = False
        self.entries = []
        self.projects = {}
        self.roots = {}
        self.goals = {}
        self.warnings = []
        try:
            with zipfile.ZipFile(self.archive) as z:
                self.files = _verify_open(z)["files"]
                if "index.json" in self.files:
                    index = self._json_zip(z, "index.json")
                    if not isinstance(index, list):
                        raise ValueError("Index ChatGPT non reconnu.")
                    for chat in index:
                        if not isinstance(chat, dict) or not isinstance(chat.get("path"), str):
                            continue
                        prefix = chat["path"]
                        parts = safe_path(prefix).parts
                        if len(parts) != 4 or parts[0] != "projects" or parts[2] != "conversations":
                            continue
                        pid = "chatgpt:" + parts[1]
                        self.projects[pid] = "ChatGPT — " + str(chat.get("project") or "Non classé")
                        md = prefix + ".md"
                        if md in self.files:
                            self.entries.append(Entry(pid, "Conversation", str(chat.get("title") or "Sans titre"), "ChatGPT", md))
                    for pid in list(self.projects):
                        base = "projects/" + pid.split(":", 1)[1] + "/"
                        for file in ("MEMORY.md", "PROJECT_INSTRUCTIONS.md", "HANDOVER.md"):
                            if base + file in self.files:
                                self.entries.append(Entry(pid, "Document", file, "ChatGPT", base + file,
                                                          note="Peut être un modèle non renseigné."))
            if any(n.startswith("codex/") for n in self.files):
                # Private session cache, no writes into the source installation.
                self._tmp = tempfile.TemporaryDirectory(prefix="migrationtool-library-", dir=self.archive.parent)
                self.derived = Path(self._tmp.name) / "documents"
                report = prepare_migration(self.archive, self.derived)
                self.warnings.extend(report["warnings"])
                self._codex_entries()
            if not self.projects:
                self.projects["none"] = "Aucun projet identifié"
        except BaseException:
            self.close()
            raise

    def close(self):
        self._closed = True
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None

    def _json_zip(self, z, name):
        if self.files[name]["size"] > MAX_INDEX:
            raise ValueError("Index trop volumineux.")
        raw = z.read(name)
        if hashlib.sha256(raw).hexdigest() != self.files[name]["sha256"]:
            raise ValueError("Index altéré.")
        return json.loads(raw)

    def _json_derived(self, name):
        path = self.derived / name
        if path.stat().st_size > MAX_INDEX:
            raise ValueError("Index documentaire trop volumineux.")
        return json.loads(path.read_text(encoding="utf-8"))

    def _codex_entries(self):
        projects = self._json_derived("PROJECTS.json")
        threads = self._json_derived("THREADS.json")
        catalogs = self._json_derived("CATALOG.json")
        self.projects["codex:unclassified"] = "Codex — Non classé"
        ids = {}
        for project in projects:
            pid = project["id"]
            group = "codex:project:" + key(pid)
            ids[pid] = group
            self.projects[group] = "Codex — " + (project.get("name") or "Projet " + key(pid)[:8])
            self.roots[group] = [r for r in project.get("roots", []) if isinstance(r, str)]
            for title, path in (("Instructions AGENTS.md", project.get("instructions")),
                                ("Passation", "projects/" + key(pid) + "/HANDOVER.md")):
                if path and (self.derived / path).is_file():
                    self.entries.append(Entry(group, "Document", title, "Codex", path, True))
        used_rollouts = set()
        for thread in threads:
            group = ids.get(thread.get("project_id"), "codex:unclassified")
            title = thread.get("title") or "Conversation " + key(thread["id"])[:8]
            if thread.get("history_path"):
                self.entries.append(Entry(group, "Conversation", title, "SQLite", thread["history_path"], True,
                                          "Messages reconnus seulement."))
            for path in thread.get("rollout_paths", []):
                used_rollouts.add(path)
                self.entries.append(Entry(group, "Conversation", title, "Session JSONL/ZST", path, True,
                                          "Source distincte ; peut recouper SQLite."))
            if not thread.get("history_path") and not thread.get("rollout_paths"):
                self.entries.append(Entry(group, "Catalogue", title, "Base d'état",
                                          note="Aucune transcription reconnue pour cette entrée."))
            for goal in thread.get("goals", []):
                if isinstance(goal, dict):
                    self.goals.setdefault(group, []).append({
                        "conversation": title,
                        "objective": goal.get("objective"),
                        "status": goal.get("status"),
                        "created_at_ms": goal.get("created_at_ms"),
                        "updated_at_ms": goal.get("updated_at_ms"),
                    })
            if thread.get("memory_path"):
                self.entries.append(Entry(group, "Mémoire", title, "SQLite", thread["memory_path"], True))
        # Never conflate independent catalogs with recovered conversations.
        for row in catalogs:
            group = ids.get(row.get("project_id"), "codex:unclassified")
            self.entries.append(Entry(group, "Catalogue", row.get("display_title") or "Sans titre",
                                      row["source"], note="Référence de catalogue uniquement ; contenu non garanti."))
        for path in sorted((self.derived / "rollouts").glob("*.md")):
            rel = path.relative_to(self.derived).as_posix()
            if rel not in used_rollouts:
                self.entries.append(Entry("codex:unclassified", "Conversation", "Session non associée", "JSONL/ZST", rel, True))
        for name in sorted(self.files):
            parts = PurePosixPath(name).parts
            if len(parts) < 4 or parts[:2] != ("codex", ".chatgpt-projects") or parts[2] not in ids or secret_path(name):
                continue
            self.entries.append(Entry(ids[parts[2]], "Fichier", "/".join(parts[3:]), "Archive", name))
        self.entries.append(Entry("codex:unclassified", "Document", "Rapport d'extraction", "Codex", "REPORT.json", True))

    def _path(self, entry):
        if self._closed or entry not in self.entries or not entry.path:
            raise ValueError("Document indisponible.")
        safe_path(entry.path)
        if entry.derived:
            path = self.derived.joinpath(*PurePosixPath(entry.path).parts)
            if not path.resolve().is_relative_to(self.derived.resolve()) or path.is_symlink() or not path.is_file():
                raise ValueError("Document temporaire invalide.")
            return path
        if entry.path not in self.files or secret_path(entry.path):
            raise ValueError("Document non autorisé.")
        return None

    def preview(self, entry):
        if not entry.path:
            return entry.note
        path = self._path(entry)
        if PurePosixPath(entry.path).suffix.lower() not in TEXT_SUFFIXES:
            return "Fichier non textuel. Utiliser Exporter le fichier ; aucune ouverture automatique."
        if path is not None:
            with path.open("rb") as src:
                raw = src.read(MAX_PREVIEW + 1)
        else:
            with zipfile.ZipFile(self.archive) as z, z.open(entry.path) as src:
                # Read full only if bounded; otherwise no unverified preview.
                if self.files[entry.path]["size"] > MAX_PREVIEW:
                    return "Fichier trop volumineux pour l'aperçu (2 Mio). Exporter le document."
                raw = src.read(MAX_PREVIEW + 1)
            if hashlib.sha256(raw).hexdigest() != self.files[entry.path]["sha256"]:
                raise ValueError("Fichier source modifié.")
        return raw[:MAX_PREVIEW].decode("utf-8", errors="replace") + (
            "\n\n[Aperçu limité aux premiers 2 Mio.]" if len(raw) > MAX_PREVIEW else "")

    def search(self, project=None, query="", full_text=False):
        if self._closed:
            raise ValueError("Bibliothèque fermée.")
        q = normalize(query.strip())
        results = []
        for i, entry in enumerate(self.entries):
            if project is not None and entry.project != project:
                continue
            if not q or q in normalize(entry.title + " " + entry.category + " " + entry.source) or (
                full_text and entry.path and q in normalize(self.preview(entry))):
                results.append(i)
        return results

    def export(self, entry, output):
        path = self._path(entry)
        output = Path(output).expanduser().absolute()
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        root = Path(os.path.expandvars(os.environ.get("CODEX_HOME") or str(Path.home() / ".codex"))).expanduser().resolve()
        if output.resolve().is_relative_to(root) or ".codex" in [p.casefold() for p in output.parts]:
            raise ValueError("Destination hors de Codex requise.")
        if path is not None:
            with path.open("rb") as src, output.open("xb") as dst:
                try:
                    import shutil
                    shutil.copyfileobj(src, dst)
                except BaseException:
                    dst.close()
                    output.unlink(missing_ok=True)
                    raise
        else:
            # Stage before exclusive publication so failed verification leaves no output.
            with tempfile.TemporaryDirectory(prefix="migrationtool-export-", dir=output.parent) as tmp:
                staged = Path(tmp) / "file"
                with zipfile.ZipFile(self.archive) as z:
                    copy_checked(z, entry.path, staged, self.files[entry.path])
                with staged.open("rb") as src, output.open("xb") as dst:
                    try:
                        import shutil
                        shutil.copyfileobj(src, dst)
                    except BaseException:
                        dst.close()
                        output.unlink(missing_ok=True)
                        raise
