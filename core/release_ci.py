#!/usr/bin/env python3
"""T09.04: read-only verification of completed GitHub Actions run evidence.

Only explicit calls query api.github.com; no shell, tokens, Git writes or job
execution. A passing CI run is not proof that an application was released.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Callable

REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
EXPECTED_WORKFLOW = ".github/workflows/validate.yml"
REQUIRED_JOBS = ("validate", "Создать аннотированный тег проверенной версии")
PARALLEL_JOBS = ("catalog_checks", "history_checks")
SOURCE_JOB = "source_secret_checks"
WINDOWS_JOB = "windows_skill_checks"
JOB_PROFILES = {
    "legacy": REQUIRED_JOBS,
    "parallel": REQUIRED_JOBS + PARALLEL_JOBS,
    "source": REQUIRED_JOBS + PARALLEL_JOBS + (SOURCE_JOB,),
    "current": REQUIRED_JOBS + PARALLEL_JOBS + (SOURCE_JOB, WINDOWS_JOB),
}
JOB_PROFILES["sharded"] = JOB_PROFILES["current"] + ("history_shard_0", "history_shard_1")
JOB_PROFILES["sharded_snapshot"] = JOB_PROFILES["sharded"] + ("history_ref_snapshot",)
JOB_PROFILES["scanner_parallel"] = JOB_PROFILES["sharded_snapshot"] + ("skillspector_checks",)
JOB_PROFILES["nvidia_parallel"] = JOB_PROFILES["scanner_parallel"] + ("integrated_nvidia_checks",)
JOB_PROFILES["four_shard_parallel"] = JOB_PROFILES["nvidia_parallel"] + ("history_shard_2", "history_shard_3")
JOB_PROFILES["windows_parallel"] = JOB_PROFILES["four_shard_parallel"] + ("windows_unit_checks",)
JOB_PROFILES["nvidia_sharded"] = tuple(
    name for name in JOB_PROFILES["windows_parallel"] if name != "integrated_nvidia_checks"
) + ("integrated_nvidia_shard_0", "integrated_nvidia_shard_1")
# Provisional boundary. Align with the first integrated VERSION before acceptance.
NVIDIA_SHARDED_PROFILE_FROM = (0, 2, 51)
STRICT_PROFILES = frozenset({"sharded", "sharded_snapshot", "scanner_parallel", "nvidia_parallel", "four_shard_parallel", "windows_parallel", "nvidia_sharded"})
# First integrated four-shard catalog version.
FOUR_SHARD_PROFILE_FROM = (0, 2, 34)
# First integrated Windows parallel catalog version.
WINDOWS_PARALLEL_PROFILE_FROM = (0, 2, 38)
# Candidate boundary. Align with the first integrated VERSION before acceptance.
SCANNER_PROFILE_FROM = (0, 2, 32)
TESSERA_REPOSITORY = "TalonSQU/TESSERA"
TESSERA_REPOSITORY_ID = 1469133234
CATALOG_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")


class CIEvidenceError(ValueError):
    """Invalid or unavailable GitHub CI evidence."""


def catalog_job_profile(version: str) -> str:
    """Select TESSERA history policy from the trusted target commit's root VERSION."""
    if not isinstance(version, str) or len(version) > 64 or not CATALOG_VERSION.fullmatch(version):
        raise CIEvidenceError("CI_CATALOG_VERSION_INVALID")
    major, minor, patch = map(int, version.split("."))
    if minor > 99:
        raise CIEvidenceError("CI_CATALOG_VERSION_INVALID")
    if (major, minor, patch) >= NVIDIA_SHARDED_PROFILE_FROM:
        return "nvidia_sharded"
    if (major, minor, patch) >= WINDOWS_PARALLEL_PROFILE_FROM:
        return "windows_parallel"
    if (major, minor, patch) >= FOUR_SHARD_PROFILE_FROM:
        return "four_shard_parallel"
    if (major, minor, patch) >= SCANNER_PROFILE_FROM:
        return "nvidia_parallel"
    if (major, minor, patch) >= (0, 2, 6):
        return "sharded_snapshot"
    if (major, minor, patch) >= (0, 1, 20):
        return "sharded"
    if (major, minor) != (0, 0) or patch >= 76:
        return "current"
    if patch >= 72:
        return "source"
    if patch >= 68:
        return "parallel"
    return "legacy"


