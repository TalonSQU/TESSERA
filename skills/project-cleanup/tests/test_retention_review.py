import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from storage_budget import review_retention


def record(name, **changes):
    row = dict(object_id=name, producer="build", completed_at=100, active=False,
               protected=False, ownership_verified=True, recovery_verified=True)
    row.update(changes)
    return row


class RetentionReviewTests(unittest.TestCase):
    def test_expiry_is_review_only(self):
        result = review_retention([record("a"), record("b", completed_at=195),
                                   record("c", protected=True), record("d", active=True),
                                   record("e", recovery_verified=None)], {"build": 50}, 200)
        self.assertEqual([r["decision"] for r in result["objects"]],
                         ["REVIEW_EXPIRED", "KEEP", "KEEP", "KEEP", "REVIEW"])
        self.assertFalse(result["mutation_authorized"])

    def test_unknown_and_future(self):
        result = review_retention([record("a", producer="other"), record("b", completed_at=201),
                                   record("c", completed_at=None)], {"build": 50}, 200)
        self.assertEqual([r["decision"] for r in result["objects"]], ["REVIEW"] * 3)

    def test_invalid_inputs(self):
        for rows, policy, now in [([record("a"), record("A")], {"build": 50}, 200),
                                  ([record("a")], {"build": 0}, 200),
                                  ([record("a", active=1)], {"build": 50}, 200),
                                  ([record("a")], {"build": 50}, True)]:
            with self.assertRaises(ValueError):
                review_retention(rows, policy, now)
