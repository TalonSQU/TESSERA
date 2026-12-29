"""Review a supplied virtual-disk dependency graph without accessing Hyper-V."""
from __future__ import annotations

import json
import re
import sys

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
MAX_NODES = 4096
MAX_EDGES = 65536
MAX_INPUT = 4 * 1024 * 1024
SCOPES = {"hosts", "checkpoints", "external_consumers", "unregistered_configs", "disks"}


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("INVALID_ID")
    return value.casefold()


def acyclic(parents):
    done = set()
    for start in parents:
        visiting = set()
        node = start
        while node in parents and node not in done:
            if node in visiting:
                raise ValueError("DEPENDENCY_CYCLE")
            visiting.add(node)
            node = parents[node]
        done.update(visiting)


def review_dependencies(disks, consumers, coverage):
    """Retain reachable disks and ancestors. Unreferenced disks still need review."""
    if (not isinstance(disks, list) or not isinstance(consumers, list)
            or len(disks) > MAX_NODES or len(consumers) > MAX_NODES
            or not isinstance(coverage, dict) or set(coverage) != SCOPES
            or any(v is not None and type(v) is not bool for v in coverage.values())):
        raise ValueError("INVALID_GRAPH")
    complete = all(v is True for v in coverage.values())
    disk_map, parents = {}, {}
    for disk in disks:
        if not isinstance(disk, dict) or set(disk) != {"id", "kind", "parent"}:
            raise ValueError("INVALID_DISK")
        key = identifier(disk["id"])
        kind, parent = disk["kind"], disk["parent"]
        if key in disk_map or kind not in ("BASE", "DIFFERENCING", "UNKNOWN"):
            raise ValueError("INVALID_DISK")
        if kind == "BASE" and parent is not None:
            raise ValueError("BASE_HAS_PARENT")
        parent = None if parent is None else identifier(parent)
        if kind == "UNKNOWN" or (kind == "DIFFERENCING" and parent is None):
            complete = False
        disk_map[key] = disk["id"]
        parents[key] = parent
    acyclic(parents)
    if any(p is not None and p not in disk_map for p in parents.values()):
        complete = False

    consumer_map, consumer_parents, roots = {}, {}, set()
    edges = 0
    for consumer in consumers:
        if not isinstance(consumer, dict) or set(consumer) != {"id", "kind", "parent", "disks"}:
            raise ValueError("INVALID_CONSUMER")
        key = identifier(consumer["id"])
        kind, parent, attached = consumer["kind"], consumer["parent"], consumer["disks"]
        if key in consumer_map or kind not in ("VM", "CHECKPOINT", "EXTERNAL", "UNREGISTERED"):
            raise ValueError("INVALID_CONSUMER")
        if kind != "CHECKPOINT" and parent is not None:
            raise ValueError("INVALID_CONSUMER_PARENT")
        if kind == "CHECKPOINT" and parent is None:
            complete = False
        consumer_map[key] = kind
        consumer_parents[key] = None if parent is None else identifier(parent)
        if attached is None:
            complete = False
            continue
        if not isinstance(attached, list):
            raise ValueError("INVALID_ATTACHMENTS")
        edges += len(attached)
        if edges > MAX_EDGES:
            raise ValueError("EDGE_LIMIT")
        keys = [identifier(item) for item in attached]
        if len(set(keys)) != len(keys):
            raise ValueError("DUPLICATE_ATTACHMENT")
        roots.update(keys)
    acyclic(consumer_parents)
    for key, parent in consumer_parents.items():
        if parent is not None and consumer_map.get(parent) not in ("VM", "CHECKPOINT"):
            complete = False
    if any(key not in disk_map for key in roots):
        complete = False
    retained = set()
    for root in roots:
        node = root
        while node in disk_map and node not in retained:
            retained.add(node)
            node = parents[node]
    return {"status": "SUPPLIED_GRAPH_COMPLETE" if complete else "INCOMPLETE",
            "disks": [{"id": original, "decision": "KEEP" if key in retained else
                       "REVIEW_UNREFERENCED" if complete else "UNKNOWN"}
                      for key, original in sorted(disk_map.items())],
            "live_inventory": "NOT_VERIFIED", "deletion_authorized": False}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_KEY")
        result[key] = value
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError("INPUT_LIMIT")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        if (not isinstance(value, dict) or set(value) != {"schema_version", "disks", "consumers", "coverage"}
                or type(value["schema_version"]) is not int or value["schema_version"] != 1):
            raise ValueError("INVALID_SCHEMA")
        result = review_dependencies(value["disks"], value["consumers"], value["coverage"])
        code = 0 if result["status"] == "SUPPLIED_GRAPH_COMPLETE" else 1
    except (ValueError, UnicodeError, RecursionError, TypeError):
        result, code = {"status": "BLOCKED", "deletion_authorized": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
