import unittest

from logic.extraction.heuristics import Heuristics


class TestHeuristics(unittest.TestCase):
    def test_implicit_create_matches_goal_statement(self):
        perception = Heuristics.detect_intent("I want to sleep earlier")
        self.assertIsNotNone(perception)
        self.assertEqual(perception.intent, "create")
        self.assertTrue(perception.mentions[0].is_implicit)
        self.assertGreaterEqual(perception.confidence, 0.7)
        self.assertIn("sleep earlier", " ".join(perception.evidence).lower())

    def test_non_actionable_chat_does_not_match_implicit_create(self):
        perception = Heuristics.detect_intent("I'm feeling overwhelmed today")
        self.assertIsNone(perception)


if __name__ == "__main__":
    unittest.main()
