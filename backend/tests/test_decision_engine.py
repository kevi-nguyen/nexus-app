import unittest

from logic.decision_engine import DecisionEngine
from models.pipeline import PerceptionResult, PolicyDecision, ProposalMode, Mention

class TestDecisionEngine(unittest.TestCase):
    def setUp(self):
        self.perception_create = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Project Alpha",
                    normalized="Project Alpha",
                    attributes={
                        "label": "Anchor",
                        "metadata": {
                            "outcome": "Ship MVP",
                            "horizon": "Q2",
                            "success_metric": "launch to 100 users",
                        },
                    },
                )
            ],
            confidence=0.95,
            reasoning="test",
        )
        self.perception_update = PerceptionResult(
            intent="update",
            mentions=[Mention(text="Project Alpha", normalized="Project Alpha", attributes={"status": "done"})],
            confidence=0.95,
            reasoning="test",
        )
        self.policy_suggest = PolicyDecision(mode=ProposalMode.SUGGEST, reasons=["ok"])

    def test_low_confidence(self):
        low_conf = PerceptionResult(
            intent="create",
            mentions=[Mention(text="Foo", normalized="Foo")],
            confidence=0.2,
            reasoning="low",
        )
        policy = PolicyDecision(mode=ProposalMode.ASK, reasons=["low_confidence"])
        decision = DecisionEngine.decide_v2(low_conf, {}, policy, [])
        self.assertEqual(decision.action, "clarify")

    def test_ask_ambiguous(self):
        res = {
            "Project Alpha": {
                "status": "ambiguous",
                "node": None,
                "candidates": [{"id": "1", "name": "Project Alpha 1"}, {"id": "2", "name": "Project Alpha 2"}]
            }
        }
        policy = PolicyDecision(mode=ProposalMode.ASK, reasons=["ambiguous_target"])
        decision = DecisionEngine.decide_v2(self.perception_update, res, policy, [])
        self.assertEqual(decision.action, "clarify")
        self.assertEqual(len(decision.ambiguous_candidates), 2)

    def test_create_new(self):
        res = {
            "Project Alpha": {
                "status": "not_found",
                "node": None
            }
        }
        decision = DecisionEngine.decide_v2(self.perception_create, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")
        self.assertEqual(decision.attributes["name"], "Project Alpha")
        self.assertGreater(len(decision.next_suggestions.get("engines", [])), 0)

    def test_create_missing_required_metadata_proceeds_to_proposal(self):
        """
        After removing the double certainty gate, decide_v2 no longer
        re-checks missing fields. By the time decide_v2 runs, check_certainty
        has already validated readiness.
        """
        perception = PerceptionResult(
            intent="create",
            mentions=[Mention(text="Project Zeta", normalized="Project Zeta", attributes={"label": "Anchor"})],
            confidence=0.96,
            reasoning="test",
        )
        res = {"Project Zeta": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")

    def test_create_existing(self):
        res = {
            "Project Alpha": {
                "status": "resolved",
                "node": {"id": "123", "name": "Project Alpha"}
            }
        }
        decision = DecisionEngine.decide_v2(self.perception_create, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_update")
        self.assertIn("Create intent", decision.reason)

    def test_create_with_required_fields_no_reclarify_loop(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Reading Habit",
                    normalized="Reading Habit",
                    attributes={
                        "label": "Anchor",
                        "metadata": {
                            "outcome": "Be more knowledgeable",
                            "horizon": "30 days",
                            "success_metric": "Books read per week",
                        },
                    },
                    is_implicit=True,
                )
            ],
            confidence=0.8,
            reasoning="test",
        )
        res = {"Reading Habit": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")

    def test_create_typed_anchor_overrides_default_label(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Reading Goal",
                    normalized="Reading Goal",
                    attributes={
                        "label": "Default",
                        "metadata": {
                            "outcome": "Read more",
                            "horizon": "30 days",
                            "success_metric": "books per week",
                        },
                    },
                )
            ],
            confidence=0.9,
            reasoning="test",
        )
        res = {"Reading Goal": {"status": "not_found", "node": None}}
        class _Typed:
            class mention:
                normalized = "Reading Goal"
            class entity_type:
                value = "Anchor"
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [_Typed()])
        self.assertEqual(decision.action, "propose_create")
        self.assertEqual(decision.attributes["label"], "Anchor")

    def test_create_explicit_engine_label_is_preserved(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Morning Routine",
                    normalized="Morning Routine",
                    attributes={
                        "label": "Engine",
                        "metadata": {
                            "cadence": "daily",
                            "trigger": "7am",
                            "effort": "20m",
                        },
                    },
                )
            ],
            confidence=0.95,
            reasoning="test",
        )
        res = {"Morning Routine": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")
        self.assertEqual(decision.attributes["label"], "Engine")

    def test_create_default_label_without_typed_hint_promotes_to_anchor(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Reading Goal",
                    normalized="Reading Goal",
                    attributes={
                        "label": "Default",
                        "metadata": {
                            "outcome": "Read more",
                            "horizon": "30 days",
                            "success_metric": "books per week",
                        },
                    },
                )
            ],
            confidence=0.9,
            reasoning="test",
        )
        res = {"Reading Goal": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")
        self.assertEqual(decision.attributes["label"], "Anchor")

    def test_anchor_suggestions_from_engine_and_distortion_signals(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Reading Practice",
                    normalized="Reading Practice",
                    attributes={
                        "label": "Anchor",
                        "metadata": {
                            "outcome": "Read regularly",
                            "horizon": "30 days",
                            "success_metric": "books per week",
                        },
                    },
                )
            ],
            confidence=0.9,
            reasoning="test",
            evidence=["I want to practice regularly but I am often distracted and avoid it"],
        )
        res = {"Reading Practice": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")
        self.assertGreater(len(decision.next_suggestions.get("engines", [])), 0)
        self.assertGreater(len(decision.next_suggestions.get("distortions", [])), 0)
        self.assertGreater(len(decision.next_suggestions.get("probing_questions", [])), 0)

    def test_create_typed_engine_overrides_default_label(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Exercise Daily",
                    normalized="Exercise Daily",
                    attributes={
                        "label": "Default",
                        "metadata": {
                            "cadence": "daily",
                            "trigger": "morning",
                            "effort": "30m",
                        },
                    },
                )
            ],
            confidence=0.9,
            reasoning="test",
        )
        res = {"Exercise Daily": {"status": "not_found", "node": None}}
        # Simulate typed_mentions returning Engine
        from models.pipeline import TypedMention, EntityType
        typed = [TypedMention(mention=perception.mentions[0], entity_type=EntityType.ENGINE, source="deterministic")]
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, typed)
        self.assertEqual(decision.action, "propose_create")
        self.assertEqual(decision.attributes["label"], "Engine")

    def test_anchor_suggestions_include_probing_questions(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Learn Guitar",
                    normalized="Learn Guitar",
                    attributes={
                        "label": "Anchor",
                        "metadata": {
                            "outcome": "Play songs",
                            "horizon": "6 months",
                            "success_metric": "songs learned",
                        },
                    },
                )
            ],
            confidence=0.9,
            reasoning="test",
        )
        res = {"Learn Guitar": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")
        probing = decision.next_suggestions.get("probing_questions", [])
        self.assertEqual(len(probing), 3)
        types = [q["suggests_type"] for q in probing]
        self.assertIn("Engine", types)
        self.assertIn("Distortion", types)
        self.assertIn(None, types)

    def test_update_existing(self):
        res = {
            "Project Alpha": {
                "status": "resolved",
                "node": {"id": "123", "name": "Project Alpha"}
            }
        }
        decision = DecisionEngine.decide_v2(self.perception_update, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_update")
        self.assertEqual(decision.target_node["id"], "123")
        self.assertEqual(decision.attributes["status"], "done")

    def test_update_missing(self):
        res = {
            "Project Alpha": {
                "status": "not_found",
                "node": None
            }
        }
        decision = DecisionEngine.decide_v2(self.perception_update, res, self.policy_suggest, [])
        self.assertEqual(decision.action, "propose_create")
        self.assertEqual(decision.attributes["name"], "Project Alpha")

    def test_clarification_questions_filter_unknown_fields(self):
        """
        Clarification question builder should filter out non-schema fields
        like 'id' and 'type'. Since the double certainty gate was removed
        from decide_v2, we test the builder directly.
        """
        missing_fields = ["id", "type", "horizon", "outcome"]
        questions = DecisionEngine._build_clarification_questions(
            missing_fields,
            "Anchor",
            "Project Eta",
            allowed_fields=["outcome", "horizon", "success_metric"],
            limit=3,
        )
        fields = {q.field for q in questions}
        self.assertNotIn("id", fields)
        self.assertNotIn("type", fields)
        self.assertIn("horizon", fields)
        self.assertIn("outcome", fields)

    def test_suggestion_names_are_concise(self):
        perception = PerceptionResult(
            intent="create",
            mentions=[
                Mention(
                    text="Build a High Performance Web App",
                    normalized="Build a High Performance Web App",
                    attributes={"label": "Anchor"},
                )
            ],
            confidence=0.9,
            reasoning="test",
        )
        res = {"Build a High Performance Web App": {"status": "not_found", "node": None}}
        decision = DecisionEngine.decide_v2(perception, res, self.policy_suggest, [])
        
        engines = decision.next_suggestions.get("engines", [])
        distortions = decision.next_suggestions.get("distortions", [])
        
        # Verify names are shortened (don't use the old long suffixes)
        engine_names = [e["name"] for e in engines]
        distortion_names = [d["name"] for d in distortions]
        
        self.assertIn("Build a High Performance Web App Session", engine_names)
        self.assertIn("Build a High Performance Web App Review", engine_names)
        self.assertIn("Build a High Performance Web App Avoidance", distortion_names)
        self.assertIn("Build a High Performance Web App Perfectionism", distortion_names)
        
        # Check that we didn't include the old long suffixes
        for name in engine_names:
            self.assertFalse(name.endswith("Practice Session"))
            self.assertFalse(name.endswith("Review & Adjust"))
            
        for name in distortion_names:
            self.assertFalse(name.endswith("Avoidance Pattern"))
            self.assertFalse(name.endswith("Perfectionism Block"))

if __name__ == '__main__':
    unittest.main()
