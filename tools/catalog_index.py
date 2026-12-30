#!/usr/bin/env python3
"""Read-only catalog verification and exact-pin resolution. Never installs skills."""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import time

from catalog_http_frame import split_response
from catalog_http_diagnostics import classify

REPO = "TalonSQU/TESSERA"
# Old immutable catalogs are verified as historical data, not used as API destinations.
LEGACY_REPO = "Sashido01/TESSERA"
LAST_LEGACY_CATALOG = (0, 1, 0)
# Immutable repository ID, independently checked through the GitHub repository API.
REPO_ID = "1469133234"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]?)\.(0|[1-9][0-9]{0,8})\Z")
SHA = re.compile(r"[a-f0-9]{40}\Z")
MAX_INDEX = 64 * 1024
MAX_REPLY = 4 * 1024 * 1024
MAX_REFS = 4096
MAX_SKILLS = 100
MAX_CALLS = 640
MAX_SECONDS = 120


class CatalogError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise CatalogError(code)


def gh_reported_phase(stderr):
    """Recognize fixed gh 2.106.1 error wrappers, not arbitrary failure details."""
    phases = set()
    prefixes = (
        ("could not resolve version:", "REF"),
        ("could not fetch latest release:", "REF"),
        ("could not look up repository ", "REPOSITORY"),
        ("could not fetch repository tree:", "DISCOVERY"),
        ("could not read skill directory:", "DISCOVERY"),
        ("could not list skill files:", "TREE"),
        ("could not fetch skill tree:", "TREE"),
        ("could not fetch blob:", "BLOB"),
        ("could not inject metadata:", "METADATA"),
        ("could not create directory", "FILESYSTEM"),
        ("could not write ", "FILESYSTEM"),
        ("could not resolve skill directory path:", "FILESYSTEM"),
        ("could not resolve destination path:", "FILESYSTEM"),
        ("could not scan directory:", "FILESYSTEM"),
        ("could not ensure parent directory ", "FILESYSTEM"),
        ("could not create staging directory:", "FILESYSTEM"),
        ("installer did not produce ", "FILESYSTEM"),
        ("could not ensure skill directory ", "FILESYSTEM"),
        ("could not create backup directory:", "FILESYSTEM"),
        ("could not read staged skill directory ", "FILESYSTEM"),
    )
    for line in stderr.splitlines():
        line = line.removeprefix("gh: ")
        # updateRun emits plain X/! markers under the fixture's NO_COLOR.
        # Unwrap only known outer forms from the pinned gh version.
        failed = re.fullmatch(r'X Failed to update [A-Za-z0-9][A-Za-z0-9._/-]{0,255}: (.+)', line)
        skipped = re.fullmatch(r'[X!] Skipping [A-Za-z0-9][A-Za-z0-9._/-]{0,255}: (.+)', line)
        if failed is not None:
            line = failed[1]
            if re.fullmatch(r"could not move .+ (?:aside|into place): .+", line):
                phases.add("FILESYSTEM")
                continue
        elif skipped is not None:
            line = skipped[1]
            if re.fullmatch(r"could not resolve [A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+: .+", line):
                # FetchRepository and ResolveRef share this wrapper.
                phases.add("LOOKUP")
                continue
            if line.startswith("invalid repository metadata: "):
                phases.add("METADATA")
                continue
        elif re.fullmatch(r'X Not updating [A-Za-z0-9][A-Za-z0-9._/-]{0,255}: '
                          r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+ is not the repository it was installed from\. '
                          r'To use the new repository, reinstall the skill with `gh skill install`', line):
            phases.add("REPOSITORY_IDENTITY")
            continue
        # installer.Install wraps the first failed selected skill. Never return
        # the name, path or nested error. Unrecognized wrappers stay unknown.
        nested = re.fullmatch(r'failed to install skill "[^"\r\n]{1,256}": (.*)', line)
        if nested is not None:
            line = nested[1]
        # Pinned gh 2.106.1 wraps tag lookup and annotated-tag dereference
        # differently. These are reported phases, not HTTP status evidence.
        if re.fullmatch(r'could not resolve version: tag "[A-Za-z0-9._/-]{1,256}" not found in [A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+: .+', line):
            phases.add("REF_TAG_LOOKUP")
            continue
        if re.fullmatch(r'could not resolve version: could not dereference annotated tag "[A-Za-z0-9._/-]{1,256}": .+', line):
            phases.add("REF_TAG_DEREFERENCE")
            continue
        for prefix, phase in prefixes:
            if line.startswith(prefix):
                phases.add(phase)
                break
        else:
            # The installer wraps FetchBlob with the requested file path.
            if nested is not None and line.startswith("could not fetch ") and ": could not fetch blob:" in line:
                phases.add("BLOB")
    return next(iter(phases)) if len(phases) == 1 else None


