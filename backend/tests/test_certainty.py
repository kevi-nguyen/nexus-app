import unittest

from logic.certainty import certainty_scorer


class TestCertaintyScorer(unittest.TestCase):
    def test_high_certainty(self):
        score = certainty_scorer.score(
            intent_confidence=0.95,
            resolution_results={"A": {"status": "not_found", "type_compatible": None}},
            required_count=3,
            missing_count=0,
            has_conflict=False,
        )
        self.assertGreaterEqual(score["overall"], 0.9)

    def test_low_slot_completeness(self):
        score = certainty_scorer.score(
            intent_confidence=0.95,
            resolution_results={"A": {"status": "not_found", "type_compatible": None}},
            required_count=3,
            missing_count=2,
            has_conflict=False,
        )
        self.assertLess(score["overall"], 0.9)


if __name__ == "__main__":
    unittest.main()
