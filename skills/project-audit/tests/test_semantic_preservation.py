"""Independent synthetic semantic controls; not a claim about a real adapter."""
from contextlib import closing
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import semantic_preservation as s
import fixture_integrity as fi


def packet():
    values = {
        "absent": {"presence": "ABSENT", "value": None},
        "zero": {"presence": "PRESENT", "value": "0"},
        "timestamp-absent": {"presence": "ABSENT", "seconds": None, "nanos": None},
        "epoch": {"presence": "PRESENT", "seconds": 0, "nanos": 0},
        "nanos": {"presence": "PRESENT", "seconds": 1700000000, "nanos": 123456789},
        "money": {"amount": "100.25", "unit": "MONEY", "currency": "RUB"},
        "points": {"amount": "100.25", "unit": "POINTS", "currency": None},
        "percent": {"amount": "100.25", "unit": "PERCENT", "currency": None},
        "context": {"scope": "account", "identifier_kind": "REQUEST",
                    "price_kind": "POINTS", "request": "fixture-request"},
        "multiplicity": ["same-event", "same-event", "other-event"],
    }
    identity = {"snapshot_sha256": "a" * 64, "contract_sha256": "b" * 64}
    return {"schema_version": 1,
            "expect": dict(identity, cases=[{"id": k, "kind": k, "value": v, "declared": []}
                                             for k, v in values.items()]),
            "observed": dict(identity, cases=[{"id": k, "stages": {
                stage: {"status": "OBSERVED", "value": copy.deepcopy(v)} for stage in s.STAGES}}
                for k, v in values.items()])}


def item(data, kind, stage):
    return next(x for x in data["observed"]["cases"] if x["id"] == kind)["stages"][stage]