def parameters(repository: str, run_id: int, commit_sha: str) -> None:
    if not isinstance(repository, str) or not REPOSITORY.fullmatch(repository) or ".." in repository:
        raise CIEvidenceError("CI_REPOSITORY_INVALID")
    if type(run_id) is not int or run_id < 1:
        raise CIEvidenceError("CI_RUN_ID_INVALID")
    if not isinstance(commit_sha, str) or not SHA.fullmatch(commit_sha):
        raise CIEvidenceError("CI_COMMIT_SHA_INVALID")


class NoAPIRedirect(urllib.request.HTTPRedirectHandler):
    """Never contact a redirect target when verifying public CI evidence."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CIEvidenceError("CI_API_REDIRECT_INVALID")


def get_public_json(url: str) -> dict[str, Any]:
    """Get exact public CI or Release API URLs; reject redirects before dispatch."""
    if not isinstance(url, str) or len(url) > 4096:
        raise CIEvidenceError("CI_API_URL_INVALID")
    # The publication verifier shares this transport and URL-quotes its tag.
    # Accept exactly its canonical single-namespace form, not arbitrary escapes.
    match = re.fullmatch(
        r"https://api\.github\.com/repos/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/"
        r"(?:actions/runs/[1-9][0-9]*(?:/jobs\?per_page=100)?"
        r"|releases/tags/(?:[a-z0-9]+(?:-[a-z0-9]+)*%2F)?"
        r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))",
        url,
    )
    if match is None or not REPOSITORY.fullmatch(match.group(1)) or ".." in match.group(1):
        raise CIEvidenceError("CI_API_URL_INVALID")
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "TESSERA-release-ci-inspector",
        },
        method="GET",
    )
    try:
        opener = urllib.request.build_opener(NoAPIRedirect())
        with opener.open(request, timeout=15) as response:
            if response.geturl() != url:
                raise CIEvidenceError("CI_API_REDIRECT_INVALID")
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except (OSError, urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
        raise CIEvidenceError("CI_API_UNAVAILABLE") from exc
    if len(body) > MAX_RESPONSE_BYTES:
        raise CIEvidenceError("CI_API_RESPONSE_TOO_LARGE")
    try:
        value = json.loads(body)
    except (UnicodeError, ValueError) as exc:
        raise CIEvidenceError("CI_API_JSON_INVALID") from exc
    if not isinstance(value, dict):
        raise CIEvidenceError("CI_API_RESPONSE_INVALID")
    return value


def validate_ci_evidence(
    run: dict[str, Any],
    jobs_data: dict[str, Any],
    *,
    repository: str,
    run_id: int,
    commit_sha: str,
    job_profile: str = "current",
) -> dict[str, Any]:
    """Validate a complete, exact-commit run against independently chosen policy."""
    parameters(repository, run_id, commit_sha)
    if not isinstance(job_profile, str) or job_profile not in JOB_PROFILES:
        raise CIEvidenceError("CI_JOB_PROFILE_INVALID")
    problems: list[str] = []
    if not isinstance(run, dict) or not isinstance(jobs_data, dict):
        raise CIEvidenceError("CI_DATA_INVALID")
    if run.get("id") != run_id:
        problems.append("CI_RUN_ID_MISMATCH")
    if not isinstance(run.get("repository"), dict) or run["repository"].get("full_name") != repository:
        problems.append("CI_REPOSITORY_MISMATCH")
    if run.get("head_sha") != commit_sha:
        problems.append("CI_COMMIT_MISMATCH")
    if run.get("event") != "push" or run.get("head_branch") != "main":
        problems.append("CI_WRONG_EVENT_OR_BRANCH")
    path = run.get("path")
    if not isinstance(path, str) or path.split("@", 1)[0] != EXPECTED_WORKFLOW:
        problems.append("CI_WORKFLOW_MISMATCH")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        problems.append("CI_NOT_SUCCESSFUL")
    attempt = run.get("run_attempt")
    if type(attempt) is not int or attempt < 1:
        problems.append("CI_ATTEMPT_INVALID")

    jobs = jobs_data.get("jobs")
    total = jobs_data.get("total_count")
    if not isinstance(jobs, list) or type(total) is not int or total < 0 or total != len(jobs):
        problems.append("CI_JOBS_INCOMPLETE")
        jobs = []
    if len(jobs) > 100:
        problems.append("CI_JOBS_INCOMPLETE")
        jobs = []
    # Never infer the required checks from jobs present in the API response.
    required_jobs = JOB_PROFILES[job_profile]
    known_profile = ("nvidia_sharded" if job_profile == "nvidia_sharded" else
                     "windows_parallel" if job_profile == "windows_parallel" else
                     "four_shard_parallel" if job_profile == "four_shard_parallel" else "nvidia_parallel")
    known_jobs = set(JOB_PROFILES[known_profile] if repository == TESSERA_REPOSITORY
                     or job_profile in STRICT_PROFILES else JOB_PROFILES["current"])
    if job_profile in STRICT_PROFILES and len(jobs) != len(required_jobs):
        problems.append("CI_JOBS_INCOMPLETE")
    relevant: dict[str, dict[str, Any]] = {}
    for item in jobs:
        if not isinstance(item, dict):
            problems.append("CI_JOB_INVALID")
            continue
        name = item.get("name")
        if not isinstance(name, str):
            problems.append("CI_JOB_INVALID")
            continue
        if name in known_jobs and name not in required_jobs:
            problems.append("CI_JOB_PROFILE_MISMATCH")
        if name not in required_jobs:
            continue
        if name in relevant:
            problems.append("CI_JOB_DUPLICATE")
        else:
            relevant[name] = item
    for name in required_jobs:
        item = relevant.get(name)
        if item is None:
            problems.append("CI_REQUIRED_JOB_MISSING")
        elif (
            item.get("run_id") != run_id
            or item.get("head_sha") != commit_sha
            or item.get("run_attempt") != attempt
            or item.get("status") != "completed"
            or item.get("conclusion") != "success"
        ):
            problems.append("CI_REQUIRED_JOB_NOT_SUCCESSFUL")

    return {
        "schema_version": 1,
        "repository": repository,
        "run_id": run_id,
        "expected_commit_sha": commit_sha,
        "observed_commit_sha": run.get("head_sha"),
        "run_attempt": attempt if type(attempt) is int else None,
        "job_profile": job_profile,
        "required_jobs": list(required_jobs),
        "ci_status": "PASS" if not problems else "BLOCKED",
        "release_readiness": "NOT_VERIFIED",
        "problems": list(dict.fromkeys(problems)),
    }


def verify_github_ci(
    repository: str,
    run_id: int,
    commit_sha: str,
    *,
    request_json: Callable[[str], dict[str, Any]] = get_public_json,
    job_profile: str = "current",
) -> dict[str, Any]:
    """Explicit API query, bound to the user's selected trusted owner/repo."""
    parameters(repository, run_id, commit_sha)
    if not isinstance(job_profile, str) or job_profile not in JOB_PROFILES:
        raise CIEvidenceError("CI_JOB_PROFILE_INVALID")
    if job_profile in STRICT_PROFILES and repository != TESSERA_REPOSITORY:
        raise CIEvidenceError("CI_JOB_PROFILE_INVALID")
    root = "https://api.github.com/repos/" + repository + "/actions/runs/" + str(run_id)
    try:
        run = request_json(root)
        jobs_data = request_json(root + "/jobs?per_page=100")
        after = request_json(root) if job_profile in STRICT_PROFILES else None
    except CIEvidenceError as exc:
        return {
            "schema_version": 1,
            "repository": repository,
            "run_id": run_id,
            "expected_commit_sha": commit_sha,
            "ci_status": "BLOCKED",
            "release_readiness": "NOT_VERIFIED",
            "problems": [str(exc)],
        }
    if job_profile in STRICT_PROFILES:
        expect = {"repository": repository, "repository_id": TESSERA_REPOSITORY_ID,
                  "run_id": run_id, "commit_sha": commit_sha, "branch": "main", "event": "push",
                  "pr_id": None, "pr_number": None, "base_sha": None}
        review = review_current_ci(expect, run, jobs_data, after, job_profile=job_profile)
        matched = review["status"] == "CI_EVIDENCE_MATCH"
        observed = run if type(run) is dict else {}
        attempt = observed.get("run_attempt")
        return {"schema_version": 1, "repository": repository, "run_id": run_id,
                "expected_commit_sha": commit_sha, "observed_commit_sha": observed.get("head_sha"),
                "run_attempt": attempt if type(attempt) is int else None,
                "job_profile": job_profile, "required_jobs": list(JOB_PROFILES[job_profile]),
                "ci_status": "PASS" if matched else "BLOCKED", "release_readiness": "NOT_VERIFIED",
                "problems": [] if matched else [review["reason"]], "observation_review": review}
    return validate_ci_evidence(
        run, jobs_data, repository=repository, run_id=run_id, commit_sha=commit_sha,
        job_profile=job_profile,
    )