def gh_failure_code(base, result):
    """Fixed diagnostic suffix only. CLI text is an observation, not HTTP proof.

    Never return stderr, stdout, command arguments, paths or unknown values.
    Recognize only one unambiguous reported HTTP status in bounded stderr.
    Success with missing expected output is distinct from a nonzero exit.
    """
    require(isinstance(base, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,60}", base),
            "CATALOG_DIAGNOSTIC_CODE")
    if result.returncode == 0:
        return base + "_EXPECTED_OUTPUT"
    stderr = result.stderr
    if isinstance(stderr, bytes) and len(stderr) <= 65536:
        stderr = stderr.decode("ascii", errors="replace")
    if isinstance(stderr, str) and len(stderr) <= 65536:
        matches = re.findall(r"\(HTTP ([45][0-9]{2})\)|(?m:^\s*(?:gh: )?HTTP ([45][0-9]{2}):)", stderr)
        # The pinned gh blob reader can wrap the REST client error inside
        # the installer line. Go also reports unexpected HTTP status directly.
        nested = re.findall(
            r'(?m)^\s*(?:gh: )?failed to install skill "[^"\r\n]{1,256}": '
            r'could not fetch [^:\r\n]{1,512}: could not fetch blob: '
            r'(?:HTTP ([45][0-9]{2}):|unexpected HTTP ([45][0-9]{2})(?: |$))', stderr)
        codes = {first or second for first, second in matches + nested}
        if len(codes) == 1:
            return base + "_HTTP_REPORTED_" + codes.pop()
        if not codes:
            phase = gh_reported_phase(stderr)
            if phase is not None:
                return base + "_PHASE_REPORTED_" + phase
    return base + "_UNCLASSIFIED"


def unique_pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "CATALOG_DUPLICATE_KEY")
        result[key] = value
    return result


def decode(raw, limit):
    require(type(raw) is bytes and 0 < len(raw) <= limit, "CATALOG_SIZE")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)


def version(value):
    require(isinstance(value, str) and VERSION.fullmatch(value), "CATALOG_VERSION")
    return tuple(map(int, value.split(".")))


def release_info(get, requested):
    """Observe GitHub Release metadata, not asset digest or attestation."""
    if requested is not None:
        version(requested)
    endpoint = "releases/latest" if requested is None else "releases/tags/v" + requested
    obj = get(endpoint)
    require(isinstance(obj, dict) and type(obj.get("id")) is int and obj["id"] > 0
            and obj.get("draft") is False and obj.get("prerelease") is False
            and obj.get("immutable") is True
            and isinstance(obj.get("tag_name"), str) and obj["tag_name"].startswith("v")
            and isinstance(obj.get("published_at"), str)
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                             obj["published_at"]), "CLI_RELEASE_METADATA")
    tag = obj["tag_name"]
    version(tag[1:])
    require(requested is None or tag == "v" + requested, "CLI_RELEASE_TAG")
    return {"id": obj["id"], "tag": tag, "published_at": obj["published_at"]}


def oid(value):
    require(isinstance(value, str) and SHA.fullmatch(value), "CATALOG_OID")
    return value


def parse_index(raw, *, catalog_version=None):
    obj = decode(raw, MAX_INDEX)
    allowed_repos = {REPO}
    if catalog_version is not None and version(catalog_version) <= LAST_LEGACY_CATALOG:
        allowed_repos.add(LEGACY_REPO)
    require(isinstance(obj, dict) and set(obj) == {"schema_version", "repository", "skills"}
            and type(obj["schema_version"]) is int and obj["schema_version"] == 1
            and isinstance(obj["repository"], str)
            and obj["repository"] in allowed_repos, "CATALOG_SCHEMA")
    rows = obj["skills"]
    require(isinstance(rows, list) and 0 < len(rows) <= MAX_SKILLS, "CATALOG_SKILLS")
    names = []
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"id", "path", "version", "ref"},
                "CATALOG_ENTRY")
        name = row["id"]
        require(isinstance(name, str) and len(name) <= 64 and NAME.fullmatch(name), "CATALOG_NAME")
        version(row["version"])
        require(row["path"] == "skills/" + name
                and row["ref"] == "refs/tags/" + name + "/v" + row["version"], "CATALOG_PIN")
        names.append(name)
    require(names == sorted(set(names)), "CATALOG_ORDER_OR_DUPLICATE")
    return rows


def check_source(root):
    root = pathlib.Path(root)
    rows = parse_index((root / "CATALOG.json").read_bytes())
    version((root / "VERSION").read_text(encoding="utf-8").strip())
    directory = root / "skills"
    require(directory.is_dir() and not directory.is_symlink(), "CATALOG_SOURCE")
    actual = []
    for child in directory.iterdir():
        require(child.is_dir() and not child.is_symlink(), "CATALOG_SOURCE")
        actual.append(child.name)
    require(sorted(actual) == [r["id"] for r in rows], "CATALOG_SKILL_SET")
    for row in rows:
        folder = root / row["path"]
        version_file = folder / "VERSION"
        require(version_file.is_file() and not version_file.is_symlink()
                and (folder / "SKILL.md").is_file() and not (folder / "SKILL.md").is_symlink(),
                "CATALOG_SOURCE_VERSION")
        source_version = version(version_file.read_text(encoding="utf-8").strip())
        require(source_version >= version(row["version"]), "CATALOG_SOURCE_VERSION")
    return rows


SEARCH_STOP = frozenset(("и", "в", "на", "по", "для", "с", "к", "или", "the", "a", "an", "and", "for", "of", "to", "in",
                         "what", "is", "are", "when", "where", "why", "how", "does", "do", "it", "this", "that", "your", "on",
                         "как", "из", "от", "до", "при", "без", "и", "со", "за", "у", "а", "но",
                         "i", "me", "from", "with", "about", "against", "its", "my", "by",
                         "can", "could", "would", "without", "mean", "across", "проверить", "проверять"))
