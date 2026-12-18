import unittest
from tools.publication_claim_scope import check

class ClaimScopeTests(unittest.TestCase):
    def test_scope_and_revision(self):
        a = ("snapshot", "vk", "wall", "public")
        b = ("snapshot", "telegram", "channel", "private")
        rows = [{"scope": b, "claim": "amount", "allow": True}]
        self.assertEqual(check(a, ["amount"], rows)["denied_ordinals"], [0])
        self.assertEqual(check(b, ["amount"], rows)["denied_ordinals"], [])
        rows.append({"scope": b, "claim": "amount", "allow": False})
        self.assertEqual(check(b, ["amount"], rows)["denied_ordinals"], [0])
        rows.append({"scope": a, "claim": "amount", "allow": True})
        self.assertEqual(check(a, ["amount", "other"], rows)["denied_ordinals"], [1])
    def test_invalid(self):
        a = ("snapshot", "vk", "wall", "public")
        with self.assertRaises(ValueError):
            check(a, ["x", "x"], [])
        with self.assertRaises(ValueError):
            check(a, ["x"], [{"scope": a, "claim": "x", "allow": 1}])
    def test_no_semantic_claim(self):
        r = check(("snapshot", "vk", "wall", "public"), [], [])
        self.assertEqual(r["semantic_review"], "NOT_VERIFIED")
        self.assertEqual(r["publication"], "NOT_RUN")
