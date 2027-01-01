#!/usr/bin/env python3
"""Compare supplied local Git and GitHub observations without executing changes."""
import argparse
import json
from pathlib import Path
import re
import sys

from task_snapshot import digest, keys, positive, REPO, scan, stamp
from plan_tasks import MAX_BYTES, PlanError, require, unique_pairs

HASH = re.compile(r'[0-9a-f]{64}\Z')
LOCAL_FIELDS = ('schema_version status head head_state worktree_clean changes status_sha256 refs '
                'refs_sha256 remote_count snapshot_stable_observations content_integrity remote_state submodule_worktrees')


def local(observation):
    keys(observation, 'observed_at report')
    observed = stamp(observation['observed_at'])
    report = observation['report']
    keys(report, LOCAL_FIELDS)
    require(type(report['schema_version']) is int and report['schema_version'] == 1
            and report['status'] == 'OBSERVED' and report['snapshot_stable_observations'] is True,
            'HYBRID_LOCAL_STALE')
    state, head = report['head_state'], report['head']
    require(state in ('ATTACHED', 'DETACHED', 'UNBORN') and
            ((state == 'UNBORN' and head is None) or
             (state != 'UNBORN' and type(head) is str and re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', head))),
            'HYBRID_LOCAL_HEAD')
    changes, refs = report['changes'], report['refs']
    def counts(value, allowed):
        return (type(value) is dict and set(value) <= set(allowed) and
                all(positive(v) for v in value.values()))
    require(counts(changes, ('tracked_changed', 'unmerged', 'untracked'))
            and type(report['worktree_clean']) is bool and report['worktree_clean'] == (not changes)
            and type(refs) is dict and set(refs) == {'local_branches', 'annotated_tags', 'other_tags'}
            and all(type(v) is int and 0 <= v < 2**63 for v in refs.values())
            and type(report['remote_count']) is int and 0 <= report['remote_count'] < 2**63,
            'HYBRID_LOCAL_COUNTS')
    require(all(type(report[k]) is str and HASH.fullmatch(report[k]) for k in ('status_sha256', 'refs_sha256'))
            and report['content_integrity'] == 'NOT_VERIFIED' and report['remote_state'] == 'NOT_CHECKED'
            and report['submodule_worktrees'] == 'NOT_CHECKED', 'HYBRID_LOCAL_SCOPE')
    return report, observed


def compare(data):
    keys(data, 'schema_version repository repository_id local_first local_second remote_first remote_second')
    require(type(data['schema_version']) is int and data['schema_version'] == 1
            and type(data['repository']) is str and REPO.fullmatch(data['repository'])
            and all(part not in ('.', '..') for part in data['repository'].split('/'))
            and positive(data['repository_id']), 'HYBRID_IDENTITY')
    a, t1 = local(data['local_first']); b, t2 = local(data['local_second'])
    first, t3 = scan(data['remote_first']); second, t4 = scan(data['remote_second'])
    require(t1 <= t2 and t3 <= t4, 'HYBRID_TIME_ORDER')
    require(t1 <= t4 and t3 <= t2, 'HYBRID_TIME_OVERLAP')
    require(a == b and first == second, 'HYBRID_OBSERVATION_DRIFT')
    require(second['repository'] == data['repository'] and second['repository_id'] == data['repository_id'],
            'HYBRID_IDENTITY')
    head = b['head']
    comparison = ('NO_LOCAL_HEAD' if head is None else 'NOT_COMPARABLE' if len(head) != 40 else
                  'HEAD_MATCH' if head == second['head'] else 'HEAD_DIFFERENT')
    return dict(status='OBSERVATIONS_MATCH', repository=second['repository'], repository_id=second['repository_id'],
                local_head=head, remote_head=second['head'], head_comparison=comparison,
                local_worktree='CLEAN_REPORTED' if b['worktree_clean'] else 'DIRTY_REPORTED',
                local_observation_sha256=digest(b), remote_observation_sha256=digest(second),
                temporal_coherence='REPORTED_OVERLAP',
                repository_binding='NOT_VERIFIED', branch_binding='NOT_VERIFIED', ancestry='NOT_VERIFIED',
                source_authenticity='NOT_VERIFIED', atomicity='NOT_VERIFIED', execution_authorized=False,
                reobserve_before_action=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='JSON input, otherwise stdin')
    args = parser.parse_args()
    try:
        if args.input:
            with args.input.open('rb') as stream: raw = stream.read(MAX_BYTES + 1)
        else:
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, 'HYBRID_SIZE')
        result = compare(json.loads(raw, object_pairs_hook=unique_pairs))
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError, KeyError) as exc:
        print(json.dumps({'status': 'BLOCKED', 'reason': str(exc) if isinstance(exc, PlanError) else 'HYBRID_INPUT_INVALID',
                          'execution_authorized': False}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
