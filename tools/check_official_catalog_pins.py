"""Live pinned gh acceptance; exclusive CI fixtures, never an owner profile."""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
import sys
import pathlib
import re
import shutil
import subprocess
import tempfile

from catalog_index import (CatalogError, REPO, decode, gh_transport, resolve,
                           require, oid, gh_failure_code)
from catalog_http_diagnostics import reported_cli_rate_reason
from check_official_local_install import (VERSION, InstallCheckError, fixture_env, run_command,
                                          safe_destination, tree_fingerprint)
from check_official_remote_install import git_bytes, MAX_FILES, MAX_BYTES, observe_core_quota
from check_official_skill_update import snapshot
from gh_stage import verify
import skill_quality_card as quality
from catalog_raw import prepare as prepare_raw
from profile_batch import preflight
from profile_plan import ordinary_root
from profile_update_inspect import inspect as inspect_profile
from profile_batch_apply import execute, LOGS
from profile_rollback import restore
from profile_transaction import apply as coordinated_apply, rollback as coordinated_rollback
from profile_lock import (plan as lock_plan, swap as lock_swap, rollback_one,
                          parse as lock_parse, encoded as lock_encode, NAME as LOCK_NAME)

# Published catalog snapshots. Never use floating main for a fixture install.
CURRENT = "0.0.118"
PREVIOUS = "0.0.113"
UPDATED = "microversion-release"
MISSING = "project-cleanup"
NAMES = {"microversion-release", "project-audit", "project-cleanup", "repository-workflow"}
QUALITY_CATALOG = "0.1.4"
QUALITY_CATALOG_COMMIT = "2b054955b185d1c027ac7b65096ec4091a6ebad0"
QUALITY_CATALOG_TAG = "cc45294849c7865ff54994b17355225f5cdf0180"
QUALITY_SKILL_VERSION = "0.0.13"
QUALITY_SKILL_COMMIT = "99128263d2b3d1202be6be5b4a93c49d02ea23ca"
QUALITY_SKILL_TAG = "9b13ebae325118d9380a01c9686159fc995f1b2e"
QUALITY_SKILL_TREE = "ace52b82525bf0541ed7aa5e3efd19fc61873aeb"
INSTALL_FIXTURES = frozenset({"CURRENT_CATALOG", "PREVIOUS_SKILL", "COLLISION",
                              "RELEASE_CATALOG", "QUALITY_PILOT"})


class ImmutableGitObservations:
    """Share only SHA-addressed Git responses within one trusted fixture context.

    Mutable refs always go to the transport. Consumers still validate the
    objects and recheck refs independently. This is not a second API witness.
    """

    def __init__(self):
        self.objects = {}
        self.bytes = 0
        self.hits = 0

    def wrap(self, get):
        def fetch(path):
            match = re.fullmatch(r"git/(?:tags|commits|trees|blobs)/([a-f0-9]{40})", path)
            if match is None:
                return get(path)
            if path in self.objects:
                self.hits += 1
                return copy.deepcopy(self.objects[path])
            obj = get(path)
            require(isinstance(obj, dict) and obj.get("sha") == match[1], "CATALOG_OBJECT_ID")
            size = len(json.dumps(obj, ensure_ascii=True).encode("ascii"))
            if len(self.objects) < 128 and self.bytes + size <= 16 * 1024 * 1024:
                self.objects[path] = copy.deepcopy(obj)
                self.bytes += size
            return obj
        return fetch


def duplicate_observation(result, stage_unchanged, lock_unchanged):
    """Report only bounded categories for a disposable duplicate-install check."""
    stderr = result.stderr
    if isinstance(stderr, bytes) and len(stderr) <= 65536:
        stderr = stderr.decode("ascii", errors="replace")
    reported = isinstance(stderr, str) and len(stderr) <= 65536 and "already installed" in stderr.lower()
    return {"command": ("SUCCESS" if result.returncode == 0 else
                        gh_failure_code("CATALOG_DUPLICATE", result)),
            "already_installed_reported": reported,
            "stage_unchanged": stage_unchanged, "lock_unchanged": lock_unchanged}


def reported_blob_kind(skill, path):
    """Classify a reported path without exposing it or touching the filesystem."""
    if (not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", path)
            or any(part in {".", ".."} for part in path.split("/"))):
        return "OTHER"
    prefix = f"skills/{skill}/"
    if path.startswith("skills/") and (skill not in NAMES or not path.startswith(prefix)):
        return "OTHER"
    relative = path.removeprefix(prefix)
    if relative == "SKILL.md":
        return "ENTRY"
    if relative.startswith("references/"):
        return "REFERENCE"
    if relative.startswith("scripts/"):
        return "SCRIPT"
    if not path.startswith(prefix):
        return "OTHER"
    if relative.startswith("tests/"):
        return "TEST"
    if relative in {"VERSION", "LICENSE", "LICENSE.txt", "LICENSE.md"}:
        return "METADATA"
    if relative in {"README.md", "README.en.md", "CHANGELOG.md", "CHANGELOG.en.md"}:
        return "DOCUMENTATION"
    return "OTHER"


