"""Conservative adapters for explicit project and file metadata."""
import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

FILE_ID = re.compile(r"file-[A-Za-z0-9_-]+")
POINTER = re.compile(r"(?:file-service|sediment)://(file-[A-Za-z0-9_-]+)")

def project_names(data):
    if isinstance(data, dict):
        data = data.get("projects", [])
    result = defaultdict(set)
    if isinstance(data, list):
        for record in data:
            if not isinstance(record, dict):
                continue
            key = record.get("project_id") or record.get("id")
            name = record.get("name") or record.get("title")
            if isinstance(key, str) and key.strip() and isinstance(name, str) and name.strip():
                result[key].add(name.strip())
    return result

def resolve_projects(chats, names):
    for chat in chats:
        key = chat.raw.get("project_id")
        if chat.project == "Non classé" and isinstance(key, str) and len(names.get(key, ())) == 1:
            chat.project = next(iter(names[key]))

def file_references(chat):
    found = set()
    mapping = chat.raw.get("mapping")
    messages = ([node.get("message") for node in mapping.values() if isinstance(node, dict)]
                if isinstance(mapping, dict) else chat.raw.get("messages", []))
    if not isinstance(messages, list):
        messages = []

    def add(value):
        if isinstance(value, str) and FILE_ID.fullmatch(value):
            found.add(value)

    stack = [{"attachments": chat.raw.get("attachments")}]
    for message in messages:
        if isinstance(message, dict):
            stack.extend([message.get("metadata"), message.get("content"),
                          {"attachments": message.get("attachments")}])
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, dict):
            add(item.get("file_id"))
            pointer = item.get("asset_pointer")
            if isinstance(pointer, str):
                match = POINTER.fullmatch(pointer)
                if match:
                    found.add(match.group(1))
            attachments = item.get("attachments")
            if isinstance(attachments, list):
                for a in attachments:
                    if isinstance(a, dict):
                        add(a.get("id"))
                        add(a.get("file_id"))
            stack.extend(v for v in item.values() if isinstance(v, (list, dict)))
    return sorted(found)

def attachment_report(chats, candidates):
    """Match exact basenames/stems or file-ID-originalname conventions.
    If a filename could match multiple referenced IDs, all those IDs are ambiguous.
    """
    refs = {c.key: file_references(c) for c in chats}
    ids = {i for values in refs.values() for i in values}
    options = defaultdict(set)
    ambiguous_ids = set()
    names = sorted(set(candidates))
    for name in names:
        base = PurePosixPath(name).name
        keys = {base, PurePosixPath(base).stem}
        keys.update(base[:p] for p, ch in enumerate(base) if ch == "-" and p > 5)
        matched = keys & ids
        if len(matched) > 1:
            ambiguous_ids.update(matched)
        for key in matched:
            options[key].add(name)
    records, used = {}, set()
    for key, values in refs.items():
        records[key] = []
        for file_id in values:
            paths = sorted(options[file_id])
            status = ("ambiguous" if file_id in ambiguous_ids or len(paths) > 1
                      else "matched" if paths else "missing")
            if status == "matched":
                used.add(paths[0])
            records[key].append({"file_id": file_id, "status": status, "candidates": paths})
    return {"conversations": records, "unassociated": sorted(set(names) - used),
            "candidate_count": len(names)}
