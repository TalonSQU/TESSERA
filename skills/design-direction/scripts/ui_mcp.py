"""Small local stdio MCP adapter for the read-only UI catalog."""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from ui_catalog import Catalog
from ui_compose import compose
from ui_tool import build

VERSION = "2025-11-25"
SUPPORTED = {VERSION, "2025-06-18", "2025-03-26"}
MAX_LINE = 64_000

TOOLS = [
    {"name": "ui_templates", "description": "List local screen templates.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "ui_build", "description": "Propose a template screen and verified component sources without writing files.",
     "inputSchema": {"type": "object", "properties": {
         "id": {"type": "string"}, "name": {"type": "string"}, "target": {"type": "string"}},
         "required": ["id", "name", "target"], "additionalProperties": False}},
    {"name": "ui_search", "description": "Search the explicitly configured local component catalog.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "stack": {"type": "string"},
         "limit": {"type": "integer", "minimum": 1, "maximum": 50}},
         "required": ["query"], "additionalProperties": False}},
    {"name": "ui_get", "description": "Read a local component after verifying its SHA-256.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}},
         "required": ["id"], "additionalProperties": False}},
    {"name": "ui_plan", "description": "Propose a read-only integration and check supplied paths for conflicts.",
     "inputSchema": {"type": "object", "properties": {
         "id": {"type": "string"}, "target": {"type": "string"},
         "existing_paths": {"type": "array", "items": {"type": "string"}}},
         "required": ["id", "target"], "additionalProperties": False}},
    {"name": "ui_compose", "description": "Generate a read-only React TSX screen proposal from verified catalog components. Review and typecheck before integration.",
     "inputSchema": {"type": "object", "properties": {
         "name": {"type": "string"}, "target": {"type": "string"},
         "items": {"type": "array", "minItems": 1, "maxItems": 30, "items": {
             "type": "object", "properties": {"id": {"type": "string"}, "path": {"type": "string"},
                 "props": {"type": "object", "additionalProperties": {"type": ["string", "number", "boolean", "null"]}},
                 "state": {"type": "string"}}, "required": ["id", "path"], "additionalProperties": False}}},
         "required": ["name", "target", "items"], "additionalProperties": False}},
]


def error(id, code, message):
    return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


def dispatch(catalog, msg, state):
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return error(None, -32600, "Invalid Request")
    id = msg.get("id")
    method = msg["method"]
    if "id" not in msg:
        if method == "notifications/initialized" and state.get("phase") == "negotiated":
            state["phase"] = "ready"
        return None
    if type(id) not in (str, int):
        return error(None, -32600, "Invalid request id")
    params = msg.get("params", {})
    if not isinstance(params, dict):
        return error(id, -32602, "Invalid params")
    # MCP clients may attach request metadata to any request.
    if "_meta" in params and not isinstance(params["_meta"], dict):
        return error(id, -32602, "Invalid request metadata")
    params = {key: value for key, value in params.items() if key != "_meta"}
    if method == "initialize":
        if state.get("phase"):
            return error(id, -32600, "Already initialized")
        if (not isinstance(params.get("protocolVersion"), str)
                or not isinstance(params.get("capabilities"), dict)
                or not isinstance(params.get("clientInfo"), dict)
                or not all(isinstance(params["clientInfo"].get(k), str) for k in ("name", "version"))):
            return error(id, -32602, "Invalid initialize parameters")
        requested = params.get("protocolVersion")
        state["phase"] = "negotiated"
        result = {"protocolVersion": requested if isinstance(requested, str) and requested in SUPPORTED else VERSION,
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "tessera-ui-catalog", "version": "0.1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        if state.get("phase") != "ready":
            return error(id, -32002, "Server not initialized")
        if params:
            return error(id, -32602, "Pagination is not supported")
        result = {"tools": TOOLS}
    elif method == "tools/call":
        if state.get("phase") != "ready":
            return error(id, -32002, "Server not initialized")
        if not params.keys() <= {"name", "arguments"}:
            return error(id, -32602, "Invalid tool call parameters")
        name = params.get("name")
        args = params.get("arguments", {})
        allowed = {"ui_templates": (set(), set()),
                   "ui_build": ({"id", "name", "target"}, {"id", "name", "target"}),
                   "ui_search": ({"query"}, {"query", "stack", "limit"}),
                   "ui_get": ({"id"}, {"id"}),
                   "ui_plan": ({"id", "target"}, {"id", "target", "existing_paths"}),
                   "ui_compose": ({"name", "target", "items"}, {"name", "target", "items"})}
        if not isinstance(name, str) or name not in allowed:
            return error(id, -32602, "Unknown tool")
        required, permitted = allowed[name]
        if not isinstance(args, dict) or not required <= args.keys() or not args.keys() <= permitted:
            return error(id, -32602, "Invalid tool arguments")
        try:
            if name == "ui_templates":
                value = catalog.list_templates()
            elif name == "ui_build":
                value = build(catalog, **args)
            elif name == "ui_search":
                value = catalog.search(**args)
            elif name == "ui_get":
                value = catalog.get(**args)
            elif name == "ui_plan":
                value = catalog.plan(**args)
            else:
                value = compose(catalog, **args)
            result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]}
        except ValueError as exc:
            result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
        except (OSError, TypeError, RuntimeError):
            result = {"isError": True, "content": [{"type": "text", "text": "Catalog operation failed; check source availability."}]}
    else:
        return error(id, -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": id, "result": result}


def serve(catalog, inp, out):
    state = {}
    while True:
        line = inp.readline(MAX_LINE + 1)
        if not line:
            return
        if len(line) > MAX_LINE:
            out.write(json.dumps(error(None, -32600, "Message too large")) + "\n")
            out.flush()
            return
        try:
            msg = json.loads(line)
            response = dispatch(catalog, msg, state)
        except (ValueError, RecursionError):
            response = error(None, -32700, "Parse error")
        if response is not None:
            out.write(json.dumps(response, ensure_ascii=True) + "\n")
            out.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if (args.catalog is None) != (args.root is None):
        parser.error("--catalog and --root must be supplied together")
    if args.catalog is None:
        args.root = Path(__file__).resolve().parents[1] / "assets" / "ui-workbench"
        args.catalog = args.root / "catalog.json"
    try:
        catalog = Catalog(args.catalog, args.root)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(2, "Invalid catalog or root: " + str(exc) + "\n")
    serve(catalog, sys.stdin.buffer, sys.stdout)


if __name__ == "__main__":
    main()