def install_failure_context(fixture, row, result):
    """Return only fixed fixture, public skill and reported file categories."""
    require(fixture in INSTALL_FIXTURES and result.returncode != 0, "CATALOG_INSTALL_CONTEXT")
    failure = gh_failure_code("CATALOG_LIVE_INSTALL", result)
    kind = "NOT_REPORTED"
    blob_error = None
    stderr = result.stderr
    if isinstance(stderr, bytes) and len(stderr) <= 65536:
        stderr = stderr.decode("ascii", errors="replace")
    if failure.endswith("_PHASE_REPORTED_BLOB"):
        kind = "UNCLASSIFIED"
        blob_error = "UNCLASSIFIED"
        if isinstance(stderr, str) and len(stderr) <= 65536:
            kinds = set()
            for line in stderr.splitlines():
                match = re.fullmatch(r'(?:gh: )?failed to install skill "[^"\r\n]{1,256}": '
                                     r'could not fetch ([^:\r\n]{1,512}): could not fetch blob: .+', line)
                if match:
                    kinds.add(reported_blob_kind(row.get("id"), match[1]))
            if len(kinds) == 1:
                kind = kinds.pop()
            reports = re.findall(r"could not fetch [^:\r\n]{1,512}: ([^\r\n]{1,4096})(?:\r?\n|$)", stderr)
            if len(reports) == 1:
                report = reports[0]
                if report.startswith(("could not decode blob content:", "unexpected blob encoding:",
                                      "could not fetch blob: could not decode blob content:",
                                      "could not fetch blob: unexpected blob encoding:")):
                    blob_error = "DECODE_REPORTED"
                elif (report.startswith("could not fetch blob:")
                      and "could not decode blob content:" not in report
                      and "unexpected blob encoding:" not in report and re.search(
                        r"\b(?:dial tcp|lookup .{1,256}:|TLS handshake timeout|x509:|"
                        r"connection reset|connection refused|context deadline exceeded)", report)):
                    blob_error = "TRANSPORT_REPORTED"
    elif failure.endswith("_UNCLASSIFIED") and isinstance(stderr, str) and len(stderr) <= 65536:
        # FetchBlob returns encoding/decoding errors directly, without its
        # REST-error wrapper. Require the exact installer wrapper on one line.
        lines = stderr.splitlines()
        if len(lines) == 1 and re.fullmatch(
                r'(?:gh: )?failed to install skill "[^"\r\n]{1,256}": '
                r'could not fetch [^:\r\n]{1,512}: '
                r'(?:could not decode blob content:|unexpected blob encoding:) .{1,4096}', lines[0]):
            blob_error = "DECODE_REPORTED"
    context = {"fixture": fixture, "skill": row.get("id") if row.get("id") in NAMES else "OTHER",
               "failure": failure, "blob_kind": kind}
    if blob_error is not None:
        context["blob_error"] = blob_error
    if failure.endswith(("_HTTP_REPORTED_403", "_HTTP_REPORTED_429")):
        context["rate_or_access"] = reported_cli_rate_reason(stderr)
    if failure.endswith("_PHASE_REPORTED_DISCOVERY"):
        reports = set()
        if isinstance(stderr, str) and len(stderr) <= 65536:
            for line in stderr.splitlines():
                line = line.removeprefix("gh: ")
                nested = re.fullmatch(r'failed to install skill "[^"\r\n]{1,256}": (.+)', line)
                if nested:
                    line = nested[1]
                for prefix, category in (("could not fetch repository tree:", "REPOSITORY_TREE"),
                                         ("could not read skill directory:", "SKILL_DIRECTORY")):
                    if line.startswith(prefix):
                        reports.add(category)
        context["discovery_kind"] = next(iter(reports)) if len(reports) == 1 else "UNCLASSIFIED"
    return context


def encoded(resolution):
    return json.dumps(resolution, sort_keys=True).encode("utf-8")


def quality_pin(resolution):
    require(resolution["catalog_ref"] == "refs/tags/v" + QUALITY_CATALOG
            and resolution["catalog_commit"] == QUALITY_CATALOG_COMMIT
            and resolution["catalog_tag_object"] == QUALITY_CATALOG_TAG
            and resolution["selection"] == "EXPLICIT"
            and len(resolution["skills"]) == 1, "QUALITY_PILOT_CATALOG")
    row = resolution["skills"][0]
    require(row == {"id": UPDATED, "path": "skills/" + UPDATED,
                    "version": QUALITY_SKILL_VERSION,
                    "ref": "refs/tags/" + UPDATED + "/v" + QUALITY_SKILL_VERSION,
                    "commit": QUALITY_SKILL_COMMIT, "tag_object": QUALITY_SKILL_TAG,
                    "tree": QUALITY_SKILL_TREE}, "QUALITY_PILOT_PIN")
    return row