# Exact TESSERA two-shard workflow, selected from trusted catalog VERSION.
SHARDED_JOBS = JOB_PROFILES["sharded"]
ACTIVE = frozenset({"queued", "in_progress", "waiting", "pending", "requested"})
FAILED = frozenset({"failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale", "neutral", "skipped"})


def review_current_ci(expect, before, jobs_data, after, *, job_profile="sharded"):
    """Classify supplied observations of the current sharded workflow.

    No network, merge, reservation, tag inspection or release authority.
    Caller independently selects repo/commit/run/PR and captures run/jobs/run.
    An exact repeat of projected observations does not prove atomicity.
    """
    if not isinstance(job_profile, str) or job_profile not in STRICT_PROFILES:
        raise CIEvidenceError("CI_JOB_PROFILE_INVALID")
    required_jobs = JOB_PROFILES[job_profile]

    def result(state, code, observed=0):
        return {"status": state, "reason": code, "observed_jobs": observed,
                "expected_jobs": len(required_jobs), "policy": {
                    "sharded": "SHARDED_EXPLICIT",
                    "sharded_snapshot": "SHARDED_SNAPSHOT_EXPLICIT",
                    "scanner_parallel": "SCANNER_PARALLEL_EXPLICIT",
                    "nvidia_parallel": "NVIDIA_PARALLEL_EXPLICIT",
                    "four_shard_parallel": "FOUR_SHARD_PARALLEL_EXPLICIT",
                    "windows_parallel": "WINDOWS_PARALLEL_EXPLICIT",
                    "nvidia_sharded": "NVIDIA_SHARDED_EXPLICIT",
                }[job_profile],
                "write_authorized": False, "merge_authorized": False,
                "tag_verified": False, "release_readiness": "NOT_VERIFIED",
                "snapshot_atomicity": "NOT_VERIFIED", "snapshot_freshness": "NOT_VERIFIED",
                "source_authority": "NOT_VERIFIED"}

    def positive(value):
        return type(value) is int and value > 0

    def obj(value):
        return value if type(value) is dict else {}

    def repo(value, full=True):
        row = obj(value)
        return (row.get("id"), row.get("full_name")) if full else row.get("id")

    def link(row):
        row = obj(row)
        h, b = obj(row.get("head")), obj(row.get("base"))
        return (row.get("id"), row.get("number"), h.get("ref"), h.get("sha"),
                repo(h.get("repo"), False), b.get("ref"), b.get("sha"), repo(b.get("repo"), False))

    try:
        if type(expect) is not dict or set(expect) != {"repository", "repository_id", "run_id", "commit_sha", "branch", "event", "pr_id", "pr_number", "base_sha"}:
            return result("BLOCKED", "CI_EXPECTATION_INVALID")
        name, rid, run_id, sha = (expect[k] for k in ("repository", "repository_id", "run_id", "commit_sha"))
        parameters(name, run_id, sha)
        branch, event, pr_id, pr_number, base_sha = (expect[k] for k in ("branch", "event", "pr_id", "pr_number", "base_sha"))
        if not positive(rid) or not isinstance(branch, str) or not 1 <= len(branch) <= 200:
            return result("BLOCKED", "CI_EXPECTATION_INVALID")
        if event == "push":
            if branch != "main" or any(x is not None for x in (pr_id, pr_number, base_sha)):
                return result("BLOCKED", "CI_EXPECTATION_INVALID")
        elif event == "pull_request":
            if branch == "main" or not positive(pr_id) or not positive(pr_number) or not isinstance(base_sha, str) or not SHA.fullmatch(base_sha):
                return result("BLOCKED", "CI_EXPECTATION_INVALID")
        else:
            return result("BLOCKED", "CI_EXPECTATION_INVALID")
        if type(before) is not dict or type(after) is not dict or type(jobs_data) is not dict:
            return result("BLOCKED", "CI_DATA_INVALID")
        def observation(row):
            prs = row.get("pull_requests")
            if type(prs) is not list or len(prs) > 100:
                raise CIEvidenceError("CI_PR_LINK_INVALID")
            return (row.get("id"), repo(row.get("repository")), repo(row.get("head_repository")),
                    row.get("head_sha"), row.get("head_branch"), row.get("event"), row.get("path"),
                    row.get("status"), row.get("conclusion"), row.get("run_attempt"), tuple(map(link, prs)))
        first, last = observation(before), observation(after)
        expected_identity = (run_id, (rid, name), (rid, name), sha, branch, event, EXPECTED_WORKFLOW)
        # Avoid bool/int equality accepting malformed provider identities.
        for raw, value in ((before, first), (after, last)):
            if (value[:7] != expected_identity or not positive(raw.get("id")) or
                    not positive(obj(raw.get("repository")).get("id")) or
                    not positive(obj(raw.get("head_repository")).get("id")) or not positive(raw.get("run_attempt"))):
                return result("BLOCKED", "CI_RUN_IDENTITY")
            if event == "pull_request":
                expected_link = (pr_id, pr_number, branch, sha, rid, "main", base_sha, rid)
                if value[-1] != (expected_link,):
                    return result("BLOCKED", "CI_PR_LINK_INVALID")
                item = raw["pull_requests"][0]
                if not all(positive(x) for x in (item.get("id"), item.get("number"), obj(obj(item.get("head")).get("repo")).get("id"), obj(obj(item.get("base")).get("repo")).get("id"))):
                    return result("BLOCKED", "CI_PR_LINK_INVALID")
        if first != last:
            return result("REOBSERVE", "CI_RUN_CHANGED")
        state, conclusion, attempt = first[7:10]
        if not isinstance(state, str) or (state not in ACTIVE and state != "completed"):
            return result("BLOCKED", "CI_STATUS_INVALID")
        if (state in ACTIVE and conclusion is not None) or (state == "completed" and (not isinstance(conclusion, str) or conclusion not in FAILED | {"success"})):
            return result("BLOCKED", "CI_STATUS_INVALID")
        rows, total = jobs_data.get("jobs"), jobs_data.get("total_count")
        if type(rows) is not list or type(total) is not int or total != len(rows) or not 0 <= total <= len(required_jobs):
            return result("BLOCKED", "CI_JOBS_INCOMPLETE")
        names, ids, outcomes = set(), set(), {}
        tag = REQUIRED_JOBS[1]
        for row in rows:
            if type(row) is not dict:
                return result("BLOCKED", "CI_JOB_INVALID")
            name_j, jid = row.get("name"), row.get("id")
            if not isinstance(name_j, str) or name_j not in required_jobs or name_j in names or not positive(jid) or jid in ids:
                return result("BLOCKED", "CI_JOB_SET_INVALID")
            if (not positive(row.get("run_id")) or row["run_id"] != run_id or row.get("head_sha") != sha or
                    not positive(row.get("run_attempt")) or row["run_attempt"] != attempt):
                return result("BLOCKED", "CI_JOB_IDENTITY")
            names.add(name_j); ids.add(jid)
            status, end = row.get("status"), row.get("conclusion")
            if not isinstance(status, str) or (status not in ACTIVE and status != "completed"):
                return result("BLOCKED", "CI_JOB_STATUS_INVALID")
            if (status in ACTIVE and end is not None) or (status == "completed" and (not isinstance(end, str) or end not in FAILED | {"success"})):
                return result("BLOCKED", "CI_JOB_STATUS_INVALID")
            outcomes[name_j] = (status, end)
        if state in ACTIVE:
            if any(s == "completed" and c != ("skipped" if event == "pull_request" and n == tag else "success") for n, (s,c) in outcomes.items()):
                return result("WAIT_CI", "CI_ACTIVE_WITH_UNSUCCESSFUL_JOB", total)
            return result("WAIT_CI", "CI_ACTIVE", total)
        if conclusion != "success":
            return result("CI_FAILED", "CI_RUN_UNSUCCESSFUL", total)
        if names != set(required_jobs):
            return result("BLOCKED", "CI_REQUIRED_JOB_MISSING", total)
        if any(outcomes[n] != ("completed", "skipped" if event == "pull_request" and n == tag else "success") for n in required_jobs):
            return result("BLOCKED", "CI_REQUIRED_JOB_NOT_SUCCESSFUL", total)
        if event == "push":
            # Reuse the canonical versioned main verifier. Never mutate the input.
            verified = validate_ci_evidence(before, jobs_data, repository=expect["repository"], run_id=run_id, commit_sha=sha, job_profile=job_profile)
            if verified["ci_status"] != "PASS":
                return result("BLOCKED", "CI_CORE_REJECTED", total)
        return result("CI_EVIDENCE_MATCH", "CI_EXACT_OBSERVED", total)
    except (CIEvidenceError, TypeError, ValueError, KeyError, AttributeError):
        return result("BLOCKED", "CI_INPUT_INVALID")


