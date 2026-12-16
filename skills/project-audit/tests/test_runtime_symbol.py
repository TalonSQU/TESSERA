"""Actual Python class identity controls; synthetic descriptors, not live SDK."""
import copy
from dataclasses import dataclass, make_dataclass
import json
from pathlib import Path
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from runtime_symbol import FixtureError, verify


@dataclass
class Generated:
    balance: int
    class_code: str


@dataclass
class Legacy:
    balance: int


@dataclass
class UnresolvedAnnotation:
    value: "this_expression_must_not_execute()"


def expected(cls, fields):
    return {"class_ref": cls, "module": cls.__module__,
            "qualname": cls.__qualname__, "fields": fields}


def wire():
    return [
        {"name": "balance", "number": 3, "kind": "int64", "cardinality": "SINGULAR", "presence": "IMPLICIT"},
        {"name": "class_code", "number": 7, "kind": "string", "cardinality": "SINGULAR", "presence": "IMPLICIT"},
    ]


def primary():
    return expected(Generated, ["balance", "class_code"])


def old():
    return expected(Legacy, ["balance"])


def actual():
    # A real synthetic JSON encode/decode, not protobuf or the product SDK.
    decoded = Generated(**json.loads(json.dumps({"balance": 5, "class_code": "TEST"})))
    alias = Generated
    return {"adapter": Generated(5, "TEST"), "fixture": alias(5, "TEST"),
            "wire_decoded": decoded, "legacy": Legacy(5)}


def run(observations=None, **kw):
    return verify(kw.pop("primary", primary()), actual() if observations is None else observations,
                  wire_expected=kw.pop("wire_expected", wire()),
                  wire_observed=kw.pop("wire_observed", wire()), legacy=kw.pop("legacy", old()), **kw)


