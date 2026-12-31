"""Read-only, explicitly rooted local UI component catalog."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

MAX_CATALOG = 2_000_000
MAX_SOURCE = 256_000
STOP_WORDS = frozenset({"a", "an", "the", "for", "of", "to", "and", "with", "in", "для", "и", "в", "на", "с", "не"})


def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def word_match(query, token):
    if query == token:
        return 2
    shorter, longer = sorted((query, token), key=len)
    if len(shorter) >= 4 and len(shorter) / len(longer) >= 0.65 and longer.startswith(shorter):
        return 1
    return 0


def reserved_name(part):
    stem = part.split(".")[0].rstrip(" ").upper()
    return stem in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} or bool(re.fullmatch(r"(?:COM|LPT)[1-9¹²³]", stem))


def relative_path(value):
    if not isinstance(value, str) or not value or len(value) > 240:
        raise ValueError("invalid relative path")
    if any(c in value for c in '\\:*?"<>|') or any(ord(c) < 32 for c in value):
        raise ValueError("invalid relative path")
    parts = value.split("/")
    if any(p in ("", ".", "..") or p.endswith((" ", ".")) or reserved_name(p) for p in parts):
        raise ValueError("invalid relative path")
    if PurePosixPath(value).is_absolute():
        raise ValueError("invalid relative path")
    return value


class Catalog:
    def __init__(self, catalog, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("root must be a directory")
        with Path(catalog).open("rb") as f:
            raw = f.read(MAX_CATALOG + 1)
        if len(raw) > MAX_CATALOG:
            raise ValueError("catalog too large")
        data = json.loads(raw)
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise ValueError("unsupported schema")
        entries = data.get("components")
        if not isinstance(entries, list) or len(entries) > 2000:
            raise ValueError("invalid components")
        self.entries = {}
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("invalid component")
            for key in ("id", "name", "description", "stack", "path", "sha256", "license", "source"):
                if not isinstance(entry.get(key), str) or not entry[key].strip() or len(entry[key]) > 2000:
                    raise ValueError("invalid component field: " + key)
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", entry["id"]) or entry["id"] in self.entries:
                raise ValueError("invalid or duplicate id")
            if not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
                raise ValueError("invalid sha256")
            relative_path(entry["path"])
            tags = entry.get("tags")
            if not isinstance(tags, list) or len(tags) > 50 or any(not isinstance(t, str) or len(t) > 100 for t in tags):
                raise ValueError("invalid tags")
            self.entries[entry["id"]] = {k: entry[k] for k in ("id", "name", "description", "stack", "path", "sha256", "license", "source", "tags")}
            features = entry.get("features", [])
            if (not isinstance(features, list) or len(features) > 50
                    or any(not isinstance(f, str) or not 0 < len(f) <= 100 for f in features)):
                raise ValueError("invalid features")
            self.entries[entry["id"]]["features"] = features
            if "export_name" in entry:
                export = entry["export_name"]
                if not isinstance(export, str) or not re.fullmatch(r"[A-Z][A-Za-z0-9_]{0,79}", export):
                    raise ValueError("invalid export name")
                self.entries[entry["id"]]["export_name"] = export
            if "binding" in entry:
                if entry["binding"] != "string" or "export_name" not in entry:
                    raise ValueError("invalid binding")
                self.entries[entry["id"]]["binding"] = "string"
        templates = data.get("templates", [])
        if not isinstance(templates, list) or len(templates) > 200:
            raise ValueError("invalid templates")
        self.templates = {}
        for template in templates:
            if not isinstance(template, dict) or set(template) != {"id", "name", "description", "items"}:
                raise ValueError("invalid template fields")
            for key in ("id", "name", "description"):
                if not isinstance(template[key], str) or not 0 < len(template[key].strip()) <= 500:
                    raise ValueError("invalid template metadata")
            ident = template["id"]
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", ident) or ident in self.templates:
                raise ValueError("invalid or duplicate template id")
            items = template["items"]
            if not isinstance(items, list) or not 1 <= len(items) <= 30:
                raise ValueError("invalid template items")
            if any(not isinstance(item, dict) or not isinstance(item.get("id"), str)
                   or item["id"] not in self.entries for item in items):
                raise ValueError("unknown template component")
            self.templates[ident] = template

    def list_templates(self):
        return [{key: value[key] for key in ("id", "name", "description")}
                for _, value in sorted(self.templates.items())]

    def template(self, id):
        if not isinstance(id, str) or id not in self.templates:
            raise ValueError("unknown template")
        return self.templates[id]

    def search(self, query, stack=None, limit=10):
        if not isinstance(query, str) or len(query) > 500 or not query.strip():
            raise ValueError("invalid query")
        if stack is not None and (not isinstance(stack, str) or len(stack) > 100):
            raise ValueError("invalid stack")
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("invalid limit")
        terms = set(words(query)) - STOP_WORDS
        if not terms:
            return []
        matches = []
        for e in self.entries.values():
            if stack is not None and e["stack"].casefold() != stack.casefold():
                continue
            fields = ((words(e["id"] + " " + e["name"]), 4),
                      (words(" ".join(e["tags"])), 3), (words(e["description"]), 1))
            score = sum(max((weight * word_match(term, token)
                             for tokens, weight in fields for token in tokens), default=0)
                        for term in terms)
            if score:
                matches.append((score, e))
        matches.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        return [dict(e, score=s) for s, e in matches[:limit]]

    def search_compatible(self, query, *, stack, required=(), limit=10):
        """Explain compatibility for matching local components, including unsupported ones."""
        if not isinstance(stack, str) or not 0 < len(stack) <= 100:
            raise ValueError("invalid stack")
        if not isinstance(required, (list, tuple)) or len(required) > 50 or any(
                not isinstance(f, str) or not 0 < len(f) <= 100 for f in required):
            raise ValueError("invalid required features")
        target = stack.casefold()
        needs = {f.casefold() for f in required}
        matches = self.search(query, limit=50)
        results = []
        for entry in matches:
            features = {f.casefold() for f in entry["features"]}
            missing = sorted(needs - features)
            reasons = []
            if entry["stack"].casefold() != target:
                reasons.append(f"Stack {target} is unsupported")
            if missing:
                reasons.append("Missing features: " + ", ".join(missing))
            tokens = set(words(entry["id"] + " " + entry["name"] + " " +
                               entry["description"] + " " + " ".join(entry["tags"])))
            results.append(dict(entry, compatible=not reasons, reasons=reasons,
                                matched_terms=sorted((set(words(query)) - STOP_WORDS) & tokens)))
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("invalid limit")
        return sorted(results, key=lambda e: (-e["score"], not e["compatible"], e["id"]))[:limit]

    def get(self, id):
        if not isinstance(id, str) or id not in self.entries:
            raise ValueError("unknown component")
        e = self.entries[id]
        path = (self.root / e["path"]).resolve(strict=True)
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("source outside root or not a file")
        with path.open("rb") as f:
            raw = f.read(MAX_SOURCE + 1)
        if len(raw) > MAX_SOURCE:
            raise ValueError("source too large")
        if hashlib.sha256(raw).hexdigest() != e["sha256"]:
            raise ValueError("source hash mismatch")
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("source must be UTF-8") from exc
        return dict(e, content=content)

    def plan(self, id, target, existing_paths=None):
        target = relative_path(target)
        if existing_paths is None:
            existing_paths = []
        if not isinstance(existing_paths, list) or len(existing_paths) > 2000:
            raise ValueError("invalid existing paths")
        existing = {relative_path(p).casefold() for p in existing_paths}
        e = self.get(id)
        e.pop("content")
        return {"component": e, "target": target, "conflict": target.casefold() in existing,
                "conflict_scope": "supplied paths only", "writes": False}
