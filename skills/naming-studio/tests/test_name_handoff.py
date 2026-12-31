"""Check supplied naming handoffs without granting permissions."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from name_handoff import InputError, fingerprint, handoff


def fixture():
    return {"schema_version": 1, "target_ref": "fixture:tool",
            "identity": {"display_name": "Example", "identifiers": {"agent-skill": "example"},
                         "language_forms": {"en": "Example", "ru": "Пример"},
                         "parent_ref": None, "evidence_refs": ["fixture:screen"]},
            "decision": {"status": "WORKING_NAME", "identity_sha256": None, "approval_ref": None}}


class HandoffTests(unittest.TestCase):
    def test_working_and_reported_approval_are_advisory(self):
        data = fixture()
        result = handoff(data)
        self.assertEqual(result["decision"], "WORKING_NAME")
        data["decision"] = {"status": "APPROVAL_REPORTED", "identity_sha256": result["identity_sha256"],
                            "approval_ref": "fixture:decision"}
        approved = handoff(data)
        self.assertFalse(approved["authorization_granted"])
        self.assertEqual(approved["approval_authenticity"], "NOT_VERIFIED")

    def test_changed_identity_or_target_invalidates_reported_approval(self):
        data = fixture()
        data["decision"] = {"status": "APPROVAL_REPORTED",
                            "identity_sha256": fingerprint(data["target_ref"], data["identity"]),
                            "approval_ref": "fixture:decision"}
        for change in (lambda d: d.update(target_ref="fixture:other"),
                       lambda d: d["identity"].update(display_name="Other"),
                       lambda d: d["identity"]["identifiers"].update({"agent-skill": "other"})):
            changed = deepcopy(data)
            change(changed)
            with self.assertRaisesRegex(InputError, "HANDOFF_APPROVAL_MISMATCH"):
                handoff(changed)

    def test_invalid_and_missing_evidence(self):
        for change in (lambda d: d["identity"]["identifiers"].update({"agent-skill": "CON"}),
                       lambda d: d["identity"].update(language_forms={}),
                       lambda d: d["decision"].update(approval_ref="unbound"),
                       lambda d: d["identity"].update(evidence_refs=["same", "same"]),
                       lambda d: d["identity"].update(extra=True)):
            data = fixture()
            change(data)
            with self.assertRaises(InputError):
                handoff(data)
        data = fixture()
        data["identity"]["evidence_refs"] = []
        data["decision"] = {"status": "APPROVAL_REPORTED",
                            "identity_sha256": fingerprint(data["target_ref"], data["identity"]),
                            "approval_ref": "fixture:decision"}
        with self.assertRaisesRegex(InputError, "HANDOFF_EVIDENCE"):
            handoff(data)


if __name__ == "__main__":
    unittest.main()
