"""Check supplied naming handoffs without granting permissions."""
from copy import deepcopy
import json
import re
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

    def test_handoff_against_repository_catalog(self):
        root = Path(__file__).resolve().parents[3]
        if not (root / "CATALOG.json").is_file():
            self.skipTest("repository catalog is not present in a standalone skill")
        catalog = json.loads((root / "CATALOG.json").read_text(encoding="utf-8"))
        row = next(item for item in catalog["skills"] if item["id"] == "naming-studio")
        readme = (root / "README.md").read_text(encoding="utf-8")
        label = re.search(r"\[([^\]]+)\]\(skills/naming-studio/README\.md\)", readme)
        self.assertIsNotNone(label)
        self.assertEqual(row["path"], "skills/naming-studio")
        version = (root / row["path"] / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(row["version"], version)
        data = {"schema_version": 1, "target_ref": row["path"],
                "identity": {"display_name": label.group(1),
                             "identifiers": {"agent-skill": row["id"]},
                             "language_forms": {"en": label.group(1)},
                             "parent_ref": catalog["repository"],
                             "evidence_refs": ["CATALOG.json", "README.md"]},
                "decision": {"status": "WORKING_NAME", "identity_sha256": None, "approval_ref": None}}
        result = handoff(data)
        self.assertEqual(result["platform_count"], 1)
        self.assertEqual(result["decision"], "WORKING_NAME")
        self.assertFalse(result["authorization_granted"])


if __name__ == "__main__":
    unittest.main()
