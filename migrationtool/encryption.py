"""Versioned password-protected container for local backups.

AES-256-GCM via cryptography, PBKDF2-HMAC-SHA256 via hashlib.
The complete header is authenticated. Never publish unauthenticated plaintext.
No password logging, persistence, network, or automatic source deletion.
"""
import hashlib
import os
import shutil
import stat
import struct
import tempfile
from pathlib import Path

MAGIC = b"MTENC001"
HEADER = struct.Struct(">8s16s12sQ")
ITERATIONS = 600_000
TAG_SIZE = 16
CHUNK = 1024 * 1024
# Below the single-message AES-GCM limit (2**36 - 32 bytes).
MAX_SIZE = 55 * 1024**3

def _crypto():
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from cryptography.exceptions import InvalidTag
    except ImportError as exc:
        raise RuntimeError("Installer le chiffrement : python -m pip install -r requirements-crypto.txt") from exc
    return Cipher, algorithms, modes, InvalidTag

def _key(password, salt):
    if not isinstance(password, str) or not password or len(password) > 1024:
        raise ValueError("Mot de passe invalide (1 à 1024 caractères).")
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS, dklen=32)

def _paths(source, output):
    source, output = Path(source).expanduser().absolute(), Path(output).expanduser().absolute()
    if not source.is_file() or source.is_symlink() or getattr(source.lstat(), "st_file_attributes", 0) & 0x400:
        raise ValueError("Choisir un fichier source ordinaire, non lié.")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if not output.parent.is_dir():
        raise ValueError("Le dossier de destination n'existe pas.")
    return source, output

def _publish(staged, output):
    # Exclusive publication. Never delete or overwrite a pre-existing output.
    with staged.open("rb") as src:
        with output.open("xb") as dst:
            try:
                shutil.copyfileobj(src, dst, CHUNK)
                dst.flush()
                os.fsync(dst.fileno())
            except BaseException:
                dst.close()
                output.unlink(missing_ok=True)
                raise

def _encrypt(source, target, password):
    Cipher, algorithms, modes, _ = _crypto()
    with source.open("rb") as src:
        size = os.fstat(src.fileno()).st_size
        if size > MAX_SIZE:
            raise ValueError("Fichier trop volumineux (limite 55 Gio).")
        salt, nonce = os.urandom(16), os.urandom(12)
        header = HEADER.pack(MAGIC, salt, nonce, size)
        enc = Cipher(algorithms.AES(_key(password, salt)), modes.GCM(nonce)).encryptor()
        enc.authenticate_additional_data(header)
        with target.open("xb") as dst:
            dst.write(header)
            remaining = size
            while remaining:
                chunk = src.read(min(CHUNK, remaining))
                if not chunk:
                    raise ValueError("Le fichier source a changé pendant le chiffrement.")
                dst.write(enc.update(chunk))
                remaining -= len(chunk)
            if src.read(1):
                raise ValueError("Le fichier source a changé pendant le chiffrement.")
            dst.write(enc.finalize())
            dst.write(enc.tag)

def _decrypt(source, password, target=None):
    """If target is absent, authenticate without writing any plaintext."""
    Cipher, algorithms, modes, InvalidTag = _crypto()
    with source.open("rb") as src:
        header = src.read(HEADER.size)
        if len(header) != HEADER.size:
            raise ValueError("Conteneur chiffré tronqué.")
        magic, salt, nonce, size = HEADER.unpack(header)
        if magic != MAGIC or size > MAX_SIZE:
            raise ValueError("Format chiffré incompatible ou taille invalide.")
        if os.fstat(src.fileno()).st_size != HEADER.size + size + TAG_SIZE:
            raise ValueError("Taille du conteneur chiffré incorrecte.")
        src.seek(HEADER.size + size)
        tag = src.read(TAG_SIZE)
        src.seek(HEADER.size)
        dec = Cipher(algorithms.AES(_key(password, salt)), modes.GCM(nonce, tag)).decryptor()
        dec.authenticate_additional_data(header)
        dst = target.open("xb") if target is not None else None
        try:
            remaining = size
            while remaining:
                chunk = src.read(min(CHUNK, remaining))
                if not chunk:
                    raise ValueError("Conteneur chiffré tronqué.")
                plain = dec.update(chunk)
                if dst is not None:
                    dst.write(plain)
                remaining -= len(chunk)
            plain = dec.finalize()
            if dst is not None:
                dst.write(plain)
            if src.read(TAG_SIZE) != tag or src.read(1):
                raise ValueError("Le conteneur a changé pendant la vérification.")
        except InvalidTag as exc:
            raise ValueError("Mot de passe incorrect ou fichier altéré.") from exc
        finally:
            if dst is not None:
                dst.close()
    return size

def encrypt_file(source, output, password):
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError("Choisir une phrase de passe d'au moins 12 caractères.")
    source, output = _paths(source, output)
    with tempfile.TemporaryDirectory(prefix="migrationtool-encrypt-", dir=output.parent) as tmp:
        staged = Path(tmp) / "encrypted.mtenc"
        _encrypt(source, staged, password)
        _decrypt(staged, password)
        _publish(staged, output)

def verify_encrypted(source, password):
    """Authenticate ciphertext and header; does not validate inner ZIP semantics."""
    source = Path(source)
    if not source.is_file() or source.is_symlink():
        raise ValueError("Choisir un fichier chiffré ordinaire.")
    return _decrypt(source, password)

def decrypt_file(source, output, password):
    source, output = _paths(source, output)
    # Authenticate before creating any plaintext file. Reauthenticate on the
    # second pass in case the input changes; never publish partial plaintext.
    _decrypt(source, password)
    with tempfile.TemporaryDirectory(prefix="migrationtool-decrypt-", dir=output.parent) as tmp:
        staged = Path(tmp) / "plain"
        _decrypt(source, password, staged)
        _publish(staged, output)