SEARCH_GENERIC = frozenset(("проект", "проекта", "проекте", "project", "приложение",
                            "приложения", "проверь", "подготовь", "сделай", "найди",
                            "навык", "навыки", "навыков", "skill", "skills",
                            "check", "prepare", "find", "create", "compare", "write", "explain",
                            "meaning", "word", "give", "new", "product", "recipe", "identify", "develop",
                            "безопасный", "план", "версию", "версия", "согласуй"))


def search_terms(value):
    aliases = {"исследуй": "исследование", "первоисточники": "источники",
               "первоисточников": "источников", "ветки": "ветками"}
    return tuple(dict.fromkeys(aliases.get(t, t) for t in
                               re.findall(r"[^\W_]+", value.casefold().replace("ё", "е"))
                               if t not in SEARCH_STOP))


def positive_search_query(query):
    """Exclude explicitly negated, semicolon-separated search clauses."""
    clauses = [part.strip() for part in query.split(";") if part.strip()]
    negative = re.compile(r"^(?:do\s+not(?!\s+only\b)|don['’]t|not(?!\s+only\b)|не(?!\s+только\b))(?=\s|$)",
                          re.IGNORECASE)
    if not any(negative.match(part) for part in clauses):
        return query
    return "; ".join(part for part in clauses if not negative.match(part))


@functools.lru_cache(maxsize=16384)
def search_word_match(term, word):
    if term == word:
        return 2
    if re.fullmatch(r"photos?|photographs?", term) and re.fullmatch(r"photos?|photographs?", word):
        return 1
    # Match common English consonant-y plurals in either direction.
    for plural, singular in ((term, word), (word, term)):
        if re.fullmatch(r"[a-z]{4,}s", plural) and plural[:-1] == singular:
            return 1
        if re.fullmatch(r"[a-z]{5,}", singular) and plural == singular + "s":
            return 1
        if re.fullmatch(r"[a-z]{3,}ies", plural) and plural[:-3] + "y" == singular:
            return 1
        if re.fullmatch(r"[a-z]{3,}ate", singular) and singular[:-1] + "ion" == plural:
            return 1
        if re.fullmatch(r"[a-z]{3,}e", singular) and singular[:-1] + "ing" == plural:
            return 1
    if min(len(term), len(word)) < 4:
        return 0
    if abs(len(term) - len(word)) <= 5 and (term.startswith(word) or word.startswith(term)):
        return 1
    # Russian inflections can have different endings on both words.
    if re.fullmatch(r"[а-я]+", term) and re.fullmatch(r"[а-я]+", word):
        common = 0
        for a, b in zip(term, word):
            if a != b:
                break
            common += 1
        if common >= 4 and common * 3 >= max(len(term), len(word)) * 2:
            return 1
    return 0


def skill_description(path, name):
    """Read the catalog's simple frontmatter without executing skill scripts."""
    with path.open("rb") as stream:
        header = stream.read(65537)
    require(len(header) <= 65536 or b"\n---\n" in header.replace(b"\r\n", b"\n"),
            "CATALOG_SEARCH_HEADER")
    header = header.replace(b"\r\n", b"\n")
    require(header.startswith(b"---\n") and b"\n---\n" in header[4:], "CATALOG_SEARCH_HEADER")
    lines = header[4:header.index(b"\n---\n", 4)].decode("utf-8").splitlines()
    require("name: " + name in lines, "CATALOG_SEARCH_NAME")
    for i, line in enumerate(lines):
        if line.startswith("description:"):
            first = line.partition(":")[2].strip()
            parts = [] if first in (">", ">-", "|", "|-") else [first.strip("\"'")]
            for continuation in lines[i + 1:]:
                if not continuation.startswith((" ", "\t")):
                    break
                parts.append(continuation.strip())
            description = " ".join(parts).strip()
            require(bool(description), "CATALOG_SEARCH_DESCRIPTION")
            return description
    raise CatalogError("CATALOG_SEARCH_DESCRIPTION")


