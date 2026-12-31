"""Read-only REST observation adapter; transport supplied by the caller."""
from datetime import datetime, timezone

from task_snapshot import MAX_PAGES, REPO, positive, scan
from plan_tasks import require


def collect(get, repository, repository_id, branch, clock=None):
    """get(path) must return decoded successful REST JSON or raise."""
    require(isinstance(repository, str) and REPO.fullmatch(repository)
            and all(part not in (".", "..") for part in repository.split("/"))
            and positive(repository_id), "COLLECT_REPOSITORY")
    require(isinstance(branch, str) and branch and len(branch) <= 255,
            "COLLECT_BRANCH")
    from urllib.parse import quote
    root = "/repos/" + repository
    def metadata():
        value = get(root)
        require(positive(value["id"]) and value["id"] == repository_id and
                value["full_name"].casefold() == repository.casefold(),
                "COLLECT_IDENTITY")
        return value
    def head():
        return get(root + "/branches/" + quote(branch, safe=""))["commit"]["sha"]
    def pages(kind):
        result = []
        for page in range(1, MAX_PAGES + 1):
            raw = get(root + "/" + kind + "?state=open&per_page=100&page=" + str(page))
            require(type(raw) is list and len(raw) <= 100, "COLLECT_PAGE")
            rows = []
            for item in raw:
                if kind == "issues":
                    require(isinstance(item["repository_url"], str) and
                            item["repository_url"].casefold() == ("https://api.github.com" + root).casefold(),
                            "COLLECT_ITEM_REPOSITORY")
                else:
                    require(item["base"]["repo"]["id"] == repository_id,
                            "COLLECT_ITEM_REPOSITORY")
                row = {key: item[key] for key in ("number", "id", "state", "updated_at")}
                row["repository_id"] = repository_id
                if kind == "issues":
                    row["kind"] = "pr" if "pull_request" in item else "issue"
                else:
                    row.update(head_sha=item["head"]["sha"], base_sha=item["base"]["sha"])
                rows.append(row)
            result.append({"page": page, "rows": rows})
            if not rows:
                return result
        require(False, "COLLECT_PAGE_LIMIT")
    before = metadata()
    first = head()
    issues = pages("issues")
    pulls = pages("pulls")
    last = head()
    after = metadata()
    require(before["open_issues_count"] == after["open_issues_count"], "COLLECT_COUNT_DRIFT")
    now = clock() if clock else datetime.now(timezone.utc)
    require(isinstance(now, datetime) and now.utcoffset() is not None, "COLLECT_CLOCK")
    now = now.astimezone(timezone.utc)
    result = dict(repository=before["full_name"], repository_id=repository_id,
                  head_before=first, head_after=last,
                  observed_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  open_count=after["open_issues_count"], issues=issues, pulls=pulls)
    scan(result)
    return result


def _run_gh_bounded(command, env, timeout, limit):
    """Capture at most limit+1 bytes, without buffering unbounded stdout."""
    import subprocess
    import threading
    import time
    from plan_tasks import PlanError

    started = time.monotonic()
    try:
        process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError:
        raise PlanError("COLLECT_GH_RESPONSE") from None
    output = []
    errors = []
    diagnostics = []

    def read():
        try:
            output.append(process.stdout.read(limit + 1))
        except OSError as exc:
            errors.append(exc)

    def read_diagnostic():
        try:
            diagnostics.append(process.stderr.read(4096))
        except OSError:
            pass

    diagnostic_reader = threading.Thread(target=read_diagnostic, daemon=True)
    diagnostic_reader.start()
    reader = threading.Thread(target=read, daemon=True)
    try:
        reader.start()
        reader.join(max(0, timeout - (time.monotonic() - started)))
        if reader.is_alive():
            raise PlanError("COLLECT_GH_TIMEOUT")
        if errors or not output:
            raise PlanError("COLLECT_GH_RESPONSE")
        if len(output[0]) > limit:
            raise PlanError("COLLECT_RESPONSE_SIZE")
        try:
            status = process.wait(timeout=max(0, timeout - (time.monotonic() - started)))
        except subprocess.TimeoutExpired:
            raise PlanError("COLLECT_GH_TIMEOUT") from None
        if status != 0:
            diagnostic_reader.join(timeout=1)
            raw = diagnostics[0] if diagnostics else b""
            import re
            http = re.search(rb"\(HTTP (403|429|500|502|503|504)\)", raw)
            if http:
                code = http.group(1).decode("ascii")
                if code == "403" and b"rate limit" in raw.lower():
                    raise PlanError("COLLECT_GH_RATE_LIMIT")
                raise PlanError("COLLECT_GH_HTTP_" + code)
            raise PlanError("COLLECT_GH_FAILED")
        return output[0]
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        reader.join(timeout=1)
        diagnostic_reader.join(timeout=1)
        if not diagnostic_reader.is_alive():
            process.stderr.close()
        if not reader.is_alive():
            process.stdout.close()


def make_cli_get(timeout=30, total_timeout=120):
    """Use the installed GitHub CLI and its existing authentication."""
    import json
    import os
    import shutil
    import time
    from plan_tasks import PlanError, unique_pairs

    require(type(timeout) is int and 1 <= timeout <= 120 and
            type(total_timeout) is int and 1 <= total_timeout <= 600, "COLLECT_TIMEOUT_CONFIG")
    deadline = time.monotonic() + total_timeout
    executable = shutil.which("gh")
    require(executable is not None, "COLLECT_GH_MISSING")
    env = os.environ.copy()
    env.pop("GH_DEBUG", None)
    env["GH_PROMPT_DISABLED"] = "1"
    def get(path):
        remaining = deadline - time.monotonic()
        require(remaining > 0, "COLLECT_GH_TIMEOUT")
        raw = _run_gh_bounded(
            [executable, "api", "--hostname", "github.com", "--method", "GET", path],
            env, min(timeout, remaining), 16 * 1024 * 1024)
        try:
            return json.loads(raw, object_pairs_hook=unique_pairs)
        except PlanError:
            raise
        except (ValueError, UnicodeError):
            raise PlanError("COLLECT_GH_RESPONSE") from None
    return get


def collect_cli(repository, repository_id, branch, clock=None, timeout=30, total_timeout=120):
    return collect(make_cli_get(timeout, total_timeout), repository, repository_id, branch, clock)


def main(argv=None, collector=None):
    """Emit one normalized read-only observation for task_snapshot.build."""
    import argparse
    import json
    import re
    import sys
    from plan_tasks import PlanError

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, help="Authorized OWNER/REPO")
    parser.add_argument("--repository-id", type=int, required=True, help="Expected numeric repository ID")
    parser.add_argument("--branch", required=True)
    parser.add_argument("--timeout", type=int, default=30, help="Seconds per GET")
    parser.add_argument("--total-timeout", type=int, default=120, help="Seconds for the collection")
    args = parser.parse_args(argv)
    try:
        result = (collector or collect_cli)(args.repository, args.repository_id, args.branch,
                                            timeout=args.timeout, total_timeout=args.total_timeout)
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        code = str(exc) if isinstance(exc, PlanError) and re.fullmatch(r"[A-Z0-9_]{1,80}", str(exc)) else "COLLECT_INPUT_INVALID"
        print(json.dumps({"status": "BLOCKED", "reason": code, "execution_authorized": False}),
              file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