def quality_report(resolution, context, observed_at, proof):
    """Record narrowly scoped checks after successful live verification.

    The output is a reproducible register, not authenticated evidence or a
    general skill-quality verdict. Only this caller's two check scopes exist.
    """
    row = quality_pin(resolution)
    require(proof.get("status") == "GH_STAGE_MATCHES_SUPPLIED_RAW_TREE"
            and len(proof.get("skills", [])) == 1, "QUALITY_PILOT_PROOF")
    checked = proof["skills"][0]
    require(all(checked.get(key) == row[key] for key in
                ("id", "version", "ref", "tree", "commit", "tag_object"))
            and all(isinstance(checked.get(key), str)
                    and re.fullmatch(r"[a-f0-9]{64}", checked[key])
                    for key in ("raw_sha256", "stage_sha256")), "QUALITY_PILOT_PROOF")
    require(context.get("platform") in ("win32", "linux")
            and context.get("scope") == "DISPOSABLE_GH_INSTALL"
            and context.get("gh_version") == VERSION
            and bool(re.fullmatch(r"[a-f0-9]{40}", context.get("check_commit", "")))
            and bool(re.fullmatch(r"[0-9]+", context.get("run_id", "")))
            and bool(re.fullmatch(r"[0-9]+", context.get("run_attempt", ""))),
            "QUALITY_PILOT_CONTEXT")
    digest = hashlib.sha256(quality.canonical(context)).hexdigest()
    kwargs = dict(skill=UPDATED, skill_version=QUALITY_SKILL_VERSION,
                  catalog_version=QUALITY_CATALOG, context_sha256=digest)
    description = quality.describe(resolution, **kwargs)
    snapshot = {"id": description["snapshot_id"],
                "fingerprint": description["snapshot_fingerprint"], "as_of": observed_at}
    source = ("GitHub Actions run " + context["run_id"] + " attempt " +
              context["run_attempt"] + " checkout " + context["check_commit"])
    criteria = description["criteria_template"]
    records = []
    for name, limitations in (
        ("integrity", ["Exact Git tree, API raw bytes and gh stage parity; permitted gh frontmatter transformation.",
                       "Not signed provenance or proof of arbitrary future source authenticity."]),
        ("installation", ["Fresh gh install, listing and lockfile on disposable "
                          + context["platform"] + " CI only.",
                          "Not owner profile, AI-client discovery, activation or execution."]),
    ):
        eid = "pilot-" + name
        scope = "quality." + name
        records.append({"id": eid, "snapshot_id": snapshot["id"],
                        "fingerprint": snapshot["fingerprint"], "scope": scope,
                        "kind": "CHECK", "result": "PASS", "source": source,
                        "observed_at": observed_at, "limitations": limitations})
        next(item for item in criteria if item["id"] == name)["evidence_ids"].append(eid)
    register = {"schema_version": 1, "snapshot": snapshot, "criteria": criteria,
                "evidence": records}
    card = quality.card(resolution, register, **kwargs)
    require(card["counts"] == {"NOT_VERIFIED": len(quality.DIMENSIONS) - 2,
                               "PASS_RECORDED": 2}
            and card["readiness"] == "NOT_VERIFIED" and not card["install_authorized"],
            "QUALITY_PILOT_CARD")
    return {"context": context, "resolution": resolution, "register": register,
            "stage_proof": checked, "card": card}


def export_raw(repo, env, root, resolution):
    """Export bounded regular tracked blobs from the exact resolved skill trees."""
    root.mkdir()
    for row in resolution["skills"]:
        tree = oid(row["tree"])
        require(git_bytes(repo, env, "rev-parse", row["commit"] + ":" + row["path"])
                .decode("ascii").strip() == tree, "CATALOG_LIVE_GIT_TREE")
        records = git_bytes(repo, env, "ls-tree", "-r", "-z", tree).split(b"\0")
        target = root / row["id"]
        target.mkdir()
        names = set()
        total = 0
        for record in filter(None, records):
            meta, name_bytes = record.split(b"\t", 1)
            mode, kind, sha = meta.decode("ascii").split()
            name = name_bytes.decode("utf-8")
            path = pathlib.PurePosixPath(name)
            require(mode == "100644" and kind == "blob" and name not in names
                    and not path.is_absolute() and path.as_posix() == name
                    and name != "." and ".." not in path.parts and "\\" not in name
                    and len(names) < MAX_FILES, "CATALOG_LIVE_RAW_ENTRY")
            names.add(name)
            size = int(git_bytes(repo, env, "cat-file", "-s", oid(sha)))
            total += size
            require(0 <= size <= MAX_BYTES and total <= MAX_BYTES,
                    "CATALOG_LIVE_RAW_LIMIT")
            data = git_bytes(repo, env, "cat-file", "blob", sha)
            require(len(data) == size, "CATALOG_LIVE_RAW_SIZE")
            dest = target / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
        require({"SKILL.md", "VERSION"} <= names, "CATALOG_LIVE_RAW_REQUIRED")


def verify_lock(path, resolution):
    """Validate actual gh lockfile source, independent pin and tree metadata."""
    require(path.is_file() and not path.is_symlink()
            and 0 < path.stat().st_size <= 128 * 1024, "CATALOG_LIVE_LOCK_FILE")
    data = decode(path.read_bytes(), 128 * 1024)
    require(isinstance(data, dict) and data.get("version") == 3
            and isinstance(data.get("skills"), dict), "CATALOG_LIVE_LOCK_FORMAT")
    rows = {r["id"]: r for r in resolution["skills"]}
    require(set(data["skills"]) == set(rows), "CATALOG_LIVE_LOCK_SET")
    for name, row in rows.items():
        entry = data["skills"][name]
        expected = {"source": REPO, "sourceType": "github",
                    "sourceUrl": "https://github.com/" + REPO + ".git",
                    "skillPath": row["path"] + "/SKILL.md",
                    "skillFolderHash": row["tree"], "pinnedRef": row["ref"]}
        require(isinstance(entry, dict)
                and all(entry.get(k) == v for k, v in expected.items())
                and all(isinstance(entry.get(k), str) and entry[k]
                        for k in ("installedAt", "updatedAt")), "CATALOG_LIVE_LOCK_PIN")


def windows_runner_temp():
    # This guard scopes the test driver to the explicitly selected ephemeral
    # hosted runner. Environment labels are not a security or auth boundary.
    require(sys.platform == "win32" and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("RUNNER_OS") == "Windows"
            and bool(os.environ.get("RUNNER_TEMP")), "CATALOG_WINDOWS_RUNNER")
    return ordinary_root(pathlib.Path(os.environ["RUNNER_TEMP"]).resolve(strict=True))


