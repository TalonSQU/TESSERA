"""Narrow trusted in-process runtime dataclass identity and wire-record checks.

Call with independently selected, already imported class objects and synthetic
or authorized observations. Never import names or execute annotations from input.
Not an importer, protocol parser, provenance verifier or test executor.
"""
from __future__ import annotations

from dataclasses import fields, is_dataclass
import re
import sys
from types import ModuleType

from fixture_integrity import FixtureError, require, fingerprint

SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\Z")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
ROLES = ("adapter", "fixture", "wire_decoded")
MAX_FIELDS = 128
MAX_NAME = 256


def names(value):
    require(type(value) is list and 0 < len(value) <= MAX_FIELDS, "SYMBOL_FIELDS")
    require(all(type(v) is str and len(v) <= MAX_NAME and NAME.fullmatch(v)
                for v in value), "SYMBOL_FIELD_NAME")
    require(len(set(value)) == len(value), "SYMBOL_DUPLICATE_FIELD")
    return set(value)


def symbol(value):
    require(type(value) is str and len(value) <= MAX_NAME and SYMBOL.fullmatch(value),
            "SYMBOL_NAME")
    return value


def descriptor(rows):
    """Validate a declared, normalized, direct-field descriptor projection."""
    require(type(rows) is list and 0 < len(rows) <= MAX_FIELDS, "WIRE_FIELDS")
    result, numbers = {}, set()
    for row in rows:
        require(type(row) is dict and set(row) == {"name", "number", "kind", "cardinality", "presence"},
                "WIRE_FIELD_SCHEMA")
        name, number = row["name"], row["number"]
        names([name])
        require(type(number) is int and 1 <= number <= 536870911
                and not 19000 <= number <= 19999, "WIRE_FIELD_NUMBER")
        require(name not in result and number not in numbers, "WIRE_FIELD_DUPLICATE")
        kind = symbol(row["kind"])
        cardinality, presence = row["cardinality"], row["presence"]
        require(type(cardinality) is str and cardinality in ("SINGULAR", "REPEATED", "MAP")
                and type(presence) is str and presence in ("EXPLICIT", "IMPLICIT", "NONE"),
                "WIRE_FIELD_SHAPE")
        require((cardinality == "SINGULAR" and presence != "NONE") or
                (cardinality != "SINGULAR" and presence == "NONE"), "WIRE_FIELD_PRESENCE")
        numbers.add(number)
        result[name] = (number, kind, cardinality, presence)
    return result


def current_binding(module, qualname, cls):
    """Check current already-loaded definition binding without import or getattr."""
    owner = sys.modules.get(module)
    require(type(owner) is ModuleType, "SYMBOL_MODULE_NOT_LOADED")
    for part in qualname.split("."):
        require(type(owner) is ModuleType or isinstance(owner, type), "SYMBOL_BINDING_INVALID")
        owner = vars(owner).get(part)
    require(owner is cls, "SYMBOL_BINDING_MISMATCH")


def definition(row):
    require(type(row) is dict and set(row) == {"class_ref", "module", "qualname", "fields"},
            "SYMBOL_CONTRACT")
    cls = row["class_ref"]
    require(isinstance(cls, type) and is_dataclass(cls), "SYMBOL_EXPECTED_DATACLASS")
    module, qualname = symbol(row["module"]), symbol(row["qualname"])
    roster = names(row["fields"])
    require(cls.__module__ == module and cls.__qualname__ == qualname,
            "SYMBOL_EXPECTED_REFERENCE_MISMATCH")
    current_binding(module, qualname, cls)
    require({f.name for f in fields(cls)} == roster, "SYMBOL_EXPECTED_FIELDS_MISMATCH")
    return cls, roster, {"module": module, "qualname": qualname, "fields": sorted(roster)}


def verify(primary, observations, *, wire_expected, wire_observed, legacy=None):
    """Check actual Python type identity and supplied wire records separately.

    A caller must acquire the adapter, fixture and decoded objects independently.
    Each call covers one directly mapped symbol; nested objects need own calls.
    Legacy compatibility has an explicit independent class/roster, never substitutes
    for the generated contract. Only trusted, already loaded dataclasses accepted.
    """
    cls, roster, public = definition(primary)
    wire = descriptor(wire_expected)
    observed_wire = descriptor(wire_observed)
    # Direct alias refusal catches accidental reuse, not copied or forged evidence.
    require(wire_expected is not wire_observed and not
            ({id(row) for row in wire_expected} & {id(row) for row in wire_observed}),
            "WIRE_RECORD_ALIAS")
    require(set(wire) == roster, "SYMBOL_DIRECT_MAPPING_REQUIRED")
    contracts = {role: (cls, roster) for role in ROLES}
    if legacy is not None:
        old, old_roster, old_public = definition(legacy)
        require(old is not cls and old_roster <= roster, "SYMBOL_LEGACY_CONTRACT")
        contracts["legacy"] = (old, old_roster)
        public["legacy"] = old_public
    require(type(observations) is dict and set(observations) <= set(contracts),
            "SYMBOL_OBSERVATION_ROLES")
    require(len({id(obj) for obj in observations.values()}) == len(observations),
            "SYMBOL_OBSERVATION_ALIAS")
    checks = []
    for role, (expected_class, expected_roster) in contracts.items():
        if role not in observations:
            checks.append({"role": role, "status": "NOT_RUN", "reason": "SYMBOL_OBSERVATION_MISSING"})
            continue
        obj = observations[role]
        actual_class = type(obj)
        if actual_class is not expected_class:
            checks.append({"role": role, "status": "BLOCKED", "reason": "SYMBOL_CLASS_IDENTITY"})
            continue
        actual = {f.name for f in fields(actual_class)}
        checks.append({"role": role, "status": "MATCH" if actual == expected_roster else "BLOCKED",
                       "reason": "SYMBOL_FIELDS_MATCH" if actual == expected_roster else "SYMBOL_FIELDS_CHANGED",
                       "field_count": len(actual)})
    missing = set(wire) - set(observed_wire)
    extra = set(observed_wire) - set(wire)
    changed = {n for n in set(wire) & set(observed_wire) if wire[n] != observed_wire[n]}
    wire_match = not (missing or extra or changed)
    matched = wire_match and all(r["status"] == "MATCH" for r in checks)
    public["wire"] = [{"name": n, "number": w[0], "kind": w[1], "cardinality": w[2],
                       "presence": w[3]} for n, w in sorted(wire.items())]
    return {"status": "RUNTIME_RECORDS_MATCH" if matched else "BLOCKED",
            "checks": checks, "wire_status": "RECORDS_MATCH" if wire_match else "BLOCKED",
            "wire_missing": len(missing), "wire_extra": len(extra), "wire_changed": len(changed),
            "contract_sha256": fingerprint(public),
            "scope": "ONE_DIRECT_DATACLASS_SYMBOL",
            "loaded_definition_binding": "MATCH",
            "module_file_provenance": "NOT_VERIFIED",
            "descriptor_authority": "NOT_VERIFIED",
            "annotation_and_metadata_semantics": "NOT_VERIFIED",
            "wire_conversion_execution": "NOT_VERIFIED",
            "adapter_execution": "NOT_VERIFIED", "production_readiness": "NOT_VERIFIED",
            "write_authorized": False}