def translation_terms(root, relative):
    """Read an optional bounded English translation without following redirects."""
    path = root.absolute() / relative / "references" / "SKILL.en.md"
    require(".." not in path.parts, "CATALOG_SEARCH_TRANSLATION")

    def direct(info):
        return not (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400)

    def identity(info):
        return info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns

    for folder in reversed(path.parents):
        try:
            info = folder.lstat()
        except FileNotFoundError:
            return (), ()
        require(direct(info) and stat.S_ISDIR(info.st_mode), "CATALOG_SEARCH_TRANSLATION")
    try:
        expected = path.lstat()
    except FileNotFoundError:
        return (), ()
    require(direct(expected) and stat.S_ISREG(expected.st_mode) and expected.st_ino and expected.st_nlink == 1
            and expected.st_size <= 65536, "CATALOG_SEARCH_TRANSLATION")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        require(direct(before) and stat.S_ISREG(before.st_mode)
                and identity(before) == identity(expected), "CATALOG_SEARCH_TRANSLATION")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(65537)
        require(identity(os.fstat(fd)) == identity(before) and len(data) == before.st_size,
                "CATALOG_SEARCH_TRANSLATION")
    finally:
        os.close(fd)
    after = path.lstat()
    require(direct(after) and identity(after) == identity(expected), "CATALOG_SEARCH_TRANSLATION")
    text = data.decode("utf-8")
    # Use the title, explicit purpose and first two procedure steps as
    # primary signals. References and permission boilerplate can mention
    # unrelated tools without describing the skill's purpose.
    lines = text.splitlines()
    primary = [line for line in lines if line.startswith("# ")]
    primary.extend([line for line in lines if re.match(r"^\s*[12]\.\s", line)][:2])
    for i, line in enumerate(lines):
        if re.fullmatch(r"## (?:Goal|Purpose(?: and prerequisites)?|Principle)", line, re.IGNORECASE):
            paragraph = []
            for following in lines[i + 1:]:
                if not following.strip():
                    if paragraph:
                        break
                    continue
                if following.startswith("#"):
                    break
                paragraph.append(following)
            primary.extend(paragraph)
    if not primary:
        primary.append(text[:2000])
    intro = " ".join(primary)

    def words(value):
        value = re.sub(r"\bPRs?\b", "pull requests", value, flags=re.IGNORECASE)
        return tuple(word for word in re.findall(r"[a-z]+", value.casefold())
                     if word not in SEARCH_STOP and word not in SEARCH_GENERIC)

    return words(text), words(intro)


