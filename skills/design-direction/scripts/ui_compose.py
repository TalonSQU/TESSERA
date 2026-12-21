"""Generate a read-only React TSX composition proposal from verified catalog entries."""
import json
import math
import posixpath
import re

from ui_catalog import relative_path

IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]{0,79}\Z")
PROP = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,79}\Z")


def tsx_path(value):
    value = relative_path(value)
    if not value.endswith(".tsx") or value.rsplit("/", 1)[-1] == ".tsx":
        raise ValueError("destination must be a .tsx path")
    return value


def literal(value):
    if type(value) not in (str, int, float, bool) and value is not None:
        raise ValueError("props must be scalar")
    if isinstance(value, str) and len(value) > 2000:
        raise ValueError("prop string too long")
    if type(value) in (int, float) and (abs(value) > 1e15 or not math.isfinite(value)):
        raise ValueError("invalid numeric prop")
    return json.dumps(value, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e")


def compose(catalog, name, target, items):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Z][A-Za-z0-9]{0,79}", name):
        raise ValueError("invalid screen name")
    target = tsx_path(target)
    if not isinstance(items, list) or not 1 <= len(items) <= 30:
        raise ValueError("expected 1 to 30 items")
    imports, elements, files, states = [], [], [], []
    destinations, ids = {target.casefold()}, set()
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict) or not {"id", "path"} <= item.keys() or not item.keys() <= {"id", "path", "props", "state"}:
            raise ValueError("invalid item")
        ident = item["id"]
        if not isinstance(ident, str) or ident in ids:
            raise ValueError("invalid or duplicate component id")
        ids.add(ident)
        dest = tsx_path(item["path"])
        folded = dest.casefold()
        if any(folded == p or folded.startswith(p + "/") or p.startswith(folded + "/") for p in destinations):
            raise ValueError("duplicate destination")
        destinations.add(folded)
        entry = catalog.get(ident)
        if not isinstance(entry.get("stack"), str) or entry["stack"].casefold() != "react":
            raise ValueError("composition requires React components")
        export = entry.get("export_name")
        if not isinstance(export, str) or not IDENT.fullmatch(export) or not export[0].isupper():
            raise ValueError("invalid component export_name")
        rel = posixpath.relpath(dest[:-4], posixpath.dirname(target) or ".")
        if not rel.startswith(("./", "../")):
            rel = "./" + rel
        alias = "Component" + str(index)
        if alias == name:
            alias += "View"
        imports.append("import { " + export + " as " + alias + " } from " + literal(rel) + ";")
        props = item.get("props", {})
        if not isinstance(props, dict) or len(props) > 30:
            raise ValueError("invalid props")
        attrs = []
        for key, value in sorted(props.items(), key=lambda pair: str(pair[0])):
            if (not isinstance(key, str) or not PROP.fullmatch(key) or key.lower().startswith("on")
                    or key.lower() in {"key", "ref", "children", "dangerouslysetinnerhtml", "constructor", "prototype"}):
                raise ValueError("unsafe prop name")
            attrs.append(key + "={" + literal(value) + "}")
        if "state" in item:
            state = item["state"]
            if entry.get("binding") != "string" or not isinstance(state, str) or len(state) > 2000 or "value" in props:
                raise ValueError("invalid string binding")
            var = "value" + str(index)
            setter = "setValue" + str(index)
            states.append("  const [" + var + ", " + setter + "] = useState(" + literal(state) + ");")
            attrs.extend(["value={" + var + "}", "onChange={(value: string) => " + setter + "(value)}"])
        elements.append("      <" + alias + (" " + " ".join(attrs) if attrs else "") + " />")
        files.append({"id": ident, "path": dest, "sha256": entry["sha256"]})
    if states:
        imports.insert(0, 'import { useState } from "react";')
    output = ('"use client";\n\n' if states else "") + "\n".join(imports) + "\n\nexport function " + name + "() {\n"
    if states:
        output += "\n".join(states) + "\n"
    output += "  return (\n    <>\n" + "\n".join(elements) + "\n    </>\n  );\n}\n"
    return {"tsx": output, "files": files}
