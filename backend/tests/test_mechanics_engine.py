import unittest

from logic.mechanics import (
    anchor_accumulation,
    decay_multiplier,
    distortion_penalty_factor,
    edge_flow,
    evolve_rpm,
)


class TestMechanicsEngine(unittest.TestCase):
    def test_anchor_accumulation_diminishing_returns(self):
        low = anchor_accumulation(effort_norm=10, consistency_score=0.6, burst_events_last_24h=0)
        mid = anchor_accumulation(effort_norm=40, consistency_score=0.6, burst_events_last_24h=0)
        high = anchor_accumulation(effort_norm=100, consistency_score=0.6, burst_events_last_24h=0)

        self.assertGreater(low, 0)
        self.assertGreater(mid, low)
        self.assertGreater(high, mid)
        self.assertLess(high - mid, mid - low)

    def test_decay_multiplier_monotonic_with_floor(self):
        m0 = decay_multiplier(0)
        m24 = decay_multiplier(24)
        m240 = decay_multiplier(240)

        self.assertAlmostEqual(m0, 1.0, places=6)
        self.assertGreater(m0, m24)
        self.assertGreater(m24, m240)
        self.assertGreaterEqual(m240, 0.15)

    def test_rpm_saturates(self):
        rpm_low = evolve_rpm(rpm_prev=0, activity_ema=5, dt_hours=12)
        rpm_mid = evolve_rpm(rpm_prev=0, activity_ema=30, dt_hours=12)
        rpm_high = evolve_rpm(rpm_prev=0, activity_ema=1_000, dt_hours=12)

        self.assertGreater(rpm_low, 0)
        self.assertGreater(rpm_mid, rpm_low)
        self.assertGreaterEqual(rpm_high, rpm_mid)
        self.assertLessEqual(rpm_high, 100.0)

    def test_distortion_penalty_never_fully_blocks(self):
        keep_low = distortion_penalty_factor(0.2)
        keep_high = distortion_penalty_factor(5.0)

        self.assertGreater(keep_low, keep_high)
        self.assertGreaterEqual(keep_high, 0.1)

    def test_edge_flow_has_loss_and_efficiency_bounds(self):
        flow = edge_flow(
            edge_id="e1",
            source_id="a",
            target_id="b",
            source_effective_voltage=80.0,
            edge_weight=1.0,
            relation_type="FUELS",
            congestion_factor=0.2,
            penalty_factor=0.85,
        )

        self.assertGreaterEqual(flow.magnitude, 0.0)
        self.assertGreaterEqual(flow.loss, 0.0)
        self.assertGreaterEqual(flow.efficiency, 0.0)
        self.assertLessEqual(flow.efficiency, 1.0)


if __name__ == "__main__":
    unittest.main()
