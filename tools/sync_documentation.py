#!/usr/bin/env python3
"""Check documentation projections and local Markdown links; optionally refresh projections."""
from __future__ import annotations

import argparse
from pathlib import Path, PurePosixPath
import subprocess
import sys

if __package__:
    from .catalog_index import parse_index
    from .check_release_inventory import relative_links
    from .check_repository_version import PROJECTION_ROW, parse, readme_projection_errors
else:
    from catalog_index import parse_index
    from check_release_inventory import relative_links
    from check_repository_version import PROJECTION_ROW, parse, readme_projection_errors

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- tessera:status:start -->"
END = "<!-- tessera:status:end -->"
READMES = ("README.md", "README.en.md")
SECURITY = ("SECURITY.md", "SECURITY.en.md")
SECURITY_START = "<!-- tessera:support:start -->"
SECURITY_END = "<!-- tessera:support:end -->"


def status_text(version: str, count: int, english: bool) -> str:
    if english:
        return f"Source version: `{version}`. Catalog skills: {count}. Source version alone does not establish publication."
    return f"Версия исходников: `{version}`. Навыков в каталоге: {count}. Версия исходников сама по себе не подтверждает публикацию."


def render_security(body: str, version: str, english: bool) -> str:
    if (body.count(SECURITY_START) != 1 or body.count(SECURITY_END) != 1
            or body.index(SECURITY_START) >= body.index(SECURITY_END)):
        raise ValueError("SECURITY_MARKERS_INVALID")
    if english:
        policy = (f"Source version: `{version}`. This does not establish a published Release or a support SLA. "
                  "Use an exact verified tag and check the Release and artifact evidence separately. "
                  "Production profile changes, automatic activation and enforcement require separate acceptance. "
                  "Unknown Git context blocks operations. See [release boundaries](docs/RELEASE_0_1_0.en.md) for historical criteria.")
    else:
        policy = (f"Версия исходников: `{version}`. Она сама по себе не подтверждает публикацию Release или SLA. "
                  "Используйте точный проверенный тег и отдельно проверяйте доказательства выпуска и артефакта. "
                  "Изменения рабочего профиля, автоактивация и принудительное исполнение требуют отдельной приёмки. "
                  "Неизвестный Git-контекст блокирует операции. См. [границы выпуска](docs/RELEASE_0_1_0.md) как исторические критерии.")
    before, remainder = body.split(SECURITY_START)
    _, after = remainder.split(SECURITY_END)
    return before + SECURITY_START + "\n" + policy + "\n" + SECURITY_END + after


def render_readme(body: str, versions: dict[str, str], version: str, english: bool) -> str:
    if body.count(START) != 1 or body.count(END) != 1 or body.index(START) >= body.index(END):
        raise ValueError("STATUS_MARKERS_INVALID")
    rows = PROJECTION_ROW.findall(body)
    if len(rows) != len(versions) or {key for key, _ in rows} != set(versions):
        raise ValueError("CATALOG_ROWS_REQUIRE_MANUAL_EDIT")
    # Preserve descriptions and links. Only replace the version in recognized rows.
    def replace_row(match):
        return match.group(0)[:match.start(2) - match.start()] + versions[match.group(1)] + match.group(0)[match.end(2) - match.start():]
    body = PROJECTION_ROW.sub(replace_row, body)
    before, remainder = body.split(START)
    _, after = remainder.split(END)
    return before + START + "\n" + status_text(version, len(versions), english) + "\n" + END + after


def repository_paths(root: Path) -> set[str]:
    result = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                            capture_output=True, check=True, timeout=30)
    return {name for name in result.stdout.decode("utf-8").split("\0") if name and (root / name).is_file()}


def inspect(root: Path, write: bool = False) -> list[str]:
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    parse(version)
    rows = parse_index((root / "CATALOG.json").read_bytes())
    versions = {row["id"]: row["version"] for row in rows}
    bodies = {name: (root / name).read_text(encoding="utf-8") for name in READMES + SECURITY}
    rendered = {name: render_readme(bodies[name], versions, version, name.endswith(".en.md")) for name in READMES}
    rendered.update({name: render_security(bodies[name], version, name.endswith(".en.md")) for name in SECURITY})
    if write:
        for name, body in rendered.items():
            if body != bodies[name]:
                (root / name).write_text(body, encoding="utf-8")
        bodies = rendered
    errors = [f"{name}: DOCUMENTATION_PROJECTION_STALE" for name in READMES + SECURITY if bodies[name] != rendered[name]]
    errors.extend(f"{item['path']}: {item['reason']}" for item in readme_projection_errors(versions, bodies))
    # Current navigation should not silently lead to an old release's documentation.
    import re
    old_navigation = re.compile(r"https://github\.com/TalonSQU/TESSERA/(?:blob|tree)/v[0-9]+\.[0-9]+\.[0-9]+/")
    for name in READMES:
        for line_no, line in enumerate(bodies[name].splitlines()[:20], 1):
            if old_navigation.search(line):
                errors.append(f"{name}:{line_no}: HISTORICAL_NAVIGATION")
    for row in rows:
        folder = root / row["path"]
        source = (folder / "VERSION").read_text(encoding="utf-8").strip()
        if parse(source) != parse(row["version"]):
            errors.append(f"{row['path']}: SOURCE_PIN_MISMATCH")
        for readme in ("README.md", "README.en.md"):
            text = (folder / readme).read_text(encoding="utf-8")
            declared = re.findall(r"\[(\d+\.\d+\.\d+)\]\(VERSION\)", text)
            if declared and declared != [source]:
                errors.append(f"{row['path']}/{readme}: SOURCE_VERSION_STALE")
        for changelog in ("CHANGELOG.md", "CHANGELOG.en.md"):
            text = (folder / changelog).read_text(encoding="utf-8")
            match = re.search(r"(?m)^##\s+([^\s]+)", text)
            if not match or match[1] != source:
                errors.append(f"{row['path']}/{changelog}: SOURCE_CHANGELOG_STALE")
    paths = repository_paths(root)
    targets = paths | {str(parent) for name in paths for parent in PurePosixPath(name).parents}
    for name in sorted(paths):
        if name.endswith(".md"):
            for missing in relative_links(name, (root / name).read_text(encoding="utf-8"), targets):
                errors.append(f"{name}: MISSING_LOCAL_LINK {missing}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--write", action="store_true", help="Refresh managed README and security projections")
    args = parser.parse_args()
    try:
        errors = inspect(args.repo.resolve(strict=True), args.write)
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError) as exc:
        print(f"DOCUMENTATION_BLOCKED: {exc}", file=sys.stderr)
        return 1
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("DOCUMENTATION: PASS (catalog projections and basic local Markdown links)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