# Machine interface for the explicit current-workflow review. No transport,
# persisted state or merge operation is introduced here.
MAX_REVIEW_INPUT = 256 * 1024
REVIEW_EXIT_CODES = {"CI_EVIDENCE_MATCH": 0, "BLOCKED": 2, "WAIT_CI": 3,
                     "CI_FAILED": 4, "REOBSERVE": 5}


def parse_review_input(raw):
    """Decode a bounded, strict UTF-8 envelope from a trusted finite stream."""
    def pairs(items):
        value = {}
        for k, v in items:
            if k in value:
                raise CIEvidenceError("CI_REVIEW_DUPLICATE_KEY")
            value[k] = v
        return value

    def integer(value):
        if len(value.lstrip("-")) > 20:
            raise CIEvidenceError("CI_REVIEW_INTEGER_LIMIT")
        return int(value)

    def refuse_number(_):
        raise CIEvidenceError("CI_REVIEW_NUMBER_INVALID")

    if type(raw) is not bytes or not 0 < len(raw) <= MAX_REVIEW_INPUT:
        raise CIEvidenceError("CI_REVIEW_SIZE")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                       parse_int=integer, parse_float=refuse_number,
                       parse_constant=refuse_number)
    if type(value) is not dict or set(value) != {"expect", "before", "jobs", "after"}:
        raise CIEvidenceError("CI_REVIEW_ENVELOPE")
    pending = [(value, 0)]
    while pending:
        row, depth = pending.pop()
        if depth > 32:
            raise CIEvidenceError("CI_REVIEW_DEPTH")
        if type(row) is dict:
            pending.extend((v, depth + 1) for v in row.values())
        elif type(row) is list:
            pending.extend((v, depth + 1) for v in row)
    return value


