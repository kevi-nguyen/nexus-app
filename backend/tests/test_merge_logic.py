import unittest
from logic.extraction.heuristics import Heuristics
from logic.decision_engine import DecisionEngine
from models.pipeline import PerceptionResult, PolicyDecision, ProposalMode, Mention

class TestMergeNodes(unittest.TestCase):
    def test_heuristics_detects_merge(self):
        # Basic merge
        res = Heuristics.detect_intent("merge Project Alpha with Task Beta")
        self.assertIsNotNone(res)
        self.assertEqual(res.intent, "merge")
        self.assertEqual(res.attributes["source"], "Project Alpha")
        self.assertEqual(res.attributes["target"], "Task Beta")
        self.assertEqual(res.attributes["relation_type"], "RELATED_TO")

        # Link with explicit type
        res = Heuristics.detect_intent("link Project Alpha to Task Beta as FUELS")
        self.assertIsNotNone(res)
        self.assertEqual(res.intent, "merge")
        self.assertEqual(res.attributes["relation_type"], "FUELS")

        # Link with 'using'
        res = Heuristics.detect_intent("link Project Alpha to Task Beta using BLOCKS")
        self.assertIsNotNone(res)
        self.assertEqual(res.intent, "merge")
        self.assertEqual(res.attributes["relation_type"], "BLOCKS")

    def test_decision_engine_proposes_merge(self):
        perception = PerceptionResult(
            intent="merge",
            mentions=[
                Mention(text="Alpha", normalized="Alpha"),
                Mention(text="Beta", normalized="Beta"),
            ],
            attributes={
                "source": "Alpha",
                "target": "Beta",
                "relation_type": "RELATED_TO"
            },
            confidence=1.0,
            reasoning="test"
        )
        # Mock resolution results
        res = {
            "Alpha": {"status": "resolved", "node": {"id": "1", "name": "Alpha"}},
            "Beta": {"status": "resolved", "node": {"id": "2", "name": "Beta"}}
        }
        policy = PolicyDecision(mode=ProposalMode.SUGGEST, reasons=["ok"])
        
        decision = DecisionEngine.decide_v2(perception, res, policy, [])
        self.assertEqual(decision.action, "propose_merge")
        self.assertIn("link 'Alpha' with 'Beta'", decision.reply_message)

    def test_decision_engine_fails_on_missing_nodes(self):
        perception = PerceptionResult(
            intent="merge",
            mentions=[Mention(text="Alpha", normalized="Alpha")],
            attributes={"source": "Alpha", "target": "Gamma"},
            confidence=1.0,
            reasoning="test"
        )
        res = {
            "Alpha": {"status": "resolved", "node": {"id": "1", "name": "Alpha"}},
            "Gamma": {"status": "not_found"}
        }
        policy = PolicyDecision(mode=ProposalMode.SUGGEST, reasons=["ok"])
        decision = DecisionEngine.decide_v2(perception, res, policy, [])
        self.assertEqual(decision.action, "chat")
        self.assertIn("couldn't find 'Gamma'", decision.reply_message)

if __name__ == "__main__":
    unittest.main()
