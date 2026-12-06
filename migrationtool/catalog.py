"""Portable classifications and local full-text search; no automatic disk cache."""
import hashlib
import json
import unicodedata
from collections import Counter
from pathlib import Path
from .core import json_bytes

MAX_PROFILE = 16 * 1024 * 1024

def identity(chat):
    """Stable for official IDs across reordered/sharded exports.
    Without an ID, only an identical raw object can be matched safely.
    """
    for field in ("id", "conversation_id"):
        value = chat.raw.get(field)
        if isinstance(value, str) and value.strip():
            return "id:" + hashlib.sha256(value.encode("utf-8")).hexdigest()
    raw = json.dumps(chat.raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "raw:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()

def save_profile(path, chats):
    chats = list(chats)
    counts = Counter(identity(c) for c in chats)
    assignments = {identity(c): c.project for c in chats if counts[identity(c)] == 1}
    data = json_bytes({"schema": 1, "assignments": assignments})
    if len(data) > MAX_PROFILE:
        raise ValueError("Fichier de classement trop volumineux.")
    path = Path(path)
    with path.open("xb") as target:
        try:
            target.write(data)
        except BaseException:
            target.close()
            path.unlink(missing_ok=True)
            raise
    return {"saved": len(assignments), "ambiguous": sum(n for n in counts.values() if n > 1)}

def apply_profile(path, chats):
    """Validate entire file before updating any conversation."""
    path = Path(path)
    if path.stat().st_size > MAX_PROFILE:
        raise ValueError("Fichier de classement trop volumineux.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("assignments"), dict):
        raise ValueError("Format de classement non reconnu.")
    assignments = data["assignments"]
    if any(not isinstance(k, str) or not isinstance(v, str) or not v.strip()
           or len(v) > 1024 for k, v in assignments.items()):
        raise ValueError("Affectation de projet invalide.")
    chats = list(chats)
    counts = Counter(identity(c) for c in chats)
    applied = set()
    ambiguous = 0
    for c in chats:
        key = identity(c)
        if key not in assignments:
            continue
        if counts[key] != 1:
            ambiguous += 1
            continue
        c.project = assignments[key]
        applied.add(key)
    return {"matched": len(applied), "unmatched": len(set(assignments) - set(counts)), "ambiguous": ambiguous}

def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value).casefold())
                   if not unicodedata.combining(c))

def searchable_content(chat):
    """Include all message branches, not metadata unrelated to message content."""
    mapping = chat.raw.get("mapping")
    if isinstance(mapping, dict):
        messages = [node.get("message") for node in mapping.values() if isinstance(node, dict)]
    else:
        messages = chat.raw.get("messages", [])
    if not isinstance(messages, list):
        return ""
    return normalize("\n".join(json.dumps(m.get("content"), ensure_ascii=False)
                               for m in messages if isinstance(m, dict)))

def matches(chat, query, content=None):
    text = normalize(chat.title + " " + chat.project)
    if content is not None:
        text += " " + content
    return all(token in text for token in normalize(query).split())