def windows_fixture_env(env, home):
    # Only for isolated homes in a disposable hosted CI runner. Go's actual
    # os.UserHomeDir on Windows reads USERPROFILE, not HOME or GH_CONFIG_DIR.
    require(bool(os.environ.get("SystemRoot")), "CATALOG_WINDOWS_SYSTEM_ROOT")
    user_home = pathlib.Path(env["HOME"])
    env.update(USERPROFILE=str(user_home), SystemRoot=os.environ["SystemRoot"])
    for key, leaf in (("APPDATA", "appdata"), ("LOCALAPPDATA", "localappdata"),
                      ("TEMP", "tmp")):
        folder = home / leaf
        folder.mkdir()
        env[key] = str(folder)
    env["TMP"] = env["TEMP"]


def accept(repo, cli, token, *, windows_ci=False, observe_quota=False):
    require(bool(token.strip()), "CATALOG_LIVE_READ_TOKEN")
    require((sys.platform == "win32") == windows_ci, "CATALOG_LIVE_PLATFORM_SCOPE")
    parent = windows_runner_temp() if windows_ci else None
    repo, cli = repo.resolve(strict=True), cli.resolve(strict=True)
    before = tree_fingerprint(repo / "skills")
    with tempfile.TemporaryDirectory(prefix="tessera-live-catalog-", dir=parent) as folder:
        temp = pathlib.Path(folder).resolve()

        def isolated(label):
            home = temp / label
            home.mkdir()
            env = fixture_env(home)
            if windows_ci:
                windows_fixture_env(env, home)
            env.update(GH_TOKEN=token, GH_TELEMETRY="off",
                       GH_NO_EXTENSION_UPDATE_NOTIFIER="1")
            return home, env

        new_home, env = isolated("new-gh")
        old_home, old_env = isolated("old-gh")
        if observe_quota:
            ver = run_command(subprocess.run, [str(cli), "version"], cwd=new_home, env=env, seconds=10)
            require(ver.returncode == 0 and bool(re.match(
                r"^gh version " + re.escape(VERSION) + r" \(", ver.stdout)),
                "CATALOG_LIVE_GH_VERSION")
            observe_core_quota(cli, new_home, env, "CATALOG_PINS")
        observations = ImmutableGitObservations()
        new = resolve(observations.wrap(gh_transport(cli, env=env, cwd=new_home)), CURRENT,
                      all_skills=True, operation="update")
        old = resolve(gh_transport(cli, env=old_env, cwd=old_home), PREVIOUS,
                      skills=(UPDATED,), operation="update")
        require({row["id"] for row in new["skills"]} == NAMES
                and len(old["skills"]) == 1, "CATALOG_LIVE_SELECTION")
        raw, old_raw = temp / "raw", temp / "old-raw"
        export_raw(repo, env, raw, new)
        export_raw(repo, old_env, old_raw, old)
        # One selected real pin via GitHub GET only; compare with independent Git bytes.
        hits_before = observations.hits
        selected = resolve(observations.wrap(gh_transport(cli, env=env, cwd=new_home)), CURRENT,
                           skills=("repository-workflow",), operation="update")
        # Reuse the observed release pins for a read-only composition pilot.
        from plan_profiled_components import plan
        catalog = {"schema_version": 1, "repository": new["repository"],
                   "skills": [{key: row[key] for key in ("id", "path", "version", "ref")}
                              for row in new["skills"]]}
        component = selected["skills"][0]
        name = component["id"]
        # Host/profile declarations are synthetic; only the catalog resolution is observed.
        profiled = plan({"schema_version": 1,
                         "profile": {"schema_version": 1, "host_capabilities": ["plan", "write"],
                                     "selected": ["readonly"], "profiles": {
                                         "readonly": {"allow": ["plan"], "deny": ["write"],
                                                      "requires": ["plan"], "conflicts_with": []}}},
                         "components": {"schema_version": 1, "catalog": catalog, "resolution": selected,
                                        "contracts": {name: {"depends_on": {}, "requires": ["plan"]}},
                                        "roots": [name]}})
        require(profiled["profile"]["effective_capabilities"] == ["plan"]
                and profiled["authorization_granted"] is False, "PROFILED_COMPONENT_PILOT")
        composed = profiled["component_plan"]
        require(composed["components"][0]["commit"] == component["commit"]
                and composed["supplied_trees"][name]["tree"] == component["tree"]
                and composed["authorization_granted"] is False, "COMPONENT_RESOLUTION_PILOT")
        print("COMPONENT_RESOLUTION_PILOT " + json.dumps(
            {"skill": name, "commit": component["commit"], "tree": component["tree"],
             "resolution_sha256": composed["resolution_sha256"],
             "authorization_granted": False}, sort_keys=True))
        selected_calls = selected["api_calls"] - (observations.hits - hits_before)
        api_raw = temp / "api-raw"
        api_proof = prepare_raw(gh_transport(cli, env=env, cwd=new_home), selected, api_raw)
        require(tree_fingerprint(api_raw / "repository-workflow") ==
                tree_fingerprint(raw / "repository-workflow"), "CATALOG_LIVE_API_RAW_PARITY")

        def gh(home, env, *args):
            return run_command(subprocess.run, [str(cli), *args], cwd=home, env=env)

        def install(home, env, dest, resolution, fixture):
            ver = gh(home, env, "version")
            require(ver.returncode == 0 and bool(re.match(
                r"^gh version " + re.escape(VERSION) + r" \(", ver.stdout)),
                "CATALOG_LIVE_GH_VERSION")
            for row in resolution["skills"]:
                safe_destination(dest, row["id"])
                result = gh(home, env, "skill", "install", REPO, row["path"],
                            "--pin", row["ref"], "--dir", str(dest))
                if result.returncode != 0:
                    context = install_failure_context(fixture, row, result)
                    print("GH_INSTALL_CONTEXT: " + json.dumps(context, sort_keys=True), file=sys.stderr)
                    raise CatalogError(context["failure"])
            result = gh(home, env, "skill", "list", "--dir", str(dest),
                        "--json", "skillName,sourceURL,version,pinned,path")
            require(result.returncode == 0, "CATALOG_LIVE_LIST")
            listed = json.loads(result.stdout)
            require(isinstance(listed, list) and len(listed) == len(resolution["skills"])
                    and all(isinstance(x, dict) for x in listed), "CATALOG_LIVE_LIST")
            rows = {r["skillName"]: r for r in listed}
            require(set(rows) == {r["id"] for r in resolution["skills"]}, "CATALOG_LIVE_LIST_SET")
            for row in resolution["skills"]:
                actual = rows[row["id"]]
                require(actual.get("pinned") is True
                        and actual.get("sourceURL") == "https://github.com/" + REPO
                        and actual.get("version") == row["ref"].removeprefix("refs/tags/")
                        and actual.get("path") == str(dest / row["id"]), "CATALOG_LIVE_LIST_PIN")
            lock = pathlib.Path(env["HOME"]) / ".agents" / ".skill-lock.json"
            verify_lock(lock, resolution)
            return lock

        # The old fixture is an actual user-scope layout in a disposable HOME.
        stage = temp / "stage"
        baseline = pathlib.Path(old_env["HOME"]) / ".agents" / "skills"
        lock = install(new_home, env, stage, new, "CURRENT_CATALOG")
        old_lock = install(old_home, old_env, baseline, old, "PREVIOUS_SKILL")
        new_json, old_json = encoded(new), encoded(old)
        verify(raw, stage, new_json, require_repo_id=True)
        verify(old_raw, baseline, old_json, require_repo_id=True)
        require(verify(api_raw, stage, encoded(selected), require_repo_id=True)["skills"][0]["tree"] ==
                selected["skills"][0]["tree"], "CATALOG_LIVE_API_GH_PARITY")

        # A duplicate in the fresh installed set must not mutate bytes or lock.
        row = next(r for r in new["skills"] if r["id"] == UPDATED)
        before_duplicate, lock_bytes = tree_fingerprint(stage), lock.read_bytes()
        duplicate = gh(new_home, env, "skill", "install", REPO, row["path"],
                       "--pin", row["ref"], "--dir", str(stage))
        require(duplicate.returncode != 0 and "already installed" in duplicate.stderr.lower()
                and tree_fingerprint(stage) == before_duplicate and lock.read_bytes() == lock_bytes,
                "CATALOG_LIVE_DUPLICATE")

        # Filesystem and lockfile transaction uses independently verified copies.
        # All three homes and transaction roots are disposable and exclusive.
        profile, backup, logs = (temp / n for n in ("profile", "backup", "logs"))
        for path in (profile, backup, logs):
            path.mkdir()
        for name in sorted(NAMES - {UPDATED, MISSING}):
            shutil.copytree(stage / name, profile / name)
        shutil.copytree(baseline / UPDATED, profile / UPDATED)
        other = profile / "fixture-unselected"
        other.mkdir()
        (other / "marker").write_bytes(b"synthetic unrelated skill\n")
        # Simulate the installed set using actual gh lock entries from the pins.
        profile_home, profile_env = isolated("profile-gh")
        lock_root = pathlib.Path(profile_env["HOME"]) / ".agents"
        lock_root.mkdir()
        original_lock = lock_parse(lock.read_bytes())
        del original_lock["skills"][MISSING]
        original_lock["skills"][UPDATED] = lock_parse(old_lock.read_bytes())["skills"][UPDATED]
        original_lock["skills"]["fixture-unselected"] = {"source": "fixture/other", "pinnedRef": "fixture"}
        original_lock["dismissed"] = {"fixture-unselected": True}
        before_lock = lock_encode(original_lock)
        (lock_root / LOCK_NAME).write_bytes(before_lock)
        lock_stage, lock_backup, lock_journal = (temp / n for n in ("lock-stage", "lock-backup", "lock-journal"))
        for path in (lock_stage, lock_backup, lock_journal):
            path.mkdir()
        original = {name: snapshot(profile / name) for name in NAMES - {MISSING}}
        stage_before = {name: snapshot(stage / name) for name in NAMES}

        def plan():
            return preflight(profile, stage, raw, new_json, baseline=baseline,
                             baseline_raw=old_raw, baseline_resolution=old_json)

        marker = profile / UPDATED / ".owner-test-marker"
        marker.write_bytes(b"synthetic local edit\n")
        changed = snapshot(profile / UPDATED)
        try:
            plan()
        except CatalogError as exc:
            require(str(exc) == "BATCH_PLAN_BLOCKED", "CATALOG_LIVE_EDIT_REASON")
        else:
            raise CatalogError("CATALOG_LIVE_EDIT_ACCEPTED")
        require(snapshot(profile / UPDATED) == changed
                and not (profile / MISSING).exists()
                and not list(backup.iterdir()) and not list(logs.iterdir())
                and all(snapshot(stage / name) == data for name, data in stage_before.items()),
                "CATALOG_LIVE_EDIT_MUTATED")
        marker.unlink()
        require(snapshot(profile / UPDATED) == original[UPDATED], "CATALOG_LIVE_OLD_COPY")
        contract = plan()
        require({r["id"]: r["operation"] for r in contract["records"]} ==
                {UPDATED: "update", MISSING: "install"}
                and {r["id"] for r in contract["skipped"]} == NAMES - {UPDATED, MISSING},
                "CATALOG_LIVE_PLAN")
        for record in contract["records"]:
            for name in LOGS:
                (logs / record["id"] / name).mkdir(parents=True)
        after_lock = lock_plan(before_lock, lock.read_bytes(), old_lock.read_bytes(), contract, old_json)
        file_roots = (profile, stage, backup, logs)
        lock_roots = (lock_root, lock_stage, lock_backup, lock_journal)
        result = coordinated_apply(file_roots, lock_roots, contract, before_lock, after_lock)
        require(result["lockfile"] == "LOCK_APPLIED", "CATALOG_LIVE_COORDINATED_APPLY")
        require(set(result["completed"]) == {UPDATED, MISSING}, "CATALOG_LIVE_APPLY")
        verify(raw, profile, new_json, require_repo_id=True)
        require(lock_swap(lock_root, lock_stage, lock_backup, lock_journal,
                          before_lock, after_lock) == "LOCK_APPLIED"
                and (lock_root / LOCK_NAME).read_bytes() == after_lock
                and (lock_backup / LOCK_NAME).read_bytes() == before_lock, "CATALOG_LIVE_LOCK_APPLY")
        # Verify the resulting profile via actual gh without reinstallation.
        listed = gh(profile_home, profile_env, "skill", "list", "--dir", str(profile),
                    "--json", "skillName,sourceURL,version,pinned,path")
        require(listed.returncode == 0, "CATALOG_LIVE_PROFILE_LIST")
        observed = {r["skillName"]: r for r in json.loads(listed.stdout)}
        require(NAMES <= set(observed), "CATALOG_LIVE_PROFILE_LIST_SET")
        for row in new["skills"]:
            actual = observed[row["id"]]
            require(actual["pinned"] is True and actual["version"] == row["ref"].removeprefix("refs/tags/")
                    and actual["sourceURL"] == "https://github.com/" + REPO
                    and actual["path"] == str(profile / row["id"]),
                    "CATALOG_LIVE_PROFILE_PIN")
        require((lock_root / LOCK_NAME).read_bytes() == after_lock, "CATALOG_LIVE_PROFILE_LIST_MUTATED")
        require(snapshot(backup / UPDATED) == original[UPDATED], "CATALOG_LIVE_BACKUP")
        require(coordinated_apply(file_roots, lock_roots, contract, before_lock, after_lock) == result,
                "CATALOG_LIVE_RESUME")
        noop = temp / "noop"
        noop.mkdir()
        for name in NAMES:
            shutil.copytree(profile / name, noop / name)
        nochange = preflight(profile, noop, raw, new_json)
        require(lock_plan(after_lock, lock.read_bytes(), None, nochange, None) == after_lock,
                "CATALOG_LIVE_LOCK_NOOP")
        require(lock_swap(lock_root, lock_stage, lock_backup, lock_journal,
                          before_lock, after_lock) == "LOCK_APPLIED", "CATALOG_LIVE_LOCK_REPEAT")
        require(not nochange["records"] and len(nochange["skipped"]) == len(NAMES),
                "CATALOG_LIVE_NOOP")
        # Reverse only the updated skill; keep the newly installed skill and others.
        new_row = next(r for r in new["skills"] if r["id"] == UPDATED)
        restored_lock = rollback_one(after_lock, before_lock, UPDATED, new_row, old["skills"][0])
        reverse_stage, reverse_backup, reverse_journal = (temp / n for n in ("reverse-stage", "reverse-backup", "reverse-journal"))
        for path in (reverse_stage, reverse_backup, reverse_journal):
            path.mkdir()
        reverse_roots = (lock_root, reverse_stage, reverse_backup, reverse_journal)
        reversed_result = coordinated_rollback(file_roots, lock_roots, reverse_roots,
                                               contract, before_lock, after_lock, UPDATED,
                                               new_row, old["skills"][0])
        require(reversed_result["lockfile"] == "LOCK_APPLIED"
                and coordinated_rollback(file_roots, lock_roots, reverse_roots,
                                         contract, before_lock, after_lock, UPDATED,
                                         new_row, old["skills"][0]) == reversed_result,
                "CATALOG_LIVE_LOCK_REVERSE")
        restored = lock_parse((lock_root / LOCK_NAME).read_bytes())
        expected = lock_parse(after_lock)
        expected["skills"][UPDATED] = original_lock["skills"][UPDATED]
        require(restored == expected and restored["dismissed"] == original_lock["dismissed"]
                and (reverse_backup / LOCK_NAME).read_bytes() == after_lock,
                "CATALOG_LIVE_LOCK_RESTORED")
        verify(old_raw, profile, old_json, require_repo_id=True)
        listed = gh(profile_home, profile_env, "skill", "list", "--dir", str(profile),
                    "--json", "skillName,sourceURL,version,pinned,path")
        require(listed.returncode == 0, "CATALOG_LIVE_ROLLBACK_LIST")
        observed = {r["skillName"]: r for r in json.loads(listed.stdout)}
        for row in new["skills"]:
            wanted = old["skills"][0] if row["id"] == UPDATED else row
            actual = observed[row["id"]]
            require(actual["pinned"] is True
                    and actual["version"] == wanted["ref"].removeprefix("refs/tags/")
                    and actual["sourceURL"] == "https://github.com/" + REPO
                    and actual["path"] == str(profile / row["id"]), "CATALOG_LIVE_ROLLBACK_PIN")
        require((lock_root / LOCK_NAME).read_bytes() == restored_lock, "CATALOG_LIVE_ROLLBACK_LIST_MUTATED")
        require(snapshot(profile / UPDATED) == original[UPDATED]
                and snapshot(stage / UPDATED) == stage_before[UPDATED]
                and all(snapshot(profile / name) == stage_before[name] for name in NAMES - {UPDATED})
                and (other / "marker").read_bytes() == b"synthetic unrelated skill\n",
                "CATALOG_LIVE_ROLLBACK")
        verify_lock(lock, new)
        verify_lock(old_lock, old)

        # Reproduce name-keyed shared HOME lock collisions with real gh.
        # Run after the preceding transaction/recovery checks so their original
        # independent lock witnesses remain intact throughout those checks.
        old_row = old["skills"][0]
        require(old_row["id"] == UPDATED and old_row["tree"] != new_row["tree"]
                and old_row["ref"] != new_row["ref"], "CATALOG_COLLISION_DISTINCT_PINS")
        collision_resolution = {**new, "selection": "EXPLICIT", "skills": [new_row],
                                "selected_count": 1,
                                "unselected_count": new["catalog_skill_count"] - 1}
        collision_json = encoded(collision_resolution)
        old_root = baseline.parent
        old_lock_before = old_lock.read_bytes()
        other_lock_before = lock.read_bytes()
        old_files_before = tree_fingerprint(baseline)
        require(old_lock == old_root / LOCK_NAME
                and old_lock != lock, "CATALOG_COLLISION_HOME")
        prior = inspect_profile(old_root, collision_json)
        require(prior["decisions"][0]["lock"] == "METADATA_AGREES"
                and prior["lock_sha256"] == hashlib.sha256(old_lock_before).hexdigest(),
                "CATALOG_COLLISION_PRECONDITION")
        other_destination = temp / "same-home-other-dir"
        collision_lock = install(old_home, old_env, other_destination, collision_resolution, "COLLISION")
        require(collision_lock == old_lock
                and old_lock.read_bytes() != old_lock_before
                and lock.read_bytes() == other_lock_before,
                "CATALOG_COLLISION_LOCK_SCOPE")
        verify(raw, other_destination, collision_json, require_repo_id=True)
        verify(old_raw, baseline, old_json, require_repo_id=True)
        require(tree_fingerprint(baseline) == old_files_before,
                "CATALOG_COLLISION_OLD_BYTES_CHANGED")
        verify_lock(old_lock, collision_resolution)
        after = inspect_profile(old_root, collision_json)
        decision = after["decisions"][0]
        fields = decision["lock_diagnostics"]["fields"]
        require(decision["decision"] == "BLOCKED"
                and decision["reason"] == "UPDATE_LOCK_MISMATCH"
                and fields["source"] == fields["sourceUrl"] == "MATCH"
                and fields["skillFolderHash"] == fields["pinnedRef"] == "DIFFERS"
                and decision["lock_diagnostics"]["unknown_field_count"] == 0
                and after["lock_sha256"] == hashlib.sha256(old_lock.read_bytes()).hexdigest()
                and not after["apply_authorized"], "CATALOG_COLLISION_INSPECTOR")
        require(lock.read_bytes() == other_lock_before, "CATALOG_COLLISION_OTHER_HOME")
        # No repair: both installations and their lock stay inside the
        # disposable fixture, which is removed by TemporaryDirectory.

        # First public release: exact already-published baseline, same four
        # trees as 0.1.0. Preserve the historical transaction fixture above.
        release_home, release_env = isolated("release-gh")
        release = resolve(gh_transport(cli, env=release_env, cwd=release_home),
                          "0.0.133", all_skills=True, operation="install")
        require(release["catalog_commit"] == "5e416257c1ae477da1ea6e0b701ad577b4b4fd17"
                and {row["id"] for row in release["skills"]} == NAMES,
                "CATALOG_RELEASE_BASELINE")
        release_raw, release_stage = temp / "release-raw", temp / "release-stage"
        export_raw(repo, release_env, release_raw, release)
        release_lock = install(release_home, release_env, release_stage, release, "RELEASE_CATALOG")
        verify(release_raw, release_stage, encoded(release), require_repo_id=True)
        same_trees = (repo / "VERSION").read_text(encoding="utf-8").strip() == "0.1.0"
        if same_trees:
            for row in release["skills"]:
                require(git_bytes(repo, release_env, "rev-parse", "HEAD:" + row["path"])
                        .decode("ascii").strip() == row["tree"], "CATALOG_RELEASE_CURRENT_TREE")
        release_before = tree_fingerprint(release_stage)
        release_lock_before = release_lock.read_bytes()
        for row in release["skills"]:
            duplicate = gh(release_home, release_env, "skill", "install", REPO,
                           row["path"], "--pin", row["ref"], "--dir", str(release_stage))
            observation = duplicate_observation(
                duplicate, tree_fingerprint(release_stage) == release_before,
                release_lock.read_bytes() == release_lock_before)
            passed = (duplicate.returncode != 0 and observation["already_installed_reported"]
                      and observation["stage_unchanged"] and observation["lock_unchanged"])
            if not passed:
                print("GH_CATALOG_DUPLICATE_DIAGNOSTIC: " + json.dumps(observation, sort_keys=True))
            require(passed, "CATALOG_RELEASE_DUPLICATE")
        verify_lock(release_lock, release)

        # R02.1: live quality-card pilot at independently recorded 0.1.4.
        # No downloaded skill execution, no model invocation, no owner profile.
        quality_home, quality_env = isolated("quality-gh")
        pinned = resolve(gh_transport(cli, env=quality_env, cwd=quality_home),
                         QUALITY_CATALOG, skills=(UPDATED,), operation="install")
        row = quality_pin(pinned)
        for ref, expected_tag, expected_commit in (
            (pinned["catalog_ref"], QUALITY_CATALOG_TAG, QUALITY_CATALOG_COMMIT),
            (row["ref"], QUALITY_SKILL_TAG, QUALITY_SKILL_COMMIT),
        ):
            require(git_bytes(repo, quality_env, "rev-parse", ref).decode().strip() == expected_tag
                    and git_bytes(repo, quality_env, "cat-file", "-t", ref).strip() == b"tag"
                    and git_bytes(repo, quality_env, "rev-parse", ref + "^{commit}").decode().strip()
                    == expected_commit, "QUALITY_PILOT_GIT_TAG")
        require(git_bytes(repo, quality_env, "rev-parse",
                          QUALITY_CATALOG_COMMIT + ":" + row["path"]).decode().strip()
                == row["tree"], "QUALITY_PILOT_GIT_TREE")
        quality_raw, quality_api, quality_stage = (temp / n for n in
                                                   ("quality-raw", "quality-api", "quality-stage"))
        export_raw(repo, quality_env, quality_raw, pinned)
        prepare_raw(gh_transport(cli, env=quality_env, cwd=quality_home), pinned, quality_api)
        require(tree_fingerprint(quality_api / UPDATED) == tree_fingerprint(quality_raw / UPDATED),
                "QUALITY_PILOT_API_GIT_PARITY")
        quality_lock = install(quality_home, quality_env, quality_stage, pinned, "QUALITY_PILOT")
        proof = verify(quality_raw, quality_stage, encoded(pinned), require_repo_id=True)
        require(verify(quality_api, quality_stage, encoded(pinned),
                       require_repo_id=True)["skills"] == proof["skills"],
                "QUALITY_PILOT_API_STAGE_PARITY")
        verify_lock(quality_lock, pinned)
        context = {"platform": sys.platform, "scope": "DISPOSABLE_GH_INSTALL",
                   "gh_version": VERSION, "python_version": sys.version.split()[0],
                   "check_commit": git_bytes(repo, quality_env, "rev-parse", "HEAD").decode().strip(),
                   "run_id": os.environ.get("GITHUB_RUN_ID", ""),
                   "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
                   "scenario": "R02.1 exact Git/API/gh tree and lock",
                   "model": "NOT_USED", "client_activation": "NOT_RUN",
                   "budget": "existing Windows CI limits" if windows_ci else "existing Linux CI limits"}
        pilot = quality_report(pinned, context,
                               datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), proof)
        require(tree_fingerprint(repo / "skills") == before, "CATALOG_LIVE_SOURCE_MUTATED")

    return {"status": "PASS", "platform": sys.platform, "catalog": CURRENT, "previous_catalog": PREVIOUS,
            "catalog_commit": new["catalog_commit"], "pins": new["skills"],
            "release_baseline": "0.0.133", "release_commit": release["catalog_commit"],
            "release_pins": release["skills"], "release_fresh_install": "PASS",
            "release_duplicate_all": "PASS", "release_current_tree": "PASS" if same_trees else "NOT_APPLICABLE",
            "resolver_api_calls": new["api_calls"] + old["api_calls"],
            "raw_api_resolver_calls": selected_calls,
            "raw_api_download_calls": api_proof["download_api_calls"],
            "raw_api_git_parity": "PASS", "raw_api_gh_parity": "PASS",
            "coordinated_apply_resume_rollback": "DISPOSABLE_PASS",
            "actual_gh_install_and_listing": "PASS", "fresh_gh_lock_metadata": "PASS",
            "raw_and_stage": "PASS", "duplicate": "PASS", "local_edit_refusal": "PASS",
            "mixed_install_update_skip": "PASS", "repeat_noop": "PASS",
            "file_rollback": "PASS", "unselected_preservation": "PASS",
            "profile_lockfile_apply": "DISPOSABLE_PASS", "profile_lockfile_rollback": "DISPOSABLE_PASS",
            "shared_home_lock_collision": "DISPOSABLE_PASS",
            "shared_home_old_bytes_unchanged": "PASS",
            "shared_home_conflict_blocked": "PASS",
            "separate_home_lock_unchanged": "PASS",
            "quality_card_pilot": pilot,
            "owner_profile": "NOT_VERIFIED", "client_activation": "NOT_VERIFIED",
            "concurrent_writers": "NOT_VERIFIED", "power_loss": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=pathlib.Path, required=True)
    parser.add_argument("--cli", type=pathlib.Path, required=True)
    parser.add_argument("--windows-ci", action="store_true", required=True)
    args = parser.parse_args()
    try:
        result = accept(args.repo, args.cli, os.environ.get("GH_TOKEN", ""),
                        windows_ci=args.windows_ci,
                        observe_quota=os.environ.get("GITHUB_ACTIONS") == "true")
    except (CatalogError, InstallCheckError, OSError, UnicodeError, ValueError,
            TypeError, KeyError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, (CatalogError, InstallCheckError)) else ""
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,100}", code):
            code = "CATALOG_WINDOWS_RUNTIME"
        print("BLOCKED: " + code, file=sys.stderr)
        return 1
    print("GH_CATALOG_PINS_PASS: " + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
