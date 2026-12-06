import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from migrationtool.encryption import encrypt_file, decrypt_file, verify_encrypted, HEADER
from migrationtool.core import create_backup, verify_backup

PASSWORD = "phrase fictive de test uniquement"

class EncryptionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.zip"
        create_backup(self.source, [])
        self.encrypted = self.root / "backup.mtenc"

    def test_roundtrip(self):
        encrypt_file(self.source, self.encrypted, PASSWORD)
        self.assertEqual(verify_encrypted(self.encrypted, PASSWORD), self.source.stat().st_size)
        output = self.root / "recovered.zip"
        decrypt_file(self.encrypted, output, PASSWORD)
        self.assertEqual(output.read_bytes(), self.source.read_bytes())
        self.assertEqual(verify_backup(output), verify_backup(self.source))

    def test_wrong_password_no_output(self):
        encrypt_file(self.source, self.encrypted, PASSWORD)
        output = self.root / "wrong.zip"
        with self.assertRaises(ValueError):
            decrypt_file(self.encrypted, output, "incorrect password")
        self.assertFalse(output.exists())

    def test_tampering(self):
        encrypt_file(self.source, self.encrypted, PASSWORD)
        original = self.encrypted.read_bytes()
        for offset in (8, HEADER.size, len(original) - 1):
            altered = bytearray(original)
            altered[offset] ^= 1
            self.encrypted.write_bytes(altered)
            with self.assertRaises(ValueError):
                verify_encrypted(self.encrypted, PASSWORD)

    def test_truncation_and_append(self):
        encrypt_file(self.source, self.encrypted, PASSWORD)
        original = self.encrypted.read_bytes()
        for altered in (original[:-1], original + b"x"):
            self.encrypted.write_bytes(altered)
            with self.assertRaises(ValueError):
                verify_encrypted(self.encrypted, PASSWORD)

    def test_non_overwrite(self):
        self.encrypted.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            encrypt_file(self.source, self.encrypted, PASSWORD)
        self.assertEqual(self.encrypted.read_bytes(), b"keep")

    def test_randomized_and_empty(self):
        source = self.root / "empty"
        source.touch()
        other = self.root / "other.mtenc"
        encrypt_file(source, self.encrypted, PASSWORD)
        encrypt_file(source, other, PASSWORD)
        self.assertNotEqual(self.encrypted.read_bytes(), other.read_bytes())
        self.assertEqual(verify_encrypted(other, PASSWORD), 0)

    def test_short_password(self):
        with self.assertRaises(ValueError):
            encrypt_file(self.source, self.encrypted, "short")
        self.assertFalse(self.encrypted.exists())

    def test_multi_chunk(self):
        source = self.root / "large"
        source.write_bytes(b"abc" * 100)
        with patch("migrationtool.encryption.CHUNK", 31):
            encrypt_file(source, self.encrypted, PASSWORD)
            output = self.root / "restored"
            decrypt_file(self.encrypted, output, PASSWORD)
        self.assertEqual(source.read_bytes(), output.read_bytes())

if __name__ == "__main__":
    unittest.main()
