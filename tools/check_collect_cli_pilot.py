"""Bounded read-only Windows pilot. Policy is synthetic and cannot authorize work."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "repository-workflow" / "scripts"))
from github_observation import collect_cli
from plan_tasks import PlanError
from task_snapshot import build

REPOSITORY = "TalonSQU/TESSERA"
REPOSITORY_ID = 1469133234
BRANCH = "main"


def pilot(read=collect_cli):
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
        reason = "PILOT_OBSERVATION_BLOCKED"
        print(json.dumps({"status": "BLOCKED", "reason": reason,
                          "execution_authorized": False}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
