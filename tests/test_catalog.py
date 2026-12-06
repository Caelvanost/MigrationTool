import json
import tempfile
import unittest
from pathlib import Path
from migrationtool.catalog import apply_profile, save_profile, matches, searchable_content
from migrationtool.core import parse_conversations, create_backup, compare_backups, safe_name

class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = [{"id": "a", "title": "Café", "messages": [{"content": "développement"}]},
                    {"id": "b", "title": "Autre", "mapping": {
                        "x": {"message": {"content": {"parts": ["Réponse principale"]}}},
                        "y": {"message": {"content": {"parts": ["Branche alternative"]}}}
                    }}]

    def test_profile_survives_reordering(self):
        chats = parse_conversations(self.raw, "conversations.json")
        chats[0].project = "Projet A"
        profile = self.root / "classification.json"
        self.assertEqual(save_profile(profile, chats)["saved"], 2)
        fresh = parse_conversations(list(reversed(self.raw)), "conversations-000.json")
        self.assertEqual(apply_profile(profile, fresh)["matched"], 2)
        self.assertEqual(fresh[1].project, "Projet A")
        with self.assertRaises(FileExistsError):
            save_profile(profile, chats)

    def test_duplicate_identity_is_not_applied(self):
        original = parse_conversations(self.raw, "original")
        profile = self.root / "classification.json"
        save_profile(profile, original)
        duplicate = parse_conversations([self.raw[0], self.raw[0]], "duplicate")
        self.assertEqual(apply_profile(profile, duplicate)["ambiguous"], 2)
        self.assertEqual(save_profile(self.root / "other.json", duplicate)["saved"], 0)

    def test_invalid_profile_has_no_side_effect(self):
        chats = parse_conversations(self.raw, "a")
        profile = self.root / "invalid.json"
        profile.write_text(json.dumps({"schema": 1, "assignments": {"invalid": []}}))
        with self.assertRaises(ValueError):
            apply_profile(profile, chats)
        self.assertEqual(chats[0].project, "Non classé")

    def test_search_accents_and_alternative_branch(self):
        a, b = parse_conversations(self.raw, "a")
        self.assertTrue(matches(a, "CAFE developpement", searchable_content(a)))
        self.assertFalse(matches(a, "developpement"))
        self.assertTrue(matches(b, "branche alternative", searchable_content(b)))

    def test_compare_verified_snapshots(self):
        a = self.root / "a.zip"
        b = self.root / "b.zip"
        create_backup(a, parse_conversations(self.raw[:1], "a"))
        create_backup(b, parse_conversations(self.raw, "a"))
        result = compare_backups(a, b)
        self.assertTrue(result["added"])
        self.assertTrue(result["changed"])
        self.assertGreater(result["unchanged"], 0)
        self.assertEqual(compare_backups(a, a)["changed"], [])

    def test_safe_name_truncation(self):
        self.assertFalse(safe_name("a" * 69 + ".extra").endswith("."))

if __name__ == "__main__":
    unittest.main()
