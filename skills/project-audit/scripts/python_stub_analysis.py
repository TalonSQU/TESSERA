#!/usr/bin/env python3
"""Find syntactic Python stub candidates in supplied source without executing it."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import pathlib
import subprocess
import sys

MAX_SOURCE = 1024 * 1024
MAX_INPUT = 2 * MAX_SOURCE
MAX_NODES = 100_000
MAX_CANDIDATES = 5000


class AnalysisError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise AnalysisError(code)


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = dotted(node.value)
        return prefix + "." + node.attr if prefix else ""
    return ""


def stub_kind(body):
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    if not body:
        return "DOCSTRING_ONLY"
    kinds = set()
    for stmt in body:
        if isinstance(stmt, ast.Pass):
            kinds.add("PASS")
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
            kinds.add("ELLIPSIS")
        elif isinstance(stmt, ast.Raise) and stmt.cause is None:
            value = stmt.exc.func if isinstance(stmt.exc, ast.Call) else stmt.exc
            if dotted(value) not in ("NotImplementedError", "builtins.NotImplementedError"):
                return None
            if isinstance(stmt.exc, ast.Call) and (stmt.exc.keywords or
                    not all(isinstance(arg, ast.Constant) for arg in stmt.exc.args)):
                return None
            kinds.add("NOT_IMPLEMENTED")
        else:
            return None
    return next(iter(kinds)) if len(kinds) == 1 else "MIXED_STUB"


def analyze(source):
    require(type(source) is str, "SOURCE_INVALID")
    raw = source.encode("utf-8")
    require(len(raw) <= MAX_SOURCE, "SOURCE_LIMIT")
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise AnalysisError("PYTHON_PARSE_FAILED") from exc
    nodes = list(ast.walk(tree))
    require(len(nodes) <= MAX_NODES, "NODE_LIMIT")
    candidates = []
    functions = 0
    for node in nodes:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        functions += 1
        kind = stub_kind(node.body)
        if kind is None:
            continue
        decorators = {dotted(d) for d in node.decorator_list}
        declaration = bool(decorators & {"abstractmethod", "abc.abstractmethod", "overload",
                                        "typing.overload", "typing_extensions.overload"})
        candidates.append({"line": node.lineno, "end_line": node.end_lineno, "kind": kind,
                           "declaration_hint": declaration,
                           "async": isinstance(node, ast.AsyncFunctionDef)})
        require(len(candidates) <= MAX_CANDIDATES, "CANDIDATE_LIMIT")
    candidates.sort(key=lambda x: (x["line"], x["end_line"]))
    return {"schema_version": 1, "status": "SYNTAX_ANALYZED",
            "source_sha256": hashlib.sha256(raw).hexdigest(), "functions": functions,
            "candidates": candidates, "implementation_status": "NOT_VERIFIED",
            "execution": "NOT_RUN", "source_authenticity": "NOT_VERIFIED"}


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "DUPLICATE_KEY")
        out[key] = value
    return out


def worker_limits():
    # Linux/Unix limits supplement the parent timeout. Windows has no resource module.
    if os.name == "posix":
        import resource
        for kind, ceiling in ((resource.RLIMIT_CPU, 4), (resource.RLIMIT_AS, 512 * 1024 * 1024)):
            soft, hard = resource.getrlimit(kind)
            limit = ceiling if hard == resource.RLIM_INFINITY else min(ceiling, hard)
            resource.setrlimit(kind, (limit, limit))


def worker(raw):
    worker_limits()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(type(data) is dict and set(data) == {"source"}, "SCHEMA_INVALID")
    return analyze(data["source"])


def isolated(raw):
    try:
        proc = subprocess.run([sys.executable, "-I", "-B", str(pathlib.Path(__file__).resolve()), "--worker"],
                              input=raw, capture_output=True, timeout=8, check=False)
    except subprocess.TimeoutExpired as exc:
        raise AnalysisError("WORKER_TIMEOUT") from exc
    require(proc.returncode in (0, 2) and len(proc.stdout) <= MAX_INPUT and not proc.stderr,
            "WORKER_FAILED")
    result = json.loads(proc.stdout)
    require(type(result) is dict and
            ((proc.returncode == 0 and result.get("status") == "SYNTAX_ANALYZED") or
             (proc.returncode == 2 and result.get("status") == "BLOCKED")), "WORKER_FAILED")
    return result, proc.returncode


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "INPUT_LIMIT")
        if sys.argv[1:] == ["--worker"]:
            result, code = worker(raw), 0
        else:
            require(not sys.argv[1:], "ARGUMENT_INVALID")
            result, code = isolated(raw)
    except AnalysisError as exc:
        result, code = {"status": "BLOCKED", "reason": str(exc)}, 2
    except (ValueError, UnicodeError, RecursionError, OSError, subprocess.SubprocessError):
        result, code = {"status": "BLOCKED", "reason": "INPUT_OR_WORKER_INVALID"}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
