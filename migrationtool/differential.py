"""Differential backups: one independent full base plus one delta."""
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path
from .core import (_verify_open, verify_backup, restore_backup, safe_path,
                   zip_members, MAX_MANIFEST, json_bytes)

FORMAT = "migrationtool-differential-v1"
MAX_DESCRIPTOR = 2 * MAX_MANIFEST + 1024 * 1024

def fingerprint(manifest):
    canonical = json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

def changes(base, target):
    return {name for name, value in target["files"].items()
            if base["files"].get(name) != value}

def copy_entry(source, source_name, target, target_name, metadata):
    safe_path(target_name)
    digest = hashlib.sha256()
    size = 0
    with source.open(source_name) as reader, target.open(target_name, "w", force_zip64=True) as writer:
        for chunk in iter(lambda: reader.read(1024 * 1024), b""):
            size += len(chunk)
            if size > metadata["size"]:
                raise ValueError("Taille incorrecte : " + source_name)
            digest.update(chunk)
            writer.write(chunk)
    if size != metadata["size"] or digest.hexdigest() != metadata["sha256"]:
        raise ValueError("Intégrité incorrecte : " + source_name)

def publish(staging, output):
    output = Path(output)
    with staging.open("rb") as src, output.open("xb") as dst:
        try:
            shutil.copyfileobj(src, dst)
        except BaseException:
            dst.close()
            output.unlink(missing_ok=True)
            raise

def create_differential(base, latest, output):
    output = Path(output).expanduser().absolute()
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix="migrationtool-delta-", dir=output.parent) as tmp:
        staged = Path(tmp) / "delta.zip"
        with zipfile.ZipFile(base) as old, zipfile.ZipFile(latest) as new:
            a, b = _verify_open(old), _verify_open(new)
            changed = changes(a, b)
            removed = sorted(set(a["files"]) - set(b["files"]))
            descriptor = {"format": FORMAT, "base": fingerprint(a), "target": b,
                          "changed": sorted(changed), "removed": removed}
            encoded = json_bytes(descriptor)
            if len(encoded) > MAX_DESCRIPTOR:
                raise ValueError("Descripteur différentiel trop volumineux.")
            with zipfile.ZipFile(staged, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
                z.writestr("delta.json", encoded)
                for name in sorted(changed):
                    copy_entry(new, name, z, "payload/" + name, b["files"][name])
        # Reconstruct and verify before publishing the delta.
        recovered = Path(tmp) / "check.zip"
        rebuild_full(base, staged, recovered)
        if verify_backup(recovered) != b:
            raise ValueError("Le contrôle de reconstruction a échoué.")
        publish(staged, output)
    return {"changed": len(changed), "removed": len(removed),
            "unchanged": len(b["files"]) - len(changed)}

def read_descriptor(base_manifest, delta):
    infos = {i.filename: i for i in zip_members(delta)}
    if "delta.json" not in infos or infos["delta.json"].file_size > MAX_DESCRIPTOR:
        raise ValueError("Descripteur différentiel absent ou trop volumineux.")
    d = json.loads(delta.read("delta.json"))
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise ValueError("Format différentiel non reconnu.")
    if d.get("base") != fingerprint(base_manifest):
        raise ValueError("La sauvegarde complète de référence ne correspond pas.")
    target = d.get("target")
    if not isinstance(target, dict) or target.get("schema") != 1 or not isinstance(target.get("files"), dict):
        raise ValueError("Manifeste cible invalide.")
    for name, metadata in target["files"].items():
        safe_path(name)
        if (name.casefold() == "manifest.json" or not isinstance(metadata, dict)
                or type(metadata.get("size")) is not int or metadata["size"] < 0
                or not isinstance(metadata.get("sha256"), str) or len(metadata["sha256"]) != 64):
            raise ValueError("Métadonnées cibles invalides.")
    from .core import MAX_TOTAL
    if sum(m["size"] for m in target["files"].values()) > MAX_TOTAL:
        raise ValueError("Cible trop volumineuse.")
    changed = changes(base_manifest, target)
    removed = sorted(set(base_manifest["files"]) - set(target["files"]))
    if d.get("changed") != sorted(changed) or d.get("removed") != removed:
        raise ValueError("Inventaire différentiel incohérent.")
    if set(infos) != {"delta.json"} | {"payload/" + n for n in changed}:
        raise ValueError("Contenu différentiel incohérent.")
    return target, changed

def rebuild_full(base, delta, output):
    """Produce a standalone, fully verified snapshot without changing inputs."""
    output = Path(output).expanduser().absolute()
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix="migrationtool-rebuild-", dir=output.parent) as tmp:
        staged = Path(tmp) / "full.zip"
        with zipfile.ZipFile(base) as a, zipfile.ZipFile(delta) as d:
            base_manifest = _verify_open(a)
            target, changed = read_descriptor(base_manifest, d)
            data = json_bytes(target)
            if len(data) > MAX_MANIFEST:
                raise ValueError("Manifeste cible trop volumineux.")
            with zipfile.ZipFile(staged, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
                for name, metadata in sorted(target["files"].items()):
                    copy_entry(d if name in changed else a,
                               "payload/" + name if name in changed else name, z, name, metadata)
                z.writestr("manifest.json", data)
        verify_backup(staged)
        publish(staged, output)
    return target

def restore_differential(base, delta, destination):
    destination = Path(destination).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(prefix="migrationtool-restore-", dir=destination.parent) as tmp:
        full = Path(tmp) / "full.zip"
        rebuild_full(base, delta, full)
        return restore_backup(full, destination)
