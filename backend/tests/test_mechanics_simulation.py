import unittest

from logic.mechanics import (
    anchor_accumulation,
    decay_activity_ema,
    decay_voltage,
    evolve_rpm,
    passive_voltage_from_rpm,
    saturating_increment,
)


class TestMechanicsSimulation(unittest.TestCase):
    def _simulate_days(self, days: int, effort: float = 20.0):
        voltage = 0.0
        rpm = 0.0
        activity = 0.0
        history = []
        for day in range(days):
            dt = 24.0
            voltage = decay_voltage(voltage, dt)
            activity = decay_activity_ema(activity, dt)

            delta = anchor_accumulation(
                effort_norm=effort,
                consistency_score=0.8,
                burst_events_last_24h=1,
            )
            voltage = saturating_increment(voltage, delta)

            activity += 5.0
            rpm = evolve_rpm(rpm, activity, dt)
            voltage = saturating_increment(voltage, passive_voltage_from_rpm(rpm, dt))
            history.append((voltage, rpm))
        return history

    def test_trajectory_is_stable_30_90_365(self):
        for days in (30, 90, 365):
            hist = self._simulate_days(days)
            final_v, final_rpm = hist[-1]
            self.assertGreater(final_v, 0.0)
            self.assertGreater(final_rpm, 0.0)
            self.assertLessEqual(final_v, 100.0)
            self.assertLessEqual(final_rpm, 100.0)

    def test_inactivity_reduces_rpm(self):
        hist = self._simulate_days(30, effort=25.0)
        _, active_rpm = hist[-1]

        rpm = active_rpm
        activity = 0.0
        for _ in range(21):
            activity = decay_activity_ema(activity, 24.0)
            rpm = evolve_rpm(rpm, activity, 24.0)

        self.assertLess(rpm, active_rpm)

    def test_burst_spam_penalty_reduces_gain(self):
        clean = anchor_accumulation(effort_norm=30, consistency_score=0.7, burst_events_last_24h=0)
        burst = anchor_accumulation(effort_norm=30, consistency_score=0.7, burst_events_last_24h=15)
        self.assertLess(burst, clean)


if __name__ == "__main__":
    unittest.main()
