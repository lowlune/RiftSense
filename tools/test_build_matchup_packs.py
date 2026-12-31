"""Regression tests for the manually curated champion-role exploit packs."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_matchup_packs


class CuratedRoleExploitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(build_matchup_packs.SOURCE_FILE, "r", encoding="utf-8") as handle:
            cls.source = json.load(handle)

    def test_all_bullets_follow_exact_format_and_word_budget(self):
        self.assertEqual(len(self.source["packs"]), 15)
        self.assertEqual(build_matchup_packs.validate_source(self.source), [])
        for pack_id, record in self.source["packs"].items():
            self.assertEqual(len(record["entries"]), 3, pack_id)
            for _, bullet in record["entries"]:
                self.assertLessEqual(len(build_matchup_packs.words(bullet)), 12, pack_id)

    def test_compiled_packs_match_curated_source(self):
        for pack_id, record in self.source["packs"].items():
            path = os.path.join(build_matchup_packs.PACK_DIR, pack_id + ".json")
            self.assertTrue(os.path.isfile(path), pack_id)
            with open(path, "r", encoding="utf-8") as handle:
                pack = json.load(handle)
            self.assertEqual(pack["roles"], [record["role"]], pack_id)
            self.assertEqual(len(pack["counters"]), 3, pack_id)
            self.assertEqual(
                [(entry["name"], entry["note"]) for entry in pack["counters"]],
                [(name, bullet) for name, bullet in record["entries"]],
                pack_id,
            )
            self.assertTrue(all(entry.get("verified") is False for entry in pack["counters"]))


if __name__ == "__main__":
    unittest.main()
