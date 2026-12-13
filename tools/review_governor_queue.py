"""Compose existing advisory planning and primary REST budget assessment.

No network, writes, task claims, authorization or real reservations. Each
selectable remote task must have one declared aggregate REST budget estimate;
compound multi-budget work must be split explicitly, not guessed here.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

from github_quota_admission import assess, LABEL, need
from plan_repo_resources import project
from plan_tasks import MAX_BYTES, unique_pairs


def review(data, max_active=2):
    """Replan after rejecting a quota-ineligible selection, retaining held work.

    Never reorder streams or change the source snapshot. Remove one rejected
    recommendation per pass; reuse canonical planner and quota arithmetic.
    A projected CI_FAILED retry retains its existing reservation as WAIT_OWNER.
    Rejections are monotonic within this invocation; no optimality claim.
    """
    need(type(data) is dict and set(data) == {'planning', 'estimates', 'quota'}, 'GOVERNOR_FORMAT')
    planning, estimates, quota = (data[k] for k in ('planning', 'estimates', 'quota'))
    # Validate canonical task and declared effect shape first.
    result = project(planning, max_active)
    team = planning['team']
    source = team['plan']
    rows = {r['id']: r for r in source['tasks']}
    operations = planning['operations']
    expected = {name for name, row in rows.items()
                if row['status'] in {'READY', 'CI_FAILED'} and
                operations[name][0]['kind'] != 'OFFLINE_ONLY'}
    need(type(estimates) is dict and set(estimates) == expected, 'GOVERNOR_ESTIMATE_SELECTION')
    need(type(quota) is dict and set(quota) == {'now', 'max_age', 'observations', 'outstanding',
                                              'outstanding_complete', 'unresolved_rate_failure'}, 'GOVERNOR_QUOTA')
    # All estimates, including unselected ones, must satisfy the quota schema.
    for name in sorted(expected):
        estimate = estimates[name]
        need(type(estimate) is dict and estimate.get('id') == name and LABEL.fullmatch(name), 'GOVERNOR_ESTIMATE_ID')
    assess(**quota, queue=[estimates[name] for name in sorted(expected)])
    for name in sorted(expected):
        estimate = estimates[name]
        if estimate.get('credential_class') == 'GITHUB_TOKEN':
            repositories = {item['repository_id'] for item in operations[name]}
            need(repositories == {estimate.get('scope_identity')}, 'GOVERNOR_ACTIONS_SCOPE')
    rejected = {}
    assessments = []
    while True:
        selected = [item['id'] for item in result['selection']]
        assessments = assess(**quota, queue=[estimates[name] for name in selected if name in expected])['decisions']
        refusal = next((r for r in assessments if r['decision'] != 'ESTIMATE_FITS'), None)
        if refusal is None:
            break
        name = refusal['id']
        need(name not in rejected, 'GOVERNOR_REPLAN_PROGRESS')
        rejected[name] = refusal['decision']
        # Preserve held reservations, even when their retry is ineligible.
        projected = [({**row, 'status': 'WAIT_OWNER' if row['status'] == 'CI_FAILED' else 'BACKLOG'}
                      if row['id'] in rejected else row) for row in source['tasks']]
        result = project({**planning, 'team': {**team, 'plan': {**source, 'tasks': projected}}}, max_active)
    return {**result, 'quota_deferred': rejected, 'quota_selected_estimates': assessments,
            'quota_scope_identity': 'NOT_VERIFIED', 'quota_reservation': 'NOT_ACQUIRED',
            'quota_estimates': 'DECLARED_NOT_OBSERVED_CONSUMPTION',
            'requires_fresh_observation': True, 'execution_authorized': False,
            'retry_authorized': False, 'global_admission': 'NOT_VERIFIED'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--max-active", type=int, default=2)
    args = parser.parse_args(argv)
    try:
        with args.snapshot.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        need(len(raw) <= MAX_BYTES, "GOVERNOR_SIZE")
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        result = review(data, args.max_active)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError, KeyError) as exc:
        code = str(exc)
        print(code if re.fullmatch(r"(?:GOVERNOR|QUOTA|PLAN|TEAM|REF_PLAN|WORK)_[A-Z0-9_]{1,80}", code)
              else "GOVERNOR_INPUT_INVALID", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
