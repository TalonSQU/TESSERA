#!/usr/bin/env python3
"""Check supplied handoff evidence without executing a project."""
import base64
import binascii
import hashlib
import json
import re
import sys

from create_plan import MAX_BYTES, MAX_ARTIFACT_BYTES, PlanError, parts, require, unique


def check(document):
    require(type(document) is dict and set(document) ==
            {'schema_version', 'source_commit', 'version', 'entrypoint', 'evidence'}, 'HANDOFF_SCHEMA')
    require(type(document['schema_version']) is int and document['schema_version'] == 1, 'HANDOFF_SCHEMA')
    commit = document['source_commit']
    require(type(commit) is str and re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', commit)
            and any(c != '0' for c in commit), 'HANDOFF_COMMIT')
    version = document['version']
    require(type(version) is str and len(version) <= 32 and
            re.fullmatch(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', version), 'HANDOFF_VERSION')
    parts(document['entrypoint'])
    evidence = document['evidence']
    require(type(evidence) is list and len(evidence) == 2, 'HANDOFF_EVIDENCE_SET')
    seen, hashes = set(), set()
    for row in evidence:
        require(type(row) is dict and set(row) == {'kind', 'source_commit', 'exit_code', 'sha256', 'bytes_base64'},
                'HANDOFF_EVIDENCE_SCHEMA')
        kind = row['kind']
        require(type(kind) is str and kind in ('RUN', 'TEST') and kind not in seen, 'HANDOFF_EVIDENCE_SET')
        seen.add(kind)
        require(row['source_commit'] == commit and type(row['exit_code']) is int and row['exit_code'] == 0,
                'HANDOFF_EVIDENCE_RESULT')
        encoded = row['bytes_base64']
        require(type(encoded) is str and len(encoded) <= 4 * ((MAX_ARTIFACT_BYTES + 2) // 3), 'HANDOFF_BYTES')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise PlanError('HANDOFF_BYTES') from None
        require(0 < len(raw) <= MAX_ARTIFACT_BYTES and base64.b64encode(raw).decode('ascii') == encoded,
                'HANDOFF_BYTES')
        require(hashlib.sha256(raw).hexdigest() == row['sha256'], 'HANDOFF_HASH')
        require(row['sha256'] not in hashes, 'HANDOFF_DUPLICATE_OUTPUT')
        hashes.add(row['sha256'])
    return dict(status='SUPPLIED_HANDOFF_MATCH', source_commit=commit, evidence_kinds=sorted(seen),
                execution='NOT_VERIFIED', source_authenticity='NOT_VERIFIED', production_ready=False,
                authorization_granted=False)


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, 'INPUT_LIMIT')
        result = check(json.loads(raw.decode('utf-8'), object_pairs_hook=unique))
        code = 0
    except PlanError as exc:
        result, code = dict(status='BLOCKED', reason=str(exc)), 2
    except (UnicodeError, ValueError, RecursionError, OSError):
        result, code = dict(status='BLOCKED', reason='INPUT_INVALID'), 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    sys.exit(main())