class PreservationTests(unittest.TestCase):
    def assert_loss(self, kind, value, stage="sdk"):
        data = packet()
        item(data, kind, stage)["value"] = value
        result = s.evaluate(data)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("SEMANTIC_VALUE_CHANGED", result["problems"])

    def test_positive_all_controls(self):
        result = s.evaluate(packet())
        self.assertEqual(result["status"], "OBSERVATIONS_MATCH")
        self.assertEqual(result["controls"], 10)
        self.assertFalse(result["criterion_ready"])
        self.assertEqual(result["actual_execution"], "NOT_VERIFIED")

    def test_absence_zero_both_directions(self):
        self.assert_loss("absent", {"presence": "PRESENT", "value": "0"})
        self.assert_loss("zero", {"presence": "ABSENT", "value": None})

    def test_missing_timestamp_collapses_to_epoch(self):
        self.assert_loss("timestamp-absent", {"presence": "PRESENT", "seconds": 0, "nanos": 0})

    def test_epoch_distinct_from_unknown(self):
        self.assert_loss("epoch", {"presence": "UNKNOWN", "seconds": None, "nanos": None})

    def test_nanos_loss_even_when_later_restored(self):
        self.assert_loss("nanos", {"presence": "PRESENT", "seconds": 1700000000, "nanos": 123457000})
        self.assert_loss("nanos", {"presence": "PRESENT", "seconds": 1700000000, "nanos": 123456000}, "storage")

    def test_units_and_currency(self):
        self.assert_loss("money", {"amount": "100.25", "unit": "POINTS", "currency": None})
        self.assert_loss("money", {"amount": "100.25", "unit": "MONEY", "currency": "USD"})
        self.assert_loss("points", {"amount": "100.25", "unit": "PERCENT", "currency": None})

    def test_decimal_exact_not_float(self):
        data = packet()
        item(data, "money", "application")["value"]["amount"] = "100.250"
        self.assertEqual(s.evaluate(data)["status"], "OBSERVATIONS_MATCH")
        item(data, "money", "application")["value"]["amount"] = "100.250000000000001"
        self.assertEqual(s.evaluate(data)["status"], "BLOCKED")

    def test_context_loss(self):
        data = packet()
        item(data, "context", "application")["value"]["identifier_kind"] = "EXCHANGE"
        self.assertEqual(s.evaluate(data)["status"], "BLOCKED")
        data = packet()
        item(data, "context", "storage")["value"]["request"] = "another-request"
        self.assertEqual(s.evaluate(data)["status"], "BLOCKED")

    def test_multiplicity_not_set_or_count(self):
        self.assert_loss("multiplicity", ["same-event", "other-event"])
        self.assert_loss("multiplicity", ["same-event", "other-event", "other-event"])
        data = packet()
        item(data, "multiplicity", "storage")["value"].reverse()
        self.assertEqual(s.evaluate(data)["status"], "OBSERVATIONS_MATCH")

    def test_declared_loss_not_pass_and_wrong_stage_refused(self):
        data = packet()
        value = {"presence": "UNKNOWN", "seconds": None, "nanos": None}
        case = next(x for x in data["expect"]["cases"] if x["kind"] == "epoch")
        case["declared"] = [{"stage": "sdk", "value": value, "reason_id": "reviewed-limit"}]
        item(data, "epoch", "sdk")["value"] = value
        result = s.evaluate(data)
        self.assertEqual(result["status"], "DECLARED_LOSS_REVIEW")
        self.assertEqual(result["declared_losses"], 1)
        self.assertEqual(result["contract_approval"], "NOT_VERIFIED")
        item(data, "epoch", "storage")["value"] = value
        self.assertEqual(s.evaluate(data)["status"], "BLOCKED")

    def test_unknown_not_observed_and_missing_case(self):
        data = packet()
        item(data, "context", "storage").update(status="UNKNOWN", value=None)
        self.assertEqual(s.evaluate(data)["status"], "BLOCKED")
        data = packet()
        data["observed"]["cases"].pop()
        self.assertEqual(s.evaluate(data)["status"], "BLOCKED")

    def test_control_coverage_and_weak_controls(self):
        data = packet()
        data["expect"]["cases"].pop()
        with self.assertRaisesRegex(s.Refusal, "REQUIRED_CONTROLS"):
            s.evaluate(data)
        data = packet()
        next(x for x in data["expect"]["cases"] if x["kind"] == "nanos")["value"]["nanos"] = 1000
        with self.assertRaisesRegex(s.Refusal, "CONTROL_WEAK"):
            s.evaluate(data)

    def test_identity_and_duplicate(self):
        data = packet()
        data["observed"]["snapshot_sha256"] = "c" * 64
        with self.assertRaisesRegex(s.Refusal, "IDENTITY"):
            s.evaluate(data)
        data = packet()
        data["observed"]["cases"] *= 2
        with self.assertRaisesRegex(s.Refusal, "CASE"):
            s.evaluate(data)

    def test_fixture_integrity_rejects_mutations_without_altering_oracle(self):
        data = packet()
        def observe(value):
            result = s.evaluate(value)
            if result["status"] == "OBSERVATIONS_MATCH":
                return "ACCEPTED", "OBSERVATIONS_MATCH"
            return "REFUSED", result["problems"][0]
        mutations = [
            {"id": "absent-zero", "path": ["observed", "cases", 0, "stages", "sdk", "value"],
             "replacement": {"presence": "PRESENT", "value": "0"},
             "reason": "SEMANTIC_VALUE_CHANGED"},
            {"id": "dedup", "path": ["observed", "cases", 9, "stages", "storage", "value"],
             "replacement": ["same-event", "other-event"], "reason": "SEMANTIC_VALUE_CHANGED"},
        ]
        result = fi.verify_cases(data, mutations, observe,
                                 expected_baseline=("ACCEPTED", "OBSERVATIONS_MATCH"),
                                 expected_sha256=fi.fingerprint(packet()))
        self.assertEqual(result["status"], "CONTROLS_MATCH")
        self.assertEqual(result["negative_cases"], 2)
        self.assertEqual(result["positive_controls"], 3)
        self.assertEqual(result["oracle_calls"], 5)

    def test_sqlite_readback_and_loss_controls(self):
        # Synthetic persistent SQLite fixture; never a production database.
        data = packet()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "fixture.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE scalar_values (kind TEXT PRIMARY KEY, presence TEXT, value TEXT)")
            db.execute("CREATE TABLE time_values (kind TEXT PRIMARY KEY, presence TEXT, seconds INTEGER, nanos INTEGER)")
            db.execute("CREATE TABLE amounts (kind TEXT PRIMARY KEY, amount TEXT, unit TEXT, currency TEXT)")
            db.execute("CREATE TABLE contexts (kind TEXT PRIMARY KEY, scope TEXT, identifier_kind TEXT, price_kind TEXT, request TEXT)")
            db.execute("CREATE TABLE events (ordinal INTEGER PRIMARY KEY, event TEXT NOT NULL)")
            for kind in ("absent", "zero"):
                row = item(data, kind, "application")["value"]
                db.execute("INSERT INTO scalar_values VALUES (?,?,?)", (kind, row["presence"], row["value"]))
            for kind in ("timestamp-absent", "epoch", "nanos"):
                row = item(data, kind, "application")["value"]
                db.execute("INSERT INTO time_values VALUES (?,?,?,?)",
                           (kind, row["presence"], row["seconds"], row["nanos"]))
            for kind in ("money", "points", "percent"):
                row = item(data, kind, "application")["value"]
                db.execute("INSERT INTO amounts VALUES (?,?,?,?)",
                           (kind, row["amount"], row["unit"], row["currency"]))
            row = item(data, "context", "application")["value"]
            db.execute("INSERT INTO contexts VALUES (?,?,?,?,?)",
                       ("context", row["scope"], row["identifier_kind"], row["price_kind"], row["request"]))
            for i, event in enumerate(item(data, "multiplicity", "application")["value"]):
                db.execute("INSERT INTO events VALUES (?,?)", (i, event))
            db.commit()

        def readback():
            # Never retain an expected value for an absent storage row.
            for case in data["observed"]["cases"]:
                case["stages"]["storage"] = {"status": "NOT_RUN", "value": None}

            def observed(kind, value):
                item(data, kind, "storage").update(status="OBSERVED", value=value)

            # A fresh connection after the writer closed; no copy-forward.
            with closing(sqlite3.connect(path)) as reader:
                for kind, presence, value in reader.execute("SELECT * FROM scalar_values"):
                    observed(kind, {"presence": presence, "value": value})
                for kind, presence, seconds, nanos in reader.execute("SELECT * FROM time_values"):
                    observed(kind, {"presence": presence, "seconds": seconds, "nanos": nanos})
                for kind, amount, unit, currency in reader.execute("SELECT * FROM amounts"):
                    observed(kind, {"amount": amount, "unit": unit, "currency": currency})
                for kind, scope, id_kind, price_kind, request in reader.execute("SELECT * FROM contexts"):
                    observed(kind, {"scope": scope, "identifier_kind": id_kind,
                                    "price_kind": price_kind, "request": request})
                observed("multiplicity", [
                    row[0] for row in reader.execute("SELECT event FROM events ORDER BY ordinal")])
        readback()
        self.assertEqual(s.evaluate(data)["status"], "OBSERVATIONS_MATCH")
        # A rolled back change must not masquerade as durable storage.
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("UPDATE time_values SET nanos=1 WHERE kind='nanos'")
            writer.rollback()
        readback()
        self.assertEqual(s.evaluate(data)["status"], "OBSERVATIONS_MATCH")
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("UPDATE time_values SET nanos=123456000 WHERE kind='nanos'")
            writer.execute("DELETE FROM events WHERE ordinal=1")
            writer.execute("DELETE FROM amounts WHERE kind='money'")
            writer.commit()
        readback()
        result = s.evaluate(data)
        self.assertEqual(result["status"], "BLOCKED")
        bad = {row["kind"] for row in result["cases"] if row["stages"]["storage"] == "UNDECLARED_LOSS"}
        self.assertEqual(bad, {"nanos", "multiplicity"})
        self.assertIn("SEMANTIC_OBSERVATION_MISSING", result["problems"])
        self.assertEqual(item(data, "money", "storage")["status"], "NOT_RUN")

    def test_sqlite_numeric_affinity_decimal_collision(self):
        # Independent decimal strings, including two distinct values that
        # collapse to the same binary64 value. Other stages are synthetic.
        data = packet()
        values = {
            "money": "100.25",
            "money-precision": "100.250000000000001",
            "money-large-a": "9007199254740992.01",
            "money-large-b": "9007199254740992.02",
        }
        original = next(row for row in data["expect"]["cases"] if row["id"] == "money")
        for key, amount in values.items():
            if key == "money":
                continue
            row = copy.deepcopy(original)
            row["id"] = key
            row["value"]["amount"] = amount
            data["expect"]["cases"].append(row)
            data["observed"]["cases"].append({"id": key, "stages": {
                stage: {"status": "OBSERVED", "value": copy.deepcopy(row["value"])}
                for stage in s.STAGES}})
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "affinity.sqlite"
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("CREATE TABLE amounts (id TEXT PRIMARY KEY, exact TEXT, approximate NUMERIC, real_value REAL)")
            writer.executemany("INSERT INTO amounts VALUES (?,?,?,?)",
                               [(key, amount, amount, amount) for key, amount in values.items()])
            writer.commit()

        def readback(column):
            for key in values:
                item(data, key, "storage").update(status="NOT_RUN", value=None)
            # Fixed SQL identifiers only, never caller input.
            query = {
                "exact": "SELECT id, exact FROM amounts",
                "approximate": "SELECT id, approximate FROM amounts",
                "real_value": "SELECT id, real_value FROM amounts",
            }[column]
            observed = {}
            with closing(sqlite3.connect(path)) as reader:
                for key, amount in reader.execute(query):
                    observed[key] = amount
                    # Normalize numeric text, without recovering lost digits
                    # from the oracle. repr/str alone may hide binary rounding.
                    value = {"amount": format(s.Decimal(str(amount)), "f"),
                             "unit": "MONEY", "currency": "RUB"}
                    item(data, key, "storage").update(status="OBSERVED", value=value)
            return observed, s.evaluate(data)

        exact, result = readback("exact")
        self.assertEqual(exact, values)
        self.assertEqual(result["status"], "OBSERVATIONS_MATCH")
        for column in ("approximate", "real_value"):
            with self.subTest(column=column):
                observed, result = readback(column)
                self.assertEqual(observed["money"], observed["money-precision"])
                self.assertEqual(observed["money-large-a"], observed["money-large-b"])
                self.assertEqual(result["status"], "BLOCKED")
                losses = {row["id"] for row in result["cases"]
                          if row["stages"]["storage"] == "UNDECLARED_LOSS"}
                self.assertEqual(losses, set(values) - {"money"})

    def test_cli_bounded_and_no_raw_values(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/semantic_preservation.py")],
                                  input=raw, capture_output=True, timeout=10, check=False)
        good = run(json.dumps(packet()).encode())
        self.assertEqual(good.returncode, 0)
        self.assertNotIn(b"fixture-request", good.stdout)
        self.assertNotIn(b"100.25", good.stdout)
        data = packet()
        item(data, "multiplicity", "storage")["value"].pop()
        self.assertEqual(run(json.dumps(data).encode()).returncode, 1)
        self.assertEqual(run(b'{"x":1,"x":2}').returncode, 2)
        self.assertEqual(run(b"x" * (s.MAX_BYTES + 1)).returncode, 2)


if __name__ == "__main__":
    unittest.main()
