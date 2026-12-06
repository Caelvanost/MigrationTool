"""Explicit, portable backup settings. No credentials or automatic execution."""
import json
from pathlib import Path
from .core import load_export, create_backup, json_bytes
from .catalog import apply_profile

FIELDS = {"export", "codex", "documents", "classification", "project", "attachment_mode"}
MODES = {"none", "original", "account", "linked"}

def validate(settings):
    if not isinstance(settings, dict) or set(settings) != FIELDS:
        raise ValueError("Champs du profil de sauvegarde invalides.")
    for key in FIELDS - {"attachment_mode"}:
        value = settings[key]
        if value is not None and (not isinstance(value, str) or not value.strip() or "\0" in value):
            raise ValueError("Valeur de profil invalide : " + key)
    if settings["attachment_mode"] not in MODES:
        raise ValueError("Mode de pièces jointes invalide.")
    if not settings["export"] and (settings["classification"] or settings["project"] or settings["attachment_mode"] != "none"):
        raise ValueError("Un export ChatGPT est requis pour ces options.")
    if not any(settings[k] for k in ("export", "codex", "documents")):
        raise ValueError("Aucune source sélectionnée.")
    return dict(settings)

def save_backup_profile(path, settings):
    settings = validate(settings)
    data = json_bytes({"schema": 1, "settings": settings})
    if len(data) > 1024 * 1024:
        raise ValueError("Profil trop volumineux.")
    path = Path(path)
    with path.open("xb") as f:
        try:
            f.write(data)
        except BaseException:
            f.close()
            path.unlink(missing_ok=True)
            raise

def load_backup_profile(path):
    path = Path(path)
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("Profil trop volumineux.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError("Version de profil non reconnue.")
    return validate(data.get("settings"))

def run_backup_profile(settings, output, *, export_override=None):
    settings = validate(settings)
    if export_override is not None:
        settings["export"] = str(export_override)
        settings = validate(settings)
    chats = load_export(settings["export"]) if settings["export"] else []
    if settings["classification"]:
        report = apply_profile(settings["classification"], chats)
        if report["ambiguous"]:
            raise ValueError("Classement ambigu : corriger le profil avant sauvegarde.")
    if settings["project"]:
        chats = [c for c in chats if c.project == settings["project"]]
        if not chats:
            raise ValueError("Aucune conversation ne correspond au projet demandé.")
    mode = settings["attachment_mode"]
    return create_backup(output, chats, codex=settings["codex"], documents=settings["documents"],
                         original=settings["export"] if mode in ("original", "account") else None,
                         attachments=mode == "account",
                         linked_source=settings["export"] if mode == "linked" else None)
