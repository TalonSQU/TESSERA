"""Exercise the read-only status collector on the current same-repository PR."""
import json
import os
from pathlib import Path
import subprocess
import sys

REPOSITORY = "TalonSQU/TESSERA"
REPOSITORY_ID = 1469133234


def request_for(event, checked_sha):
    pr = event["pull_request"]
    if (event["repository"]["id"] != REPOSITORY_ID or
            event["repository"]["full_name"] != REPOSITORY or
            pr["head"]["repo"]["full_name"] != REPOSITORY or
            pr["base"]["repo"]["id"] != REPOSITORY_ID or pr["head"]["sha"] != checked_sha):
        raise ValueError("PILOT_SCOPE")
    return {"scope": {"repository": REPOSITORY, "repository_id": REPOSITORY_ID,
                      "pr_number": pr["number"], "pr_head": checked_sha,
                      "base_sha": pr["base"]["sha"], "target_sha": checked_sha},
            "expected": ["tessera-pilot-synthetic-context"]}


def main():
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        print("STATUS_PILOT_SKIPPED")
        return 0
    try:
        with Path(os.environ["GITHUB_EVENT_PATH"]).open("rb") as source:
            raw = source.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError("PILOT_EVENT_LIMIT")
        request = request_for(json.loads(raw), os.environ["CHECKED_SHA"])
        script = Path(__file__).resolve().parents[1] / "skills/repository-workflow/scripts/github_commit_status_observation.py"
        run = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(request),
                             text=True, capture_output=True, timeout=150, check=False)
        if run.returncode or len(run.stdout) > 65536:
            raise ValueError("PILOT_COLLECT")
        result = json.loads(run.stdout)
        if result["execution_authorized"] is not False or result["target_kind"] != "HEAD":
            raise ValueError("PILOT_RESULT")
        print(json.dumps({"status": "PR_STATUSES_OBSERVED", "decision": result["classification"]["decision"],
                          "policy": "SYNTHETIC", "execution_authorized": False}, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        print("STATUS_PILOT_BLOCKED", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
