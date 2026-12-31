"""Local UI catalog CLI and read-only template builder."""
import argparse
import json
from pathlib import Path
import re
import sys

from ui_catalog import Catalog
from ui_compose import compose
import design_contract

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "assets" / "ui-workbench"
MAX_SPEC = 64_000


def build(catalog, id, name, target):
    template = catalog.template(id)
    proposal = compose(catalog, name, target, template["items"])
    files = []
    for item in proposal["files"]:
        source = catalog.get(item["id"])
        files.append(dict(item, content=source["content"]))
    return {"template": id, "tsx": proposal["tsx"], "files": files, "writes": False}


def doctor(catalog):
    for ident in sorted(catalog.entries):
        catalog.get(ident)
    for template in catalog.list_templates():
        build(catalog, template["id"], "Preview", "src/Preview.tsx")
    return {"status": "CATALOG_CHECKED", "components": len(catalog.entries),
            "templates": len(catalog.templates), "writes": False}


def read_spec(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_SPEC + 1)
    if len(raw) > MAX_SPEC:
        raise ValueError("spec too large")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=design_contract.unique_pairs)
    if not isinstance(data, dict) or set(data) != {"name", "target", "items"}:
        raise ValueError("expected name, target and items")
    return data


def theme_css(data, expected=None):
    css = design_contract.css(data, expected)
    def role(match):
        name = "surface" if match[1] == "background" else match[1]
        return "  --ui-" + name + ":"
    css = re.sub(r"(?m)^  --([a-z-]+):", role, css)
    return css.replace("\n}", "\n  --ui-border: var(--ui-muted);\n}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--stack")
    search.add_argument("--required", action="append", default=None, help="Required feature; repeat for multiple features")
    search.add_argument("--limit", type=int, default=10)
    get = sub.add_parser("get")
    get.add_argument("id")
    plan = sub.add_parser("plan")
    plan.add_argument("id")
    plan.add_argument("target")
    plan.add_argument("--existing-path", action="append", default=[])
    sub.add_parser("templates")
    make = sub.add_parser("build")
    make.add_argument("id")
    make.add_argument("--name", required=True)
    make.add_argument("--target", required=True)
    custom = sub.add_parser("compose")
    custom.add_argument("--spec", type=Path, required=True)
    sub.add_parser("doctor")
    tokens = sub.add_parser("tokens")
    tokens.add_argument("--contract", type=Path, required=True)
    tokens.add_argument("--expect", type=Path)
    args = parser.parse_args(argv)
    if (args.catalog is None) != (args.root is None):
        parser.error("--catalog and --root must be supplied together")
    try:
        if args.command == "tokens":
            data = design_contract.load(args.contract)
            expected = design_contract.load(args.expect) if args.expect else None
            print(theme_css(data, expected), end="")
            return 0
        root = args.root or DEFAULT_ROOT
        catalog = Catalog(args.catalog or root / "catalog.json", root)
        if args.command == "search":
            if args.required is not None:
                if not args.stack:
                    raise ValueError("--stack is required with --required")
                result = catalog.search_compatible(args.query, stack=args.stack, required=args.required, limit=args.limit)
            else:
                result = catalog.search(args.query, args.stack, args.limit)
        elif args.command == "get":
            result = catalog.get(args.id)
        elif args.command == "plan":
            result = catalog.plan(args.id, args.target, args.existing_path)
        elif args.command == "templates":
            result = catalog.list_templates()
        elif args.command == "build":
            result = build(catalog, args.id, args.name, args.target)
        elif args.command == "compose":
            result = compose(catalog, **read_spec(args.spec))
        else:
            result = doctor(catalog)
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, RecursionError, OverflowError) as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
