"""Opt-in live, anonymous, read-only observation of the public TESSERA repository."""
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from github_public import ObservationError, observe


class PublicPilotTests(unittest.TestCase):
    def test_public_tessera_metadata(self):
        if os.environ.get("TESSERA_PUBLIC_PILOT") != "1":
            self.skipTest("live public observation not requested")
        try:
            result = observe("TalonSQU/TESSERA", "main")
        except ObservationError as exc:
            if exc.code in ("NETWORK_UNAVAILABLE", "RATE_LIMIT_REPORTED", "ACCESS_OR_LIMIT"):
                print("PUBLIC_PILOT_NOT_VERIFIED " + json.dumps(
                    {"reason": exc.code, **exc.details}, sort_keys=True))
                self.skipTest(exc.code)
            raise
        self.assertEqual(result["repository"].casefold(), "talonsqu/tessera")
        self.assertEqual(result["route"], "ANONYMOUS_PUBLIC_GET")
        self.assertEqual(result["coverage"], "METADATA_AND_COMMIT_ONLY")
        self.assertFalse(result["authorization_granted"])
        print("PUBLIC_PILOT_OBSERVED " + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
