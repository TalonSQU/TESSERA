"""Offline tests for the anonymous public repository observation adapter."""
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sys
import unittest
from urllib.error import HTTPError, URLError

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import github_public as public


class FakeOpener:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(reply if isinstance(reply, bytes) else json.dumps(reply).encode())


def metadata():
    return {"id": 123, "full_name": "example-owner/example-repo", "private": False,
            "visibility": "public", "default_branch": "main"}


def commit():
    return {"sha": "a" * 40, "commit": {"tree": {"sha": "b" * 40}}}


class PublicObservationTests(unittest.TestCase):
    def test_exact_public_metadata_and_commit_without_authentication(self):
        opener = FakeOpener([metadata(), commit()])
        result = public.observe("example-owner/example-repo", opener=opener,
                                now=datetime(2026, 12, 17, tzinfo=timezone.utc))
        self.assertEqual(result["commit"], "a" * 40)
        self.assertEqual(result["tree"], "b" * 40)
        self.assertFalse(result["authorization_granted"])
        self.assertEqual(result["coverage"], "METADATA_AND_COMMIT_ONLY")
        self.assertEqual(len(opener.requests), 2)
        for request, timeout in opener.requests:
            self.assertEqual(request.get_method(), "GET")
            self.assertIsNone(request.get_header("Authorization"))
            self.assertTrue(request.full_url.startswith("https://api.github.com/repos/"))
            self.assertEqual(timeout, 10)
        self.assertTrue(opener.requests[1][0].full_url.endswith("/commits/main"))

    def test_rejects_bad_inputs_before_network(self):
        for repo, ref in (("../x", None), ("a/b/c", None), ("a/b", "../main"),
                          ("a/b", "main?token=x"), ("a/b", "x//y")):
            opener = FakeOpener([])
            with self.subTest(repo=repo, ref=ref), self.assertRaises(public.ObservationError):
                public.observe(repo, ref, opener=opener)
            self.assertEqual(opener.requests, [])

    def test_private_redirect_and_commit_mismatch_refused(self):
        private = metadata()
        private["private"] = True
        for replies, ref, code in (([private], None, "PUBLIC_REPO_NOT_CONFIRMED"),
                                   ([metadata(), commit()], "c" * 40, "COMMIT_MISMATCH"),
                                   ([metadata(), {"sha": "bad"}], None, "COMMIT_INVALID")):
            with self.subTest(code=code), self.assertRaisesRegex(public.ObservationError, code):
                public.observe("example-owner/example-repo", ref, opener=FakeOpener(replies))
        self.assertIsNone(public.NoRedirect().redirect_request(None, None, 301, "", {}, "https://example.test/"))

    def test_rate_limit_and_network_errors_are_redacted(self):
        errors = [(HTTPError("https://example.test/SECRET", 403, "SECRET",
                            {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "123"}, None),
                   "RATE_LIMIT_REPORTED"),
                  (HTTPError("https://example.test/SECRET", 404, "SECRET", {}, None),
                   "NOT_FOUND_OR_PRIVATE"),
                  (URLError("SECRET"), "NETWORK_UNAVAILABLE")]
        for error, code in errors:
            with self.subTest(code=code), self.assertRaises(public.ObservationError) as caught:
                public.observe("example-owner/example-repo", opener=FakeOpener([error]))
            self.assertEqual(caught.exception.code, code)
            self.assertNotIn("SECRET", str(caught.exception))
            self.assertNotIn("SECRET", json.dumps(caught.exception.details))

    def test_invalid_or_oversized_response_refused(self):
        for raw, code in ((b'{"a":1,"a":2}', "RESPONSE_INVALID"),
                          (b"x" * (public.MAX_BYTES + 1), "RESPONSE_LIMIT")):
            with self.subTest(code=code), self.assertRaisesRegex(public.ObservationError, code):
                public.observe("example-owner/example-repo", opener=FakeOpener([raw]))


if __name__ == "__main__":
    unittest.main()
