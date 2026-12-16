#!/usr/bin/env python3
"""Read-only selection of independent work from an explicit local task snapshot."""
from __future__ import annotations

import argparse
from collections import deque
import json
import re
import sys
import unicodedata
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
STATES = frozenset({"BACKLOG", "READY", "IN_PROGRESS", "WAIT_DEPENDENCY", "WAIT_CI",
                    "CI_FAILED", "READY_TO_INTEGRATE", "WAIT_RELEASE", "WAIT_OWNER",
                    "BLOCKED", "COMPLETE"})
HELD = frozenset({"IN_PROGRESS", "WAIT_CI", "CI_FAILED", "READY_TO_INTEGRATE",
                  "WAIT_RELEASE", "WAIT_OWNER", "BLOCKED"})
PRIORITIES = ("P0", "P1", "P2")
MAX_BYTES = 2 * 1024 * 1024
DEVICE = re.compile(r"(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³]|conin\$|conout\$)\Z")


class PlanError(ValueError):
    """Invalid or incomplete planning input."""


def require(condition, code):
    if not condition:
        raise PlanError(code)


def identifiers(values):
    require(isinstance(values, list) and len(values) <= 1000 and
            all(isinstance(x, str) and ID.fullmatch(x) for x in values), "PLAN_IDS")
    require(len(set(values)) == len(values), "PLAN_DUPLICATE_ID")
    return values


def path_scope(value):
    require(isinstance(value, str) and 0 < len(value) <= 512, "PLAN_SCOPE")
    if value == ".":
        return value
    parts = [unicodedata.normalize("NFC", p.casefold()) for p in value.split("/")]
    require(all(p not in ("", ".", "..") and not p.endswith((".", " ")) and
                not any(ord(c) < 32 or unicodedata.category(c) == "Cs" or c in '\\:*?"<>|' for c in p) for p in parts), "PLAN_SCOPE")
    require(all(not DEVICE.fullmatch(p.split(".", 1)[0].rstrip(" ")) for p in parts), "PLAN_SCOPE")
    return "/".join(parts)


def overlaps(a, b):
    return a == "." or b == "." or a == b or a.startswith(b + "/") or b.startswith(a + "/")


def conflicts(a, b):
    return (bool(a["resources"] & b["resources"]) or
            any(overlaps(x, y) for x in a["scope"] for y in b["scope"]))


