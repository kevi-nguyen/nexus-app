import unittest

from logic.proposal_policy import ProposalPolicyEngine
from models.pipeline import PolicyInput, ProposalMode


class TestProposalPolicyEngine(unittest.TestCase):
    def setUp(self):
        self.engine = ProposalPolicyEngine()

    def test_high_risk_delete_defaults_to_ask(self):
        result = self.engine.evaluate(
            PolicyInput(
                confidence=0.95,
                is_implicit=False,
                ambiguity=False,
                history_signal=0.2,
                conflict=False,
                risk="high",
            )
        )
        self.assertEqual(result.mode, ProposalMode.ASK)
        self.assertIn("HIGH_RISK_ACTION", result.reasons)

    def test_implicit_low_confidence_not_auto(self):
        result = self.engine.evaluate(
            PolicyInput(
                confidence=0.3,
                is_implicit=True,
                ambiguity=False,
                history_signal=0.3,
                conflict=False,
                risk="medium",
            )
        )
        self.assertEqual(result.mode, ProposalMode.ASK)
        self.assertIn("LOW_CONFIDENCE", result.reasons)

    def test_explicit_low_risk_suggest(self):
        result = self.engine.evaluate(
            PolicyInput(
                confidence=0.9,
                is_implicit=False,
                ambiguity=False,
                history_signal=0.1,
                conflict=False,
                risk="low",
            )
        )
        self.assertEqual(result.mode, ProposalMode.SUGGEST)


if __name__ == "__main__":
    unittest.main()
