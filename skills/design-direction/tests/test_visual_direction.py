import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / "scripts" / "visual_direction.py"
SPEC = importlib.util.spec_from_file_location("visual_direction", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class DirectionTests(unittest.TestCase):
    def test_brief_and_repeatability(self):
        result = MODULE.recommend("dashboard", "compare")
        self.assertEqual(result, MODULE.recommend("dashboard", "compare"))
        self.assertEqual(result["recommendations"][0]["profile"], "operational")
        self.assertFalse(result["writes"])

    def test_russian_brief_matches_english(self):
        self.assertEqual(MODULE.recommend(" Панель управления ", "Сравнить"),
                         MODULE.recommend("dashboard", "compare"))
        self.assertEqual(MODULE.recommend("форма", "завершить"),
                         MODULE.recommend("form", "complete"))
        self.assertEqual(MODULE.recommend("неизвестно", "неизвестно")["status"], "NEEDS_BRIEF")

    def test_locked_identity_wins(self):
        result = MODULE.recommend("dashboard", "compare", locked="editorial")
        self.assertEqual(result["status"], "LOCKED")
        self.assertEqual([x["profile"] for x in result["recommendations"]], ["editorial"])

    def test_history_cannot_override_fit(self):
        result = MODULE.recommend("dashboard", "compare", history=["operational"] * 3)
        self.assertEqual(result["recommendations"][0]["profile"], "operational")

    def test_unknown_brief_does_not_invent_direction(self):
        self.assertEqual(MODULE.recommend("unknown", "unknown")["status"], "NEEDS_BRIEF")

    def test_invalid_inputs(self):
        for kwargs in ({"locked": []}, {"locked": "missing"}, {"history": ["missing"]}, {"history": "editorial"}):
            with self.assertRaises(ValueError):
                MODULE.recommend("form", "complete", **kwargs)
        with self.assertRaises(ValueError):
            MODULE.recommend("", "complete")
