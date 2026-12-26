import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "quota-aware-dispatch" / "scripts"))
from dispatch import plan


NOW = datetime(2030, 5, 1, 12, tzinfo=timezone.utc)


def timestamp(hours=0, minutes=0):
    return (NOW + timedelta(hours=hours, minutes=minutes)).isoformat()


def pool(kind, hours):
    return dict(kind=kind, remaining_pct=82, reset_at=timestamp(hours),
                observed_at=timestamp(), pending_pct=0, subscription_only=True)


def job(name, priority=1, route="a", weekly=0.1, short=1):
    return dict(id=name, state="ready", priority=priority,
                costs={route: {"week": weekly, route: short}})


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "pools": {"week": pool("weekly", 72), "a": pool("short", 2)},
            "routes": {"a": ["week", "a"]},
            "jobs": [job("one")],
        }

    def assignments(self):
        return plan(self.data, NOW)["assignments"]

    def test_cadence_follows_weekly_reset_and_stops_at_boundary(self):
        for hours, minutes, interval in [(72, 0, 240), (48, 0, 120), (24, 0, 60),
                                         (12, 0, 30), (4, 0, 15), (12, 20, 20)]:
            with self.subTest(hours=hours, minutes=minutes):
                self.data["pools"]["week"]["reset_at"] = timestamp(hours, minutes)
                self.assertEqual(plan(self.data, NOW)["check_minutes"], interval)

    def test_shared_weekly_capacity_goes_to_highest_priority_first(self):
        self.data["pools"]["b"] = pool("short", 2)
        self.data["routes"]["b"] = ["week", "b"]
        self.data["jobs"] = [job("low", 1, "a", 3), job("high", 9, "b", 3)]
        self.assertEqual(self.assignments(), [{"job": "high", "route": "b"}])

    def test_weekly_pacing_and_pending_usage(self):
        # The four-hour allowance is (82 - 2) * 4 / 72, about 4.44 points.
        self.data["jobs"] = [job("large", weekly=4.5)]
        self.assertEqual(self.assignments(), [])
        self.data["jobs"] = [job("fits", weekly=4)]
        self.assertEqual(self.assignments(), [{"job": "fits", "route": "a"}])
        self.data["pools"]["week"]["pending_pct"] = 0.5
        self.assertEqual(self.assignments(), [])

    def test_short_window_preserves_reserve_and_pending_usage(self):
        self.data["pools"]["week"]["reset_at"] = timestamp(4)
        self.data["pools"]["a"].update(remaining_pct=5, pending_pct=1)
        self.data["jobs"] = [job("over", short=3.5)]
        self.assertEqual(self.assignments(), [])
        self.data["jobs"] = [job("fits", short=2.5)]
        self.assertEqual(self.assignments(), [{"job": "fits", "route": "a"}])

    def test_unusable_observation_holds_route(self):
        for key in ("week", "a"):
            original = self.data["pools"][key]
            for change in (dict(observed_at=timestamp(minutes=-16)),
                           dict(reset_at=timestamp(minutes=-1)),
                           dict(subscription_only=False), dict(pending_pct=None)):
                with self.subTest(key=key, change=change):
                    self.data["pools"][key] = {**original, **change}
                    self.assertEqual(self.assignments(), [])
            self.data["pools"][key] = original

    def test_missing_cost_for_required_pool(self):
        del self.data["jobs"][0]["costs"]["a"]["a"]
        self.assertEqual(self.assignments(), [])

    def test_blocked_job_does_not_consume_capacity(self):
        blocked = job("blocked", priority=9, weekly=4)
        blocked["state"] = "blocked"
        self.data["jobs"] = [blocked, job("ready", weekly=4)]
        self.assertEqual(self.assignments(), [{"job": "ready", "route": "a"}])


if __name__ == "__main__":
    unittest.main()
