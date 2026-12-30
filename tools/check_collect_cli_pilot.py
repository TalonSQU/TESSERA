"""Bounded read-only Windows pilot. Policy is synthetic and cannot authorize work."""
from pathlib import Path
import json
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "repository-workflow" / "scripts"))
from plan_tasks import PlanError, unique_pairs
from task_snapshot import build, scan

REPOSITORY = "TalonSQU/TESSERA"
REPOSITORY_ID = 1469133234
BRANCH = "main"


def read_cli_observation(repository, repository_id, branch):
    """Exercise the public CLI with bounded output in the Windows pilot."""
    script = Path(__file__).resolve().parents[1] / "skills/repository-workflow/scripts/github_observation.py"
    command = [sys.executable, "-B", str(script), "--repository", repository,
               "--repository-id", str(repository_id), "--branch", branch,
               "--timeout", "30", "--total-timeout", "120"]
    try:
        run = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                             timeout=150, check=False)
    except subprocess.TimeoutExpired:
        raise PlanError("COLLECT_CLI_TIMEOUT") from None
    except OSError:
        raise PlanError("COLLECT_CLI_SPAWN") from None
    if run.returncode:
        reason = "COLLECT_CLI_FAILED"
        if len(run.stderr) <= 4096:
            try:
                error = json.loads(run.stderr, object_pairs_hook=unique_pairs)
                code = error.get("reason") if isinstance(error, dict) else None
                if isinstance(code, str) and re.fullmatch(r"[A-Z0-9_]{1,80}", code):
                    reason = "CLI_" + code
            except (ValueError, UnicodeError):
                pass
        raise PlanError(reason)
    if len(run.stdout) > 16 * 1024 * 1024:
        raise PlanError("COLLECT_CLI_OUTPUT_LIMIT")
    try:
        observation = json.loads(run.stdout, object_pairs_hook=unique_pairs)
        scan(observation)
        return observation
    except PlanError:
        raise
    except (ValueError, UnicodeError, TypeError, KeyError):
        raise PlanError("COLLECT_CLI_OUTPUT") from None


def pilot(read=read_cli_observation):
    first = read(REPOSITORY, REPOSITORY_ID, BRANCH)
    second = read(REPOSITORY, REPOSITORY_ID, BRANCH)
    assignments = []
    for page in second["issues"]:
        for row in page["rows"]:
            number = row["number"]
            is_pr = row["kind"] == "pr"
            task = {
                "id": ("pr-" if is_pr else "issue-") + str(number),
                "stream": "pilot", "priority": "P2",
                "status": "WAIT_OWNER" if is_pr else "BACKLOG",
                "depends_on": [],
                "write_scope": ["pulls/" + str(number)] if is_pr else [],
                "resources": [], "read_only": not is_pr, "evidence": [],
            }
            assignments.append({"number": number, "kind": row["kind"], "task": task})
    result = build({"schema_version": 1, "first": first, "second": second,
                    "streams": ["pilot"], "assignments": assignments, "completed": []})
    return {"status": result["status"], "issue_count": result["issue_count"],
            "pr_count": result["pr_count"], "snapshot_sha256": result["snapshot_sha256"],
            "policy": "SYNTHETIC", "execution_authorized": False,
            "codex_activation": "NOT_VERIFIED", "atomicity": "NOT_VERIFIED"}


def main():
    try:
        result = pilot()
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        reason = (str(exc) if isinstance(exc, PlanError) and re.fullmatch(r"[A-Z0-9_]{1,80}", str(exc))
                  else "PILOT_OBSERVATION_BLOCKED")
        print(json.dumps({"status": "BLOCKED", "reason": reason,
                          "execution_authorized": False}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