def search_catalog(root, query, limit=5):
    """Rank local catalog descriptions. Pins are metadata, not installation proof."""
    require(isinstance(query, str) and 0 < len(query.strip()) <= 256, "CATALOG_SEARCH_QUERY")
    require(type(limit) is int and 1 <= limit <= MAX_SKILLS, "CATALOG_SEARCH_LIMIT")
    query = positive_search_query(query)
    if not query:
        check_source(pathlib.Path(root))
        return {"schema_version": 1, "status": "LOCAL_READ_ONLY",
                "installation_authorized": False, "matches": []}
    terms = search_terms(query)
    require(bool(terms), "CATALOG_SEARCH_QUERY")
    specific = tuple(term for term in terms if term not in SEARCH_GENERIC)
    if specific:
        terms = specific
    root = pathlib.Path(root)
    rows = check_source(root)
    # Exact IDs retain their existing ranking. Mixed queries may use English
    # translations for their English terms alongside the Russian description.
    use_translation = (query.strip().casefold() not in {row["id"] for row in rows}
                       and any(re.fullmatch(r"[a-z]+", term) for term in terms))
    documents = []
    for row in rows:
        name = row["id"]
        description = skill_description(root / row["path"] / "SKILL.md", name)
        name_terms = set(search_terms(name))
        description_terms = set(search_terms(description))
        english_words, intro_words = translation_terms(root, row["path"]) if use_translation else ((), ())
        english_terms = set(english_words)
        intro_terms = set(intro_words)
        english_pairs = set(zip(english_words, english_words[1:]))
        phrase_matches = sum(pair in english_pairs for pair in zip(terms, terms[1:]))
        primary_strengths = [max((search_word_match(term, w) for w in intro_terms), default=0)
                             if re.fullmatch(r"[a-z]+", term) else 0 for term in terms]
        intro_score = sum(primary_strengths)
        strengths = []
        for term in terms:
            strengths.append((max((search_word_match(term, w) for w in name_terms), default=0),
                              max((search_word_match(term, w) for w in description_terms), default=0),
                              max((search_word_match(term, w) for w in english_terms), default=0)
                              if re.fullmatch(r"[a-z]+", term) else 0))
        documents.append((row, description, strengths, phrase_matches, intro_score,
                          sum(bool(value) for value in primary_strengths)))
    frequency = [sum(bool(any(s[i])) for _, _, s, _, _, _ in documents)
                 for i in range(len(terms))]
    matches = []
    for row, description, strengths, phrase_matches, intro_score, primary_matches in documents:
        name = row["id"]
        in_name = [t for t, (n, _, _) in zip(terms, strengths) if n]
        in_description = [t for t, (_, d, _) in zip(terms, strengths) if d]
        in_translation = [t for t, (_, _, e) in zip(terms, strengths) if e]
        matched = set(in_name) | set(in_description) | set(in_translation)
        # A single incidental word in a longer request cannot establish a
        # skill's relevance. Exact IDs and genuinely single-topic queries
        # remain available.
        if len(terms) > 1 and len(matched) < 2:
            continue
        if len(terms) >= 4 and len(matched) * 5 < len(terms) * 3:
            continue
        # Incidental references cannot establish a skill's purpose. A
        # translation-only match needs a primary signal as well as a second
        # term for a multiword query.
        if (use_translation and not in_name and not in_description
                and (not primary_matches or (len(terms) > 1 and primary_matches < 2))):
            continue
        exact = query.strip().casefold() == name
        # Favor canonical descriptions when English translations add broad context.
        score = 1_000_000 * exact + 60 * phrase_matches + 50 * intro_score + sum(
            (12 * n + (12 if use_translation else 2) * d + e) * (100 // max(1, frequency[i]))
            for i, (n, d, e) in enumerate(strengths))
        if score:
            source_version = (root / row["path"] / "VERSION").read_text(encoding="utf-8").strip()
            matches.append({"id": name, "version": row["version"], "ref": row["ref"],
                            "source_version": source_version, "description": description,
                            "score": score, "matched_terms": [t for t in terms
                                if t in in_name or t in in_description or t in in_translation]})
    matches.sort(key=lambda item: (-item["score"], item["id"]))
    return {"schema_version": 1, "status": "LOCAL_READ_ONLY",
            "installation_authorized": False, "matches": matches[:limit]}


def select_tag(refs):
    require(isinstance(refs, list) and 0 < len(refs) <= MAX_REFS, "CATALOG_REF_LIMIT")
    found = {}
    for item in refs:
        require(isinstance(item, dict) and isinstance(item.get("ref"), str), "CATALOG_REF")
        ref = item["ref"]
        if not ref.startswith("refs/tags/v"):
            continue
        name = ref[len("refs/tags/v"):]
        if not VERSION.fullmatch(name):
            continue
        key = version(name)
        require(key not in found, "CATALOG_REF_DUPLICATE")
        found[key] = name
    require(bool(found), "CATALOG_NO_TAG")
    return found[max(found)]


def selection(skills, all_skills):
    """Explicit selection; never widen a mistyped or empty request."""
    require(type(all_skills) is bool and isinstance(skills, (list, tuple))
            and len(skills) <= MAX_SKILLS, "CATALOG_SELECTION")
    require((all_skills and not skills) or (not all_skills and bool(skills)),
            "CATALOG_SELECTION")
    require(all(isinstance(name, str) and len(name) <= 64 and NAME.fullmatch(name)
                for name in skills), "CATALOG_SELECTION_NAME")
    require(len(set(skills)) == len(skills), "CATALOG_SELECTION_DUPLICATE")
    return set(skills)


class GitObservation:
    """Shared bounded, read-only Git object observation; no install authority."""

    def __init__(self, get):
        self.get = get
        self.cache = {}
        self.observed_refs = {}
        self.calls = 0

    def fresh(self, path):
        require(self.calls < MAX_CALLS, "CATALOG_CALL_LIMIT")
        self.calls += 1
        return self.get(path)

    def fetch(self, path):
        if path not in self.cache:
            self.cache[path] = self.fresh(path)
        return self.cache[path]

    def annotated(self, ref):
        info = self.fetch("git/ref/" + ref.removeprefix("refs/"))
        require(isinstance(info, dict) and info.get("ref") == ref, "CATALOG_REF_MISMATCH")
        obj = info.get("object")
        require(isinstance(obj, dict) and obj.get("type") == "tag", "CATALOG_ANNOTATED_REQUIRED")
        tag_sha = oid(obj.get("sha"))
        self.observed_refs[ref] = tag_sha
        tag = self.fetch("git/tags/" + tag_sha)
        require(isinstance(tag, dict) and tag.get("sha") == tag_sha
                and tag.get("tag") == ref.removeprefix("refs/tags/")
                and isinstance(tag.get("message"), str) and tag["message"].strip(),
                "CATALOG_TAG_MISMATCH")
        target = tag.get("object")
        require(isinstance(target, dict) and target.get("type") == "commit", "CATALOG_DIRECT_COMMIT")
        return tag_sha, oid(target.get("sha"))

    def tree(self, commit):
        info = self.fetch("git/commits/" + commit)
        require(isinstance(info, dict) and info.get("sha") == commit
                and isinstance(info.get("tree"), dict), "CATALOG_COMMIT")
        return oid(info["tree"].get("sha"))

    def entries(self, sha):
        data = self.fetch("git/trees/" + sha)
        require(isinstance(data, dict) and data.get("sha") == sha
                and data.get("truncated") is False and isinstance(data.get("tree"), list)
                and len(data["tree"]) <= 4096, "CATALOG_TREE")
        result = {}
        for row in data["tree"]:
            require(isinstance(row, dict) and isinstance(row.get("path"), str)
                    and row["path"] not in result, "CATALOG_TREE_ENTRY")
            result[row["path"]] = row
        return result

    def entry(self, rows, name, kind, mode):
        row = rows.get(name)
        require(isinstance(row, dict) and row.get("type") == kind and row.get("mode") == mode,
                "CATALOG_TREE_ENTRY")
        return oid(row.get("sha"))

    def blob(self, rows, name):
        sha = self.entry(rows, name, "blob", "100644")
        data = self.fetch("git/blobs/" + sha)
        require(isinstance(data, dict) and data.get("sha") == sha and data.get("encoding") == "base64"
                and type(data.get("size")) is int and 0 <= data["size"] <= MAX_INDEX
                and isinstance(data.get("content"), str)
                and len(data["content"]) <= MAX_INDEX * 2, "CATALOG_BLOB")
        raw = base64.b64decode(data["content"].replace("\n", ""), validate=True)
        require(len(raw) == data["size"]
                and hashlib.sha1(("blob %d\0" % len(raw)).encode("ascii") + raw).hexdigest() == sha,
                "CATALOG_BLOB_HASH")
        return raw

    def recheck(self):
        # A second live observation catches persistent ref changes; not atomic.
        for ref, tag_object in self.observed_refs.items():
            info = self.fresh("git/ref/" + ref.removeprefix("refs/"))
            require(isinstance(info, dict) and info.get("ref") == ref
                    and isinstance(info.get("object"), dict)
                    and info["object"].get("type") == "tag"
                    and info["object"].get("sha") == tag_object, "CATALOG_REF_CHANGED")


def resolve(get, requested=None, *, skills=(), all_skills=False, operation):
    """Resolve selected pins through a trusted read-only API. No fallback."""
    names = selection(skills, all_skills)
    require(operation in ("install", "update"), "CATALOG_OPERATION")
    if requested is not None:
        version(requested)
    observer = GitObservation(get)

    selected = requested if requested is not None else select_tag(observer.fetch("git/matching-refs/tags/v"))
    version(selected)
    catalog_ref = "refs/tags/v" + selected
    tag_sha, commit = observer.annotated(catalog_ref)
    root = observer.entries(observer.tree(commit))
    require(observer.blob(root, "VERSION").decode("utf-8").strip() == selected, "CATALOG_ROOT_VERSION")
    rows = parse_index(observer.blob(root, "CATALOG.json"), catalog_version=selected)
    catalog_skills = observer.entries(observer.entry(root, "skills", "tree", "040000"))
    require(set(catalog_skills) == {row["id"] for row in rows}, "CATALOG_SKILL_SET")
    for row in rows:
        observer.entry(catalog_skills, row["id"], "tree", "040000")
    require(names.issubset(catalog_skills), "CATALOG_UNKNOWN_SKILL")
    selected_rows = rows if all_skills else [row for row in rows if row["id"] in names]
    resolved = []
    for row in selected_rows:
        skill_tag, skill_commit = observer.annotated(row["ref"])
        skill_root = observer.entries(observer.tree(skill_commit))
        skill_dirs = observer.entries(observer.entry(skill_root, "skills", "tree", "040000"))
        skill_tree = observer.entry(skill_dirs, row["id"], "tree", "040000")
        require(skill_tree == observer.entry(catalog_skills, row["id"], "tree", "040000"),
                "CATALOG_SKILL_TREE_MISMATCH")
        skill_files = observer.entries(skill_tree)
        require(observer.blob(skill_files, "VERSION").decode("utf-8").strip() == row["version"],
                "CATALOG_SOURCE_VERSION")
        observer.entry(skill_files, "SKILL.md", "blob", "100644")
        resolved.append({**row, "tag_object": skill_tag, "commit": skill_commit, "tree": skill_tree})
    observer.recheck()
    if requested is None:
        require(select_tag(observer.fresh("git/matching-refs/tags/v")) == selected,
                "CATALOG_LATEST_CHANGED")
    return {"status": "RESOLVED", "repository": REPO, "catalog_ref": catalog_ref,
            "catalog_tag_object": tag_sha, "catalog_commit": commit, "skills": resolved,
            "operation": operation, "selection": "ALL" if all_skills else "EXPLICIT",
            "catalog_skill_count": len(rows), "selected_count": len(resolved),
            "unselected_count": len(rows) - len(resolved),
            "install_authorized": False, "local_state": "NOT_VERIFIED",
            "publication": "NOT_VERIFIED", "snapshot_atomic": False, "api_calls": observer.calls}


def observe_historical_pin(get, *, skill, skill_version, anchor_version, recorded_tree):
    """Observe an explicit pre-index pin; never synthesize a catalog receipt.

    The supplied historical root tag and the independent skill tag must
    point to the same commit, with matching VERSION files and recorded tree.
    No fallback from resolve(), no floating branch and no local byte proof.
    """
    selection([skill], False)
    version(skill_version)
    version(anchor_version)
    oid(recorded_tree)
    observer = GitObservation(get)
    ref = "refs/tags/" + skill + "/v" + skill_version
    anchor_ref = "refs/tags/v" + anchor_version
    anchor_tag, anchor_commit = observer.annotated(anchor_ref)
    skill_tag, commit = observer.annotated(ref)
    require(commit == anchor_commit, "HISTORY_ANCHOR_COMMIT")
    root = observer.entries(observer.tree(commit))
    require("CATALOG.json" not in root, "HISTORY_USE_CATALOG_RESOLVER")
    require(observer.blob(root, "VERSION").decode("utf-8").strip() == anchor_version,
            "HISTORY_ROOT_VERSION")
    dirs = observer.entries(observer.entry(root, "skills", "tree", "040000"))
    actual_tree = observer.entry(dirs, skill, "tree", "040000")
    require(actual_tree == recorded_tree, "HISTORY_RECORDED_TREE_MISMATCH")
    files = observer.entries(actual_tree)
    require(observer.blob(files, "VERSION").decode("utf-8").strip() == skill_version,
            "HISTORY_SKILL_VERSION")
    observer.entry(files, "SKILL.md", "blob", "100644")
    observer.recheck()
    return {"status": "HISTORICAL_PIN_OBSERVED", "repository": REPO,
            "historical_anchor": {"ref": anchor_ref, "tag_object": anchor_tag,
                                  "commit": anchor_commit},
            "skill": {"id": skill, "path": "skills/" + skill, "version": skill_version,
                      "ref": ref, "tag_object": skill_tag, "commit": commit,
                      "tree": actual_tree},
            "install_authorized": False, "apply_authorized": False,
            "repository_identity": "NOT_VERIFIED", "raw_tree_bytes": "NOT_VERIFIED",
            "local_state": "NOT_VERIFIED", "publication": "NOT_VERIFIED",
            "snapshot_atomic": False, "api_calls": observer.calls}


def verify_repository(get):
    """Observe canonical identity through the same bounded trusted transport."""
    obj = get("")
    require(isinstance(obj, dict) and type(obj.get("id")) is int
            and str(obj["id"]) == REPO_ID and obj.get("full_name") == REPO,
            "UPDATE_CANONICAL_REPOSITORY")
    return REPO_ID


def main_commit(get):
    info = get("git/ref/heads/main")
    require(isinstance(info, dict) and info.get("ref") == "refs/heads/main"
            and isinstance(info.get("object"), dict)
            and info["object"].get("type") == "commit", "FLOATING_MAIN_REF")
    return oid(info["object"].get("sha"))


def observe_floating_main(get, *, skill, skill_version, anchor_version, recorded_tree,
                          observed_ref):
    """Prove an explicit older annotated main-ancestor witness, not install time."""
    selection([skill], False)
    version(skill_version)
    version(anchor_version)
    oid(recorded_tree)
    require(observed_ref in ("main", "refs/heads/main"), "FLOATING_OBSERVED_REF")
    observer = GitObservation(get)
    verify_repository(observer.fresh)
    head = main_commit(observer.fresh)
    ref = "refs/tags/v" + anchor_version
    tag, commit = observer.annotated(ref)
    require(commit != head, "FLOATING_HISTORICAL_WITNESS_REQUIRED")
    relation = observer.fresh("compare/" + commit + "..." + head + "?per_page=1")
    require(isinstance(relation, dict) and relation.get("status") == "ahead"
            and type(relation.get("behind_by")) is int and relation["behind_by"] == 0
            and type(relation.get("ahead_by")) is int and relation["ahead_by"] > 0
            and isinstance(relation.get("base_commit"), dict)
            and relation["base_commit"].get("sha") == commit
            and isinstance(relation.get("merge_base_commit"), dict)
            and relation["merge_base_commit"].get("sha") == commit,
            "FLOATING_WITNESS_NOT_ANCESTOR")
    # Read the historical tagged tree, never the current branch tree.
    root = observer.entries(observer.tree(commit))
    require(observer.blob(root, "VERSION").decode("utf-8").strip() == anchor_version,
            "FLOATING_ROOT_VERSION")
    dirs = observer.entries(observer.entry(root, "skills", "tree", "040000"))
    actual_tree = observer.entry(dirs, skill, "tree", "040000")
    require(actual_tree == recorded_tree, "FLOATING_RECORDED_TREE_MISMATCH")
    files = observer.entries(actual_tree)
    require(observer.blob(files, "VERSION").decode("utf-8").strip() == skill_version,
            "FLOATING_SKILL_VERSION")
    observer.entry(files, "SKILL.md", "blob", "100644")
    observer.recheck()
    require(main_commit(observer.fresh) == head, "FLOATING_MAIN_CHANGED")
    verify_repository(observer.fresh)
    return {"status": "HISTORICAL_FLOATING_TREE_OBSERVED", "repository": REPO,
            "repository_id": REPO_ID, "observed_main_commit": head,
            "historical_anchor": {"ref": ref, "tag_object": tag, "commit": commit},
            "skill": {"id": skill, "path": "skills/" + skill, "version": skill_version,
                      "ref": observed_ref, "tag_object": tag, "commit": commit,
                      "tree": actual_tree}, "install_commit": "NOT_VERIFIED",
            "install_authorized": False, "apply_authorized": False,
            "raw_tree_bytes": "NOT_VERIFIED", "local_state": "NOT_VERIFIED",
            "snapshot_atomic": False, "api_calls": observer.calls}


def endpoint_category(path):
    """Fixed diagnostic labels; never emit ref names, hashes or URLs."""
    if path == "":
        return "REPOSITORY"
    for prefix, category in (("git/matching-refs/", "MATCHING_REFS"),
                             ("git/ref/", "REF"), ("git/tags/", "TAG"),
                             ("git/commits/", "COMMIT"), ("git/trees/", "TREE"),
                             ("git/blobs/", "BLOB"), ("compare/", "COMPARE"),
                             ("releases/", "RELEASE")):
        if path.startswith(prefix):
            return category
    return "UNKNOWN"


def gh_transport(executable, *, env=None, cwd=None, releases=False):
    require(executable.is_absolute() and executable.is_file(), "CATALOG_GH_PATH")
    deadline = time.monotonic() + MAX_SECONDS

    def get(path):
        require(path in ("", "git/ref/heads/main") or
                re.fullmatch(r"git/(?:matching-refs/tags/v|ref/tags/[a-z0-9./-]+|(?:tags|commits|trees|blobs)/[a-f0-9]{40})", path)
                or re.fullmatch(r"compare/[a-f0-9]{40}\.\.\.[a-f0-9]{40}\?per_page=1", path)
                or (releases is True and (path == "releases/latest" or
                    (path.startswith("releases/tags/v") and
                     VERSION.fullmatch(path.removeprefix("releases/tags/v"))))),
                "CATALOG_ENDPOINT")
        remaining = deadline - time.monotonic()
        require(remaining > 0, "CATALOG_TIMEOUT")
        try:
            run = subprocess.run([str(executable), "api", "--hostname", "github.com",
                                  "--method", "GET", "--include", "repos/" + REPO + ("/" + path if path else "")],
                                 stdin=subprocess.DEVNULL, capture_output=True,
                                 timeout=min(20, remaining), check=False, env=env, cwd=cwd)
        except subprocess.TimeoutExpired as exc:
            print("GH_TRANSPORT_DIAGNOSTIC: " + json.dumps(
                {"status": "PROCESS_TIMEOUT", "endpoint": endpoint_category(path),
                 "retry_authorized": False}, sort_keys=True), file=sys.stderr)
            raise CatalogError("CATALOG_API_FAILED_TIMEOUT") from exc
        except OSError as exc:
            raise CatalogError("CATALOG_API_FAILED_PROCESS_UNAVAILABLE") from exc
        if run.returncode != 0:
            code = gh_failure_code("CATALOG_API_FAILED", run) + "_ENDPOINT_" + endpoint_category(path)
            try:
                status, headers, _ = split_response(run.stdout, MAX_REPLY)
            except ValueError:
                raise CatalogError(code) from None
            if status in (403, 429) and gh_failure_code("CATALOG_API_FAILED", run) == f"CATALOG_API_FAILED_HTTP_REPORTED_{status}":
                diagnostic = classify(status, headers)
                code += "_LIMIT_" + diagnostic["classification"]
                # Only allowlisted values from this exact failed response.
                # Keep the existing exception code for callers.
                print("GH_HTTP_DIAGNOSTIC: " + json.dumps(
                    {"status": status, "endpoint": endpoint_category(path), **diagnostic},
                    sort_keys=True), file=sys.stderr)
            raise CatalogError(code)
        try:
            status, _, body = split_response(run.stdout, MAX_REPLY)
        except ValueError:
            raise CatalogError("CATALOG_HTTP_FRAME_INVALID") from None
        require(200 <= status < 300, "CATALOG_HTTP_STATUS_MISMATCH")
        require(time.monotonic() < deadline, "CATALOG_TIMEOUT")
        return decode(body, MAX_REPLY)
    return get


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("check")
    check.add_argument("--root", required=True, type=pathlib.Path)
    search = sub.add_parser("search", help="Search local skill names and descriptions")
    search.add_argument("query")
    search.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[1])
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--json", action="store_true", help="Emit the full JSON result")
    remote = sub.add_parser("resolve")
    remote.add_argument("--gh", required=True, type=pathlib.Path)
    remote.add_argument("--version", help="Exact catalog version, not an individual skill version")
    remote.add_argument("--operation", choices=("install", "update"), required=True)
    scope = remote.add_mutually_exclusive_group(required=True)
    scope.add_argument("--skill", action="append", default=[], help="Exact skill ID; repeat for a subset")
    scope.add_argument("--all", action="store_true", help="All skills in the selected catalog")
    history = sub.add_parser("history", help="Observe an explicit pre-index historical skill pin")
    history.add_argument("--gh", required=True, type=pathlib.Path)
    history.add_argument("--skill", required=True)
    history.add_argument("--skill-version", required=True)
    history.add_argument("--anchor-version", required=True)
    history.add_argument("--recorded-tree", required=True)
    floating = sub.add_parser("floating", help="Observe an explicit older main-ancestor witness")
    floating.add_argument("--gh", required=True, type=pathlib.Path)
    floating.add_argument("--skill", required=True)
    floating.add_argument("--skill-version", required=True)
    floating.add_argument("--anchor-version", required=True)
    floating.add_argument("--recorded-tree", required=True)
    floating.add_argument("--observed-ref", required=True, choices=("main", "refs/heads/main"))
    args = parser.parse_args()
    try:
        if args.action == "search":
            result = search_catalog(args.root, args.query, args.limit)
            if not args.json:
                for item in result["matches"]:
                    print(f'{item["id"]}  {item["version"]}  {item["description"]}')
                if not result["matches"]:
                    print("No matching skills.")
                return 0
        elif args.action == "check":
            result = {"status": "SOURCE_VERIFIED", "skills": check_source(args.root),
                      "publication": "NOT_VERIFIED", "install_authorized": False}
        elif args.action == "history":
            result = observe_historical_pin(gh_transport(args.gh), skill=args.skill,
                                            skill_version=args.skill_version,
                                            anchor_version=args.anchor_version,
                                            recorded_tree=args.recorded_tree)
        elif args.action == "floating":
            result = observe_floating_main(gh_transport(args.gh), skill=args.skill,
                                           skill_version=args.skill_version,
                                           anchor_version=args.anchor_version,
                                           recorded_tree=args.recorded_tree,
                                           observed_ref=args.observed_ref)
        else:
            result = resolve(gh_transport(args.gh), args.version, skills=args.skill,
                             all_skills=args.all, operation=args.operation)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print("BLOCKED: " + (str(exc) if isinstance(exc, CatalogError) else "CATALOG_RUNTIME"), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