def review_current_stream(raw, *, job_profile="sharded"):
    """Return a fixed diagnostic for invalid input; never echo supplied data."""
    try:
        data = parse_review_input(raw)
        output = review_current_ci(data["expect"], data["before"], data["jobs"], data["after"], job_profile=job_profile)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError, OverflowError):
        output = review_current_ci(None, None, None, None, job_profile=job_profile)
        output["reason"] = "CI_REVIEW_INPUT_INVALID"
    output["snapshot_freshness"] = "NOT_VERIFIED"
    output["source_authority"] = "NOT_VERIFIED"
    return output


def main(argv=None):
    import sys
    args = sys.argv[1:] if argv is None else argv
    profile = "sharded"
    if len(args) == 3 and args[:2] == ["review-current", "--catalog-version"]:
        try:
            profile = catalog_job_profile(args[2])
            if profile not in STRICT_PROFILES:
                raise CIEvidenceError("CI_JOB_PROFILE_INVALID")
        except CIEvidenceError:
            print("CI_REVIEW_USAGE: invalid catalog version", file=sys.stderr)
            return 2
    elif args != ["review-current"]:
        print("CI_REVIEW_USAGE: review-current [--catalog-version VERSION] (finite UTF-8 JSON on stdin)", file=sys.stderr)
        return 2
    try:
        raw = b"" if sys.stdin.isatty() else sys.stdin.buffer.read(MAX_REVIEW_INPUT + 1)
    except (OSError, ValueError):
        raw = b""
    output = review_current_stream(raw, job_profile=profile)
    print(json.dumps(output, sort_keys=True, ensure_ascii=True))
    return REVIEW_EXIT_CODES[output["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
