import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from motion_contract import review


def item(**kw):
    return dict(dict(id="a", trigger="interaction", duration_ms=100, essential=False,
                     parallel_content=True, gpu_required=False, pause_stop_hide=False,
                     reduced_motion=True, fallback=False, frequency_control=False), **kw)


class MotionTests(unittest.TestCase):
    def test_cases(self):
        cases = [
            ({}, []),
            ({"reduced_motion": False}, ["REDUCED_MOTION_MISSING"]),
            ({"trigger": "automatic", "duration_ms": 5000}, []),
            ({"trigger": "automatic", "duration_ms": 5001}, ["CONTROL_MISSING"]),
            ({"trigger": "auto_update"}, ["CONTROL_MISSING"]),
            ({"trigger": "auto_update", "frequency_control": True}, []),
            ({"trigger": "auto_update", "parallel_content": False}, []),
            ({"gpu_required": True}, ["GPU_FALLBACK_MISSING"]),
            ({"essential": True, "reduced_motion": False}, ["ESSENTIAL_REASON_MISSING", "REDUCED_MOTION_MISSING"]),
            ({"trigger": "indirect", "duration_ms": 5001, "reduced_motion": False}, ["REDUCED_MOTION_MISSING", "CONTROL_MISSING"]),
            ({"trigger": "automatic", "duration_ms": 5001, "frequency_control": True}, ["CONTROL_MISSING"]),
        ]
        for changes, expected in cases:
            with self.subTest(changes=changes):
                result = review([item(**changes)])
                self.assertEqual(result["findings"], [("a", x) for x in expected])
                self.assertEqual(result["runtime"], "NOT_VERIFIED")
                self.assertEqual(result["coverage"], "NOT_VERIFIED")

    def test_invalid(self):
        for value in ([], [item(), item()], [item(duration_ms=True)], [item(fallback=None)], [item(id="x"*257)], [item()]*1001):
            with self.subTest(length=len(value)):
                with self.assertRaises(ValueError):
                    review(value)
