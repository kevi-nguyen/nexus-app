import unittest

from logic.metadata_schema import normalize_label, normalize_node_payload


class TestMetadataSchema(unittest.TestCase):
    def test_missing_required_anchor_fields(self):
        payload = normalize_node_payload(
            label="Anchor",
            name="Project A",
            attributes={"label": "Anchor", "metadata": {"outcome": "Ship"}},
        )
        self.assertIn("horizon", payload["missing_required_fields"])
        self.assertIn("success_metric", payload["missing_required_fields"])

    def test_short_description_enforced(self):
        long_desc = "x" * 200
        payload = normalize_node_payload(
            label="Engine",
            name="Daily Build",
            attributes={
                "label": "Engine",
                "description": long_desc,
                "metadata": {
                    "cadence": "daily",
                    "trigger": "morning",
                    "effort": "30m",
                },
            },
        )
        self.assertLessEqual(len(payload["description"]), 120)

    def test_label_synonyms_normalize_to_anchor(self):
        self.assertEqual(normalize_label("goal"), "Anchor")
        self.assertEqual(normalize_label("project"), "Anchor")

    def test_unknown_label_normalizes_to_default(self):
        self.assertEqual(normalize_label("northstar"), "Default")


if __name__ == "__main__":
    unittest.main()