def plan(data):
    require(isinstance(data, dict) and set(data) == {"streams", "tasks"}, "PLAN_FORMAT")
    streams = identifiers(data["streams"])
    rows = data["tasks"]
    require(streams and isinstance(rows, list) and len(rows) <= 1000, "PLAN_SIZE")
    tasks = {}
    fields = {"id", "stream", "priority", "status", "depends_on", "write_scope", "resources", "read_only", "evidence"}
    for row in rows:
        require(isinstance(row, dict) and set(row) == fields, "PLAN_TASK_FORMAT")
        name = identifiers([row["id"]])[0]
        require(name not in tasks and row["stream"] in streams and row["priority"] in PRIORITIES and
                isinstance(row["status"], str) and row["status"] in STATES, "PLAN_TASK_STATE")
        deps = identifiers(row["depends_on"])
        resources = {x.casefold() for x in identifiers(row["resources"])}
        scope = row["write_scope"]
        require(isinstance(scope, list) and len(scope) <= 100 and type(row["read_only"]) is bool, "PLAN_SCOPE")
        scope = {path_scope(x) for x in scope}
        require(bool(scope) != row["read_only"], "PLAN_SCOPE_UNKNOWN")
        evidence = row["evidence"]
        require(isinstance(evidence, list) and len(evidence) <= 100 and
                all(isinstance(x, str) and 0 < len(x.strip()) <= 512 for x in evidence), "PLAN_EVIDENCE")
        require(row["status"] != "COMPLETE" or evidence, "PLAN_COMPLETE_WITHOUT_EVIDENCE")
        tasks[name] = {"id": name, "stream": row["stream"], "priority": row["priority"],
                       "status": row["status"], "deps": deps, "scope": scope, "resources": resources}
    for task in tasks.values():
        require(set(task["deps"]) <= tasks.keys(), "PLAN_UNKNOWN_DEPENDENCY")
    # Kahn traversal: each node and each dependency edge is visited once.
    remaining = {name: len(task["deps"]) for name, task in tasks.items()}
    dependents = {name: [] for name in tasks}
    for name, task in tasks.items():
        for dep in task["deps"]:
            dependents[dep].append(name)
    ready = deque(name for name, degree in remaining.items() if degree == 0)
    visited = 0
    while ready:
        name = ready.popleft()
        visited += 1
        for dependent in dependents[name]:
            remaining[dependent] -= 1
            if remaining[dependent] == 0:
                ready.append(dependent)
    require(visited == len(tasks), "PLAN_DEPENDENCY_CYCLE")
    for task in tasks.values():
        require(task["status"] != "COMPLETE" or all(tasks[d]["status"] == "COMPLETE" for d in task["deps"]),
                "PLAN_COMPLETE_DEPENDENCY_OPEN")
    held = [t for t in tasks.values() if t["status"] in HELD]
    selected = []
    deferred = {}
    for stream in streams:
        choices = sorted((t for t in tasks.values() if t["stream"] == stream and t["status"] in {"READY", "CI_FAILED"}),
                         key=lambda t: (PRIORITIES.index(t["priority"]), t["status"] != "CI_FAILED", t["id"]))
        for task in choices:
            name = task["id"]
            unmet = [d for d in task["deps"] if tasks[d]["status"] != "COMPLETE"]
            blockers = sorted({t["id"] for t in held + selected if t["id"] != name and conflicts(task, t)})
            if unmet or blockers:
                deferred[name] = {"dependencies": unmet, "conflicts": blockers}
                continue
            selected.append(task)
            break
    return {"selection": [{"id": t["id"], "stream": t["stream"],
                           "action": "FIX_CI" if t["status"] == "CI_FAILED" else "START"} for t in selected],
            "deferred": deferred,
            "waiting": sorted(t["id"] for t in tasks.values() if t["status"] in HELD),
            "status": "READY_WORK" if selected else "NO_READY_WORK",
            "scope": "ADVISORY_SNAPSHOT_NOT_A_LOCK"}


def plan_work(data, max_active=2):
    if type(max_active) is not int or not 1 <= max_active <= 1000:
        raise PlanError("WORK_BUDGET_INVALID")
    result = plan(data)
    rows = {row["id"]: row for row in data["tasks"]}
    held = {name for name, row in rows.items()
            if row["status"] in HELD and not row["read_only"]}
    initial = len(held)
    accepted_new = set()
    budget_full = len(held) >= max_active
    for item in result["selection"]:
        name = item["id"]
        row = rows[name]
        if not row["read_only"] and name not in held:
            if initial + len(accepted_new) >= max_active:
                budget_full = True
                continue
            accepted_new.add(name)

    if budget_full:
        # Reuse the canonical planner after removing only new writes that cannot
        # fit. This lets its normal priority/conflict logic find a read-only
        # fallback in the same stream without duplicating that logic here.
        prior_deferred = result["deferred"]
        planning_data = dict(data)
        planning_data["tasks"] = []
        excluded = []
        for row in data["tasks"]:
            candidate = dict(row)
            if (candidate["status"] in {"READY", "CI_FAILED"} and
                    not candidate["read_only"] and candidate["id"] not in held and
                    candidate["id"] not in accepted_new):
                candidate["status"] = "BACKLOG"
                excluded.append(candidate["id"])
            planning_data["tasks"].append(candidate)
        result = plan(planning_data)
        for name in excluded:
            details = dict(prior_deferred.get(name, {}))
            details.update(result["deferred"].get(name, {}))
            details.update({"reason": "WRITE_BUDGET"})
            result["deferred"][name] = details

    after_selection = initial + sum(
        not rows[item["id"]]["read_only"] and item["id"] not in held
        for item in result["selection"])
    result["status"] = "READY_WORK" if result["selection"] else "NO_READY_WORK"
    result["write_budget"] = {"max_active": max_active, "held": initial,
                              "after_selection": after_selection}
    return result