class RuntimeSymbolTests(unittest.TestCase):
    def test_exact_identity_and_legacy_separate(self):
        result = run()
        self.assertEqual(result["status"], "RUNTIME_RECORDS_MATCH")
        self.assertEqual(len(result["checks"]), 4)
        self.assertEqual(result["wire_conversion_execution"], "NOT_VERIFIED")
        self.assertEqual(result["module_file_provenance"], "NOT_VERIFIED")
        self.assertFalse(result["write_authorized"])

    def test_reused_observation_instance_refused(self):
        for left, right in (("adapter", "fixture"), ("adapter", "wire_decoded"),
                            ("fixture", "wire_decoded")):
            with self.subTest(left=left, right=right):
                obs = actual()
                obs[right] = obs[left]
                with self.assertRaisesRegex(FixtureError, "SYMBOL_OBSERVATION_ALIAS"):
                    run(obs)
        # Equal values from distinct instances are valid; allocation is not provenance.
        self.assertEqual(run(actual())["status"], "RUNTIME_RECORDS_MATCH")

    def test_wire_alias_refused_even_for_shallow_copy(self):
        rows = wire()
        for label, observed in (("same-list", rows), ("shallow-copy", list(rows)),
                                ("shared-row", [copy.deepcopy(rows[0]), rows[1]])):
            with self.subTest(alias=label):
                with self.assertRaisesRegex(FixtureError, "WIRE_RECORD_ALIAS"):
                    run(wire_expected=rows, wire_observed=observed)
        self.assertEqual(run(wire_expected=rows, wire_observed=copy.deepcopy(rows))["status"],
                         "RUNTIME_RECORDS_MATCH")

    def test_same_textual_name_and_shape_not_same_class(self):
        clone = make_dataclass("Generated", [("balance", int), ("class_code", str)])
        clone.__module__ = Generated.__module__
        clone.__qualname__ = Generated.__qualname__
        self.assertEqual((clone.__module__, clone.__qualname__),
                         (Generated.__module__, Generated.__qualname__))
        obs = actual()
        obs["fixture"] = clone(5, "TEST")
        self.assertEqual(run(obs)["status"], "BLOCKED")
        self.assertEqual(run(obs)["checks"][1]["reason"], "SYMBOL_CLASS_IDENTITY")

    def test_legacy_not_generated_even_when_same_short_name(self):
        clone = make_dataclass("Generated", [("balance", int)])
        obs = actual()
        obs["adapter"] = clone(5)
        self.assertEqual(run(obs)["status"], "BLOCKED")
        obs = actual()
        obs["fixture"] = Legacy(5)
        self.assertEqual(run(obs)["status"], "BLOCKED")
        obs = actual()
        obs["legacy"] = Generated(5, "TEST")
        self.assertEqual(run(obs)["status"], "BLOCKED")

    def test_missing_role_does_not_pass(self):
        for role in actual():
            obs = actual()
            del obs[role]
            result = run(obs)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertIn("NOT_RUN", [x["status"] for x in result["checks"]])

    def test_independent_roster_rejects_missing_field(self):
        p = primary()
        p["fields"] = ["balance"]
        with self.assertRaisesRegex(FixtureError, "EXPECTED_FIELDS_MISMATCH"):
            run(primary=p)

    def test_expected_module_and_qualified_name(self):
        for k, v in (("module", "other.module"), ("qualname", "Other")):
            p = primary()
            p[k] = v
            with self.assertRaisesRegex(FixtureError, "REFERENCE_MISMATCH"):
                run(primary=p)

    def test_descriptor_changes_including_same_field_count(self):
        for k, v in (("number", 8), ("kind", "int32"), ("presence", "EXPLICIT")):
            rows = wire()
            rows[1][k] = v
            result = run(wire_observed=rows)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertEqual(result["wire_changed"], 1)
        rows = wire()
        rows[1]["name"] = "other"
        result = run(wire_observed=rows)
        self.assertEqual((result["wire_missing"], result["wire_extra"]), (1, 1))
        rows = wire()
        rows[1].update(cardinality="REPEATED", presence="NONE")
        self.assertEqual(run(wire_observed=rows)["status"], "BLOCKED")

    def test_descriptor_invalid_duplicate_tags_and_shape(self):
        rows = wire()
        rows[1]["number"] = 3
        with self.assertRaisesRegex(FixtureError, "WIRE_FIELD_DUPLICATE"):
            run(wire_observed=rows)
        rows = wire()
        rows[1]["cardinality"] = "MAP"
        with self.assertRaisesRegex(FixtureError, "WIRE_FIELD_PRESENCE"):
            run(wire_observed=rows)

    def test_no_eval_annotations(self):
        p = expected(UnresolvedAnnotation, ["value"])
        row = [{"name": "value", "number": 1, "kind": "string",
                "cardinality": "SINGULAR", "presence": "IMPLICIT"}]
        obs = {k: UnresolvedAnnotation("synthetic") for k in ("adapter", "fixture", "wire_decoded")}
        self.assertEqual(verify(p, obs, wire_expected=row, wire_observed=copy.deepcopy(row))["status"],
                         "RUNTIME_RECORDS_MATCH")

    def test_stale_reference_after_module_rebind(self):
        p = primary()
        obs = actual()
        clone = make_dataclass("Generated", [("balance", int), ("class_code", str)])
        clone.__module__ = Generated.__module__
        clone.__qualname__ = Generated.__qualname__
        with patch.dict(vars(sys.modules[Generated.__module__]), {"Generated": clone}):
            with self.assertRaisesRegex(FixtureError, "SYMBOL_BINDING_MISMATCH"):
                run(obs, primary=p)
        self.assertEqual(run(obs, primary=p)["status"], "RUNTIME_RECORDS_MATCH")

    def test_claimed_module_must_be_loaded(self):
        clone = make_dataclass("Generated", [("balance", int), ("class_code", str)])
        clone.__module__ = "tessera_unloaded_synthetic_module"
        p = expected(clone, ["balance", "class_code"])
        with self.assertRaisesRegex(FixtureError, "SYMBOL_MODULE_NOT_LOADED"):
            run(primary=p)

    def test_legacy_must_be_explicit_and_distinct(self):
        with self.assertRaisesRegex(FixtureError, "SYMBOL_LEGACY_CONTRACT"):
            run(legacy=primary())
        obs = actual()
        del obs["legacy"]
        self.assertEqual(run(obs, legacy=None)["status"], "RUNTIME_RECORDS_MATCH")
        with self.assertRaisesRegex(FixtureError, "SYMBOL_OBSERVATION_ROLES"):
            run(legacy=None)

    def test_fingerprint_order_independent_for_roster_and_wire(self):
        p = primary()
        p["fields"].reverse()
        rows = wire()
        rows.reverse()
        self.assertEqual(run(primary=p, wire_expected=rows)["contract_sha256"], run()["contract_sha256"])

    def test_direct_mapping_only(self):
        with self.assertRaisesRegex(FixtureError, "SYMBOL_DIRECT_MAPPING_REQUIRED"):
            run(wire_expected=wire()[:1])


if __name__ == "__main__":
    unittest.main()
