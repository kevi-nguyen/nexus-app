import unittest

from logic.proposal_builder import proposal_builder
from models.pipeline import ActionDecisionV2, ProposalMode


class TestProposalBuilder(unittest.TestCase):
    def test_create_proposal_description_is_informative(self):
        decision = ActionDecisionV2(
            action="propose_create",
            reason="test",
            reply_message="test",
            attributes={
                "name": "Sleep Earlier",
                "label": "Anchor",
                "description": "Sleep Earlier",
                "metadata": {},
            },
            policy_mode=ProposalMode.SUGGEST,
        )

        proposal = proposal_builder.build_proposal(decision, confidence=0.9)
        node = proposal["new_nodes"][0]
        self.assertNotEqual(node["description"].lower(), node["name"].lower())
        self.assertGreaterEqual(len(node["description"]), 24)
        self.assertLessEqual(len(node["description"]), 120)

    def test_merge_proposal_is_built(self):
        decision = ActionDecisionV2(
            action="propose_merge",
            reason="merge test",
            reply_message="merge",
            attributes={
                "source": "Node A",
                "target": "Node B",
                "relation_type": "FUELS",
                "metadata": {"confidence": 0.9},
            },
            reason_codes=["MERGE_RESOLVED"],
            thresholds={"proposal_threshold": 0.9},
            feature_snapshot={"intent": "merge"},
            policy_mode=ProposalMode.SUGGEST,
        )
        proposal = proposal_builder.build_proposal(decision, confidence=0.88)
        self.assertEqual(proposal["type"], "merge_nodes")
        self.assertEqual(proposal["source"], "Node A")
        self.assertEqual(proposal["target"], "Node B")
        self.assertIn("decision_meta", proposal)


if __name__ == "__main__":
    unittest.main()