def plan_cycle(data, max_active=2, research_stream=None):
    """Choose one next advisory action; the caller must refresh after each step.

    Observed statuses and evidence are supplied by the existing task source,
    not acquired or authenticated here. Never merge, retry, or claim work.
    """
    base = plan_work(data, max_active)
    rows = data["tasks"]
    streams = data["streams"]
    require(research_stream is None or
            (isinstance(research_stream, str) and research_stream in streams),
            "CYCLE_RESEARCH_STREAM")
    research = [r for r in rows if research_stream is not None and
                r["stream"] == research_stream]
    require(all(r["read_only"] for r in research), "CYCLE_RESEARCH_WRITE")
    research_ids = {r["id"] for r in research}
    by_id = {r["id"]: r for r in rows}
    held_streams = {r["stream"] for r in rows
                    if r["status"] in HELD and not r["read_only"]}
    order = lambda r: (streams.index(r["stream"]), PRIORITIES.index(r["priority"]), r["id"])

    def projection(allowed):
        return {"streams": streams, "tasks": [
            {**r, "status": "BACKLOG"}
            if r["status"] == "READY" and not allowed(r) else dict(r)
            for r in rows]}

    def response(action, reason, plan_result=None):
        budget = dict(base["write_budget"])
        budget["after_selection"] = budget["held"] + int(
            action is not None and action["action"] == "START" and
            not by_id[action["id"]]["read_only"])
        return {"next_action": action, "reason": reason,
                "waiting": base["waiting"], "write_budget": budget,
                "scope": "ADVISORY_SNAPSHOT_NOT_A_LOCK",
                "snapshot_freshness": "NOT_VERIFIED",
                "execution_authorized": False, "reobserve_before_action": True,
                "plan": plan_result}

    # Review a completed candidate before starting more work. This is a
    # read-only review recommendation, not permission to integrate.
    ready = sorted((r for r in rows if r["status"] == "READY_TO_INTEGRATE"
                    and r["id"] not in research_ids), key=order)
    for r in ready:
        if r["evidence"] and all(by_id[d]["status"] == "COMPLETE" for d in r["depends_on"]):
            return response({"id": r["id"], "stream": r["stream"],
                             "action": "REVIEW_INTEGRATION"}, "COMPLETED_CHECK_REVIEW")
    # Resume failed checks first. CI_FAILED already holds its write slot.
    failures = plan_work(projection(lambda _: False), max_active)
    for item in failures["selection"]:
        if item["action"] == "FIX_CI" and item["id"] not in research_ids:
            return response(item, "RESUME_FAILED_CHECK", failures)
    # No new write within an occupied stream. Independent streams may proceed.
    delivery = plan_work(projection(lambda r: r["id"] not in research_ids and
                         (r["read_only"] or r["stream"] not in held_streams)), max_active)
    for item in delivery["selection"]:
        if item["id"] not in research_ids:
            return response(item, "INDEPENDENT_READY_WORK", delivery)
    if ready:
        r = ready[0]
        return response({"id": r["id"], "stream": r["stream"],
                         "action": "RECONCILE"}, "INTEGRATION_EVIDENCE_OR_DEPENDENCY_MISSING")
    # Only an explicitly queued research question may fill otherwise idle time.
    # Preserve every holding state/resource and dependency in the projection.
    if research:
        fallback = plan_work(projection(lambda r: r["id"] in research_ids), max_active)
        for item in fallback["selection"]:
            if item["id"] in research_ids:
                return response({**item, "action": "RESEARCH"}, "NO_DELIVERY_READY", fallback)
    return response(None, "NO_AUTHORIZED_READY_WORK", delivery)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "PLAN_DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--max-active", type=int, help="Optional write budget (cycle default: 2)")
    parser.add_argument("--cycle", action="store_true", help="Recommend exactly one next action")
    parser.add_argument("--research-stream", help="Explicit read-only research stream; requires --cycle")
    args = parser.parse_args()
    if args.research_stream is not None and not args.cycle:
        parser.error("--research-stream requires --cycle")
    try:
        with args.tasks.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "PLAN_SIZE")
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        if args.cycle:
            result = plan_cycle(data, 2 if args.max_active is None else args.max_active, args.research_stream)
        elif args.max_active is not None:
            result = plan_work(data, args.max_active)
        else:
            result = plan(data)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        print(str(exc) if isinstance(exc, PlanError) else "PLAN_INPUT_INVALID", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
