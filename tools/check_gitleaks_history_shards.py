#!/usr/bin/env python3
"""Aggregate two independently host/container-verified history shards.

Run only on trusted, same-run, exact-source receipts. No signature or
authenticity claim for arbitrary supplied files. Recompute the full reachable
inventory; fail closed on missing, stale, mixed or duplicate shards.
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import subprocess
import sys
import tempfile

from check_gitleaks_history import (capture_sharded_inventory, shard_context, history_snapshot,
                                    SHARD_COUNT, SUPPORTED_SHARD_COUNTS, OID, MAX_SECONDS, read_snapshot)
from check_gitleaks_history_container import LIMIT, RULE, MAX_CONTAINERS, DEADLINE, batches
from check_gitleaks_review import VERSION
from check_nvidia_tier1 import require
from check_official_local_install import fixture_env, InstallCheckError

PREFIX = b"GITLEAKS_HISTORY_SHARD_CONTAINER_PASS: "
CONTROLS = ("host_parity", "frame_digest", "blob_identity",
            "synthetic_previous_content", "removed_marker_host_fixture")
COUNTS = ("distinct_blobs", "empty", "scanned_nonempty", "bytes_scanned")
FIELDS = {"execution", "scope", "shard", "by_rule", "version", *COUNTS,
          "findings", "verdict", "batches", "container_workers", *CONTROLS,
          "path_specific_rules", "unreachable_objects", "remote_unfetched_refs",
          "elapsed_seconds", "host_elapsed_seconds"}


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, "HISTORY_SHARD_DUPLICATE_KEY")
        result[key] = value
    return result


def read_report(path, prefix=PREFIX):
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT and raw.startswith(prefix) and raw.endswith(b"\n")
            and raw.count(b"\n") == 1, "HISTORY_SHARD_REPORT_FORMAT")
    return json.loads(raw[len(prefix):], object_pairs_hook=unique)


def aggregate(blobs, head, refs_sha256, reports, *, shard_count=SHARD_COUNT):
    require(type(shard_count) is int and shard_count in SUPPORTED_SHARD_COUNTS, "HISTORY_SHARD_COUNT")
    require(isinstance(reports, list) and len(reports) == shard_count,
            "HISTORY_SHARD_REPORT_COUNT")
    expected = [shard_context(blobs, index, head, refs_sha256, shard_count=shard_count) for index in range(shard_count)]
    seen, covered, rules = set(), set(), collections.Counter()
    totals = collections.Counter()
    elapsed, host_elapsed = [], []
    for report in reports:
        require(isinstance(report, dict) and set(report) == FIELDS
                and report["execution"] == "PASS" and report["scope"] == "HISTORY_SHARD_DOCKER_ONLY"
                and report["version"] == VERSION
                and all(report[key] == "PASS" for key in CONTROLS)
                and report["path_specific_rules"] == "NOT_RUN"
                and report["unreachable_objects"] == report["remote_unfetched_refs"] == "NOT_SCANNED",
                "HISTORY_SHARD_REPORT_SCHEMA")
        context = report["shard"]
        require(isinstance(context, dict) and type(context.get("index")) is int
                and 0 <= context["index"] < shard_count and context["index"] not in seen,
                "HISTORY_SHARD_REPORT_INDEX")
        index = context["index"]
        part, witness = expected[index]
        # Compare serialized context so bool/int equality cannot pass validation.
        same_context = json.dumps(context, sort_keys=True) == json.dumps(witness, sort_keys=True)
        if not same_context:
            # Emit fixed field names only. Receipts may contain untrusted values.
            known = ("schema_version", "head", "index", "refs_sha256", "count",
                     "full_snapshot_sha256", "full_blobs", "full_bytes",
                     "shard_snapshot_sha256")
            different = [key for key in known if key not in context or
                         json.dumps(context[key], sort_keys=True) != json.dumps(witness[key], sort_keys=True)]
            if set(context) - set(known):
                different.append("unexpected_fields")
            print("HISTORY_SHARD_DIFFERENCE: " + json.dumps(different), file=sys.stderr)
        require(same_context and not (covered & set(part)), "HISTORY_SHARD_WITNESS")
        empty = sum(size == 0 for size in part.values())
        counts = dict(zip(COUNTS, (len(part), empty, len(part) - empty, sum(part.values()))))
        require(all(type(report[key]) is int and report[key] == value for key, value in counts.items()),
                "HISTORY_SHARD_COVERAGE")
        require(type(report["batches"]) is int and report["batches"] == sum(1 for _ in batches(part))
                and type(report["container_workers"]) is int
                and 1 <= report["container_workers"] <= MAX_CONTAINERS
                and type(report["elapsed_seconds"]) in (int, float)
                and 0 <= report["elapsed_seconds"] < DEADLINE
                and type(report["host_elapsed_seconds"]) in (int, float)
                and 0 <= report["host_elapsed_seconds"] < MAX_SECONDS,
                "HISTORY_SHARD_METRICS")
        rows = report["by_rule"]
        require(isinstance(rows, list) and len(rows) <= 10000, "HISTORY_SHARD_RULES")
        per_shard = {}
        for row in rows:
            require(isinstance(row, dict) and set(row) == {"rule", "count"}
                    and isinstance(row["rule"], str) and RULE.fullmatch(row["rule"])
                    and row["rule"] not in per_shard and type(row["count"]) is int
                    and 0 < row["count"] <= 10000 * len(part), "HISTORY_SHARD_RULE")
            per_shard[row["rule"]] = row["count"]
        require(type(report["findings"]) is int and report["findings"] == sum(per_shard.values())
                and report["verdict"] == ("FINDINGS" if per_shard else "NO_FINDINGS"),
                "HISTORY_SHARD_FINDINGS")
        seen.add(index)
        covered.update(part)
        rules.update(per_shard)
        totals.update(counts)
        totals["batches"] += report["batches"]
        elapsed.append(report["elapsed_seconds"])
        host_elapsed.append(report["host_elapsed_seconds"])
    require(seen == set(range(shard_count)) and covered == set(blobs)
            and totals["distinct_blobs"] == len(blobs)
            and totals["bytes_scanned"] == sum(blobs.values()), "HISTORY_SHARD_FULL_COVERAGE")
    return {"execution": "PASS", "scope": "DISTINCT_REACHABLE_UTF8_BLOBS_SHARDED_DOCKER",
            "version": VERSION, "head": head, "snapshot_sha256": history_snapshot(blobs),
            "refs_sha256": refs_sha256,
            "shards": shard_count, **dict(totals), "findings": sum(rules.values()),
            "verdict": "FINDINGS" if rules else "NO_FINDINGS",
            "by_rule": [{"rule": name, "count": count} for name, count in sorted(rules.items())],
            "host_parity": "PASS", "frame_digest": "PASS", "blob_identity": "PASS",
            "synthetic_previous_content": "PASS", "removed_marker_host_fixture": "PASS",
            "path_specific_rules": "NOT_RUN", "unreachable_objects": "NOT_SCANNED",
            "remote_unfetched_refs": "NOT_SCANNED",
            "max_shard_seconds": max(elapsed), "sum_shard_seconds": sum(elapsed),
            "max_combined_shard_seconds": max(h + c for h, c in zip(host_elapsed, elapsed)),
            "sum_combined_shard_seconds": sum(host_elapsed) + sum(elapsed)}


def compare_baseline(result, host, isolated):
    """Same-run full host + container baseline; never accept partial receipts."""
    require(isinstance(host, dict) and host.get("execution") == "PASS"
            and host.get("version") == VERSION
            and host.get("scope") == "DISTINCT_REACHABLE_UTF8_BLOBS_LOCAL_REFS_AND_HEAD"
            and host.get("removed_marker_fixture") == "PASS"
            and isinstance(isolated, dict) and isolated.get("execution") == "PASS"
            and isolated.get("scope") == "DISTINCT_REACHABLE_UTF8_BLOBS_DOCKER"
            and isolated.get("version") == VERSION
            and all(isolated.get(key) == "PASS" for key in CONTROLS),
            "HISTORY_PILOT_BASELINE_SCOPE")
    history = host["history"]
    require(isinstance(history, dict) and history.get("snapshot_sha256") == result["snapshot_sha256"]
            and "shard" not in history and "shard" not in isolated,
            "HISTORY_PILOT_BASELINE_SNAPSHOT")
    for key in (*COUNTS, "findings"):
        require(all(type(item.get(key)) is int and item[key] == result[key]
                    for item in (history, isolated)), "HISTORY_PILOT_BASELINE_COUNTS")
    require(history.get("by_rule") == result["by_rule"]
            and history.get("verdict") == isolated.get("verdict") == result["verdict"],
            "HISTORY_PILOT_BASELINE_RULES")
    for item, bound in ((history, MAX_SECONDS), (isolated, DEADLINE)):
        seconds = item.get("elapsed_seconds")
        require(type(seconds) in (float, int) and 0 <= seconds < bound,
                "HISTORY_PILOT_BASELINE_TIME")
    return {"baseline_parity": "PASS",
            "baseline_host_seconds": history["elapsed_seconds"],
            "baseline_container_seconds": isolated["elapsed_seconds"],
            "baseline_combined_seconds": history["elapsed_seconds"] + isolated["elapsed_seconds"],
            "measurement_scope": "SCANNER_SECONDS_EXCLUDES_JOB_SETUP_QUEUE_AND_TRANSFER"}


def accept(repo, paths, expected_head, *, baseline_host=None, baseline_container=None, snapshot=None, shard_count=SHARD_COUNT):
    require(isinstance(expected_head, str) and OID.fullmatch(expected_head)
            and type(shard_count) is int and shard_count in SUPPORTED_SHARD_COUNTS
            and len(paths) == shard_count, "HISTORY_SHARD_INPUT")
    require((baseline_host is None) == (baseline_container is None),
            "HISTORY_PILOT_BASELINE_INPUT")
    repo = repo.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="tessera-history-aggregate-") as folder:
        env = fixture_env(pathlib.Path(folder))
        env.update({"GIT_NO_LAZY_FETCH": "1", "CI": "true"})
        def observe():
            head, blobs, refs_sha256 = capture_sharded_inventory(repo, env, snapshot=snapshot)
            require(head == expected_head, "HISTORY_SHARD_HEAD")
            return blobs, refs_sha256
        before, refs_sha256 = observe()
        result = aggregate(before, expected_head, refs_sha256, [read_report(path) for path in paths],
                           shard_count=shard_count)
        if baseline_host is not None:
            result.update(compare_baseline(
                result, read_report(baseline_host, b"GITLEAKS_HISTORY_EXECUTION_PASS: "),
                read_report(baseline_container, b"GITLEAKS_HISTORY_CONTAINER_PASS: ")))
        require(observe() == (before, refs_sha256), "HISTORY_SHARD_REFS_CHANGED")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=pathlib.Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--report", type=pathlib.Path, action="append", required=True)
    parser.add_argument("--shard-count", type=int, choices=SUPPORTED_SHARD_COUNTS, default=SHARD_COUNT)
    parser.add_argument("--baseline-host", type=pathlib.Path)
    parser.add_argument("--baseline-container", type=pathlib.Path)
    parser.add_argument("--ref-snapshot", type=pathlib.Path)
    args = parser.parse_args()
    try:
        snapshot = read_snapshot(args.ref_snapshot) if args.ref_snapshot else None
        result = accept(args.repo, args.report, args.expected_head,
                        baseline_host=args.baseline_host, baseline_container=args.baseline_container,
                        snapshot=snapshot, shard_count=args.shard_count)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, InstallCheckError) else ""
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,100}", code):
            code = "HISTORY_SHARD_AGGREGATE_FAILED"
        print("BLOCKED: " + code, file=sys.stderr)
        return 1
    print("GITLEAKS_HISTORY_SHARDED_PASS: " + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

