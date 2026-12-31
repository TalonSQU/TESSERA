"""Check the status pilot binds its synthetic request to the current PR."""
from copy import deepcopy
import unittest

from tools.check_pr_status_pilot import REPOSITORY, REPOSITORY_ID, request_for


class StatusPilotTests(unittest.TestCase):
    def test_request_and_drift(self):
        event = {"repository": {"id": REPOSITORY_ID, "full_name": REPOSITORY},
                 "pull_request": {"number": 5, "head": {"sha": "a" * 40, "repo": {"full_name": REPOSITORY}},
                                  "base": {"sha": "b" * 40, "repo": {"id": REPOSITORY_ID}}}}
        result = request_for(event, "a" * 40)
        self.assertEqual(result["scope"]["target_sha"], "a" * 40)
        for mutate in (lambda e: e["repository"].update(id=0),
                       lambda e: e["pull_request"]["head"].update(sha="c" * 40),
                       lambda e: e["pull_request"]["head"]["repo"].update(full_name="other/repo")):
            changed = deepcopy(event)
            mutate(changed)
            with self.assertRaises(ValueError):
                request_for(changed, "a" * 40)


if __name__ == "__main__":
    unittest.main()
