"""Shared read-only validation and repeated identity checks for PR observations."""
from check_observation import number, sha
from task_snapshot import REPO


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_scope(scope):
    require(isinstance(scope, dict) and set(scope) ==
            {"repository", "repository_id", "pr_number", "pr_head", "base_sha", "target_sha"},
            "PR_CHECK_SCOPE")
    repo = scope["repository"]
    require(isinstance(repo, str) and REPO.fullmatch(repo) and
            all(part not in (".", "..") for part in repo.split("/")) and
            number(scope["repository_id"]) and number(scope["pr_number"]) and
            all(sha(scope[k]) for k in ("pr_head", "base_sha", "target_sha")), "PR_CHECK_SCOPE")


def observe_pr(get, scope):
    root = "/repos/" + scope["repository"]
    info = get(root)
    require(info["id"] == scope["repository_id"] and
            isinstance(info["full_name"], str) and
            info["full_name"].casefold() == scope["repository"].casefold(), "PR_CHECK_REPOSITORY")
    pr = get(root + "/pulls/" + str(scope["pr_number"]))
    require(pr["number"] == scope["pr_number"] and pr["state"] == "open" and
            pr["merged"] is False and pr["base"]["repo"]["id"] == scope["repository_id"] and
            pr["head"]["sha"] == scope["pr_head"] and pr["base"]["sha"] == scope["base_sha"],
            "PR_CHECK_PR_DRIFT")
    if scope["target_sha"] == scope["pr_head"]:
        relation = "HEAD"
    else:
        require(pr["mergeable"] is True and pr["merge_commit_sha"] == scope["target_sha"],
                "PR_CHECK_TARGET")
        relation = "TEST_MERGE"
    return relation, pr.get("merge_commit_sha")
