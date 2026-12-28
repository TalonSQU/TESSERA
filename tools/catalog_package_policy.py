"""Versioned source ZIP contract for the skill update tools."""
from __future__ import annotations

import re

from catalog_index import CatalogError, parse_index

UPDATE_FILES = frozenset({
    "CATALOG.json", "UPDATE.md", "UPDATE.en.md",
    "docs/PROFILE_UPDATE_PLAN.md", "docs/PROFILE_UPDATE_PLAN.en.md",
    "tools/catalog_index.py", "tools/profile_plan.py", "tools/skill_tree.py",
})
GH_STAGE_FILE = "tools/gh_stage.py"
HTTP_FILES = frozenset({"tools/catalog_http_frame.py", "tools/catalog_http_diagnostics.py"})
CODEX_FILES = frozenset({
    "tools/install_codex.py", "tools/integrations/codex/tessera/SKILL.md",
    "tools/integrations/codex/tessera/references/SKILL.en.md",
})
# Version-gated closure of the already tested exclusive-profile libraries.
# Historical ZIP contracts are unchanged. No CI drivers are distributed.
TRANSACTION_FILES = frozenset({
    "tools/profile_batch.py", "tools/profile_batch_apply.py",
    "tools/profile_advance.py", "tools/profile_cancel.py",
    "tools/profile_rollback.py", "tools/profile_transaction.py",
    "tools/profile_lock.py", "tools/profile_move.py",
    "tools/profile_journal.py", "tools/profile_recovery.py",
})


def update_files(version):
    v = tuple(map(int, version.split(".")))
    return (UPDATE_FILES | ({GH_STAGE_FILE} if v >= (0, 0, 98) else set())
            | ({"tools/catalog_raw.py"} if v >= (0, 0, 123) else set())
            | (TRANSACTION_FILES if v >= (0, 0, 125) else set())
            | (HTTP_FILES if v >= (0, 1, 79) else set())
            | (CODEX_FILES if v >= (0, 1, 83) else set()))


BASE_FILES = frozenset({"LICENSE", "README.md", "README.en.md", "VERSION"})
COMMERCIAL_EXAMPLE = "skills/commercial-readiness/examples/marketing_pipeline.json"
SKILL_FILE = re.compile(
    r"skills/([a-z0-9]+(?:-[a-z0-9]+)*)/"
    r"(?:SKILL\.md|README\.md|README\.en\.md|LICENSE\.txt|VERSION|"
    r"CHANGELOG\.md|CHANGELOG\.en\.md|references/[A-Za-z0-9._-]+\.md|"
    r"scripts/[A-Za-z0-9._-]+\.py)\Z"
)


def requires_update_files(version: str) -> bool:
    return tuple(map(int, version.split("."))) >= (0, 0, 97)


def allowed_member(name: str, version: str) -> bool:
    bundle = re.fullmatch(
        r"skills/design-direction/assets/ui-workbench/(?:catalog\.json|components/[a-z0-9-]+\.tsx)", name)
    return (name in BASE_FILES or name in update_files(version) or bool(SKILL_FILE.fullmatch(name))
            or (name == COMMERCIAL_EXAMPLE and tuple(map(int, version.split("."))) >= (0, 2, 32))
            or bool(bundle and tuple(map(int, version.split("."))) >= (0, 1, 85)))


def check_update_catalog(names, index_bytes, skill_versions, version):
    """Check only verified archive bytes; never execute bundled code."""
    names = set(names)
    if not update_files(version).issubset(names) or not BASE_FILES.issubset(names):
        raise CatalogError("UPDATE_FILES_MISSING")
    if any(not allowed_member(name, version) for name in names):
        raise CatalogError("UPDATE_FILE_NOT_ALLOWED")
    rows = parse_index(index_bytes, catalog_version=version)
    actual = {name.split("/")[1] for name in names if name.startswith("skills/")}
    if actual != {row["id"] for row in rows} or actual != set(skill_versions):
        raise CatalogError("UPDATE_SKILL_SET_MISMATCH")
    for row in rows:
        if (skill_versions[row["id"]] != row["version"]
                or row["path"] + "/SKILL.md" not in names):
            raise CatalogError("UPDATE_SKILL_VERSION_MISMATCH")
