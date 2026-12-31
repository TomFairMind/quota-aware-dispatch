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

    def test_unqualified_route_only_affects_next_check(self):
        for reason in ("capability", "tier", "missing estimate", "zero"):
            with self.subTest(reason=reason):
                self.setUp()
                self.data["pools"]["soon"] = pool("weekly", 2)
                self.data["routes"]["b"] = ["soon"]
                self.data["route_capabilities"] = {"a": ["draw"], "b": ["draw"]}
                self.data["route_tiers"] = {"a": 3, "b": 3}
                task = job("fits", weekly=4)
                task.update(requires=["draw"], min_tier=3)
                task["costs"]["b"] = {"soon": 1}
                if reason == "capability":
                    self.data["route_capabilities"]["b"] = []
                elif reason == "tier":
                    self.data["route_tiers"]["b"] = 1
                elif reason == "missing estimate":
                    task["costs"]["b"] = {}
                else:
                    task["costs"]["b"]["soon"] = 0
                self.data["jobs"] = [task]
                out = plan(self.data, NOW)
                self.assertEqual(out["check_minutes"], 15)
                self.assertEqual(out["assignments"], [{"job": "fits", "route": "a"}])
                self.assertEqual(out["budget_until"], timestamp(4))

    def test_qualified_alternative_keeps_shorter_clock(self):
        self.data["pools"]["soon"] = pool("weekly", 2)
        self.data["routes"]["b"] = ["soon"]
        task = job("fits", weekly=4)
        task["costs"]["b"] = {"soon": 1}
        self.data["jobs"] = [task]
        out = plan(self.data, NOW)
        self.assertEqual(out["assignments"], [{"job": "fits", "route": "b"}])
        self.assertNotIn("budget_until", out)

    def test_monitor_only_clock_does_not_cut_usable_budget(self):
        self.data["jobs"] = [job("fits", weekly=4)]
        self.data["pools"]["watch"] = pool("weekly", 2)
        out = plan(self.data, NOW)
        self.assertEqual(out["check_minutes"], 15)
        self.assertEqual(out["budget_until"], timestamp(4))
        self.assertEqual(out["pools"]["week"]["budget_pct"], 4.444444)
        self.assertEqual(out["assignments"], [{"job": "fits", "route": "a"}])
        self.data["pools"]["week"]["pending_pct"] = 4
        self.assertFalse(self.assignments())

    def test_integer_boundary(self):
        self.data["pools"]["week"].update(
            scope="same", previous={"scope": "same", "observed_at": timestamp(minutes=-60),
                                    "remaining_pct": 83, "reset_at": timestamp(72)})
        self.assertEqual(plan(self.data, NOW)["pools"]["week"]["pace"], "baseline")

    def test_no_repeat_after_launch(self):
        for field in ("turn_id", "run_id"):
            self.data["jobs"] = [dict(job("prior"), **{field: "original"}), job("new")]
            self.assertEqual(self.assignments(), [{"job": "new", "route": "a"}])

    def test_offline_with_execution_metadata(self):
        self.data.update(mac_pressure="offline", route_execution={"a": "local"})
        self.assertFalse(self.assignments())
        self.data["route_execution"]["a"] = "hosted"
        self.assertEqual(self.assignments(), [{"job": "one", "route": "a"}])

    def test_early_recheck_respects_real_spend_on_same_clock(self):
        self.data["pools"]["watch"] = pool("weekly", 2)
        self.data["pools"]["week"].update(
            scope="same", previous={"scope": "same", "observed_at": timestamp(minutes=-15),
                                    "remaining_pct": 86, "reset_at": timestamp(72)})
        self.data["jobs"] = [job("optional", weekly=4)]
        out = plan(self.data, NOW)
        self.assertEqual(out["pools"]["week"]["pace"], "essentials_only")
        self.assertFalse(out["assignments"])

    def test_empty_pool_near_band_edge_does_not_freeze_healthy_route(self):
        self.data["pools"]["empty"] = dict(pool("weekly", 12), remaining_pct=0,
                                           reset_at=timestamp(12, 1))
        self.data["routes"]["x"] = ["empty"]
        self.data["jobs"][0]["costs"]["x"] = {"empty": 0.1}
        out = plan(self.data, NOW)
        self.assertEqual(out["check_minutes"], 1)
        self.assertEqual(out["assignments"], [{"job": "one", "route": "a"}])

    def test_capability_floor_applies_even_to_high_tier_fallback(self):
        self.data["routes"]["b"] = ["week", "a"]
        self.data["route_tiers"] = {"a": 3, "b": 2}
        self.data["route_capabilities"] = {"a": ["text"], "b": ["text", "audio"]}
        item = self.data["jobs"][0]
        item.update(min_tier=2, requires=["audio", "text"])
        item["costs"]["b"] = item["costs"]["a"]
        self.assertEqual(self.assignments(), [{"job": "one", "route": "b"}])
        del self.data["route_capabilities"]["b"]
        self.assertEqual(self.assignments(), [])
        item["requires"] = "audio"
        with self.assertRaises(ValueError):
            self.assignments()

    def test_last_exhausted_reset_is_not_the_next_check(self):
        self.data["pools"]["week"]["remaining_pct"] = 0
        self.data["pools"]["a"]["remaining_pct"] = 0
        out = plan(self.data, NOW)
        self.assertEqual(out["next_check"], timestamp(4))
        self.assertEqual(out["exhausted_resets"], {"a": timestamp(72)})
        self.assertFalse(out["assignments"])
        del self.data["pools"]["week"]["reset_at"]
        self.assertNotIn("a", plan(self.data, NOW).get("exhausted_resets", {}))
        self.assertFalse(self.assignments())

    def test_recompute_options_after_every_award(self):
        self.data["pools"] = {name: pool("weekly", 80) for name in "abc"}
        self.data["routes"] = {name: [name] for name in "abc"}

        def task(key, routes, priority=5):
            return dict(id=key, priority=priority, state="ready",
                        costs={r: {r: 4} for r in routes})

        for first in (6, 5):
            with self.subTest(first=first):
                self.data["jobs"] = [task("urgent", "a", first), task("flex", "bc"),
                                     task("constrained", "ab")]
                self.assertEqual(self.assignments(), [{"job": "urgent", "route": "a"},
                                                      {"job": "constrained", "route": "b"},
                                                      {"job": "flex", "route": "c"}])

    def test_same_priority_same_options_keep_input_order(self):
        self.data["jobs"] = [job("z", weekly=4), job("a", weekly=4)]
        self.assertEqual(self.assignments(), [{"job": "z", "route": "a"}])

    def test_short_capacity_changes_winner_and_preserves_specialist(self):
        self.data["pools"] = {"aw": pool("weekly", 80), "bw": pool("weekly", 80),
                              "a": dict(pool("short", 2), remaining_pct=2),
                              "b": dict(pool("short", 2), remaining_pct=4)}
        self.data["routes"] = {"a": ["aw", "a"], "b": ["bw", "b"]}
        a, b = {"aw": 0.5, "a": 1}, {"bw": 1, "b": 1}
        self.data["jobs"] = [
            dict(id="flex", priority=9, state="ready", costs={"a": a, "b": b}),
            dict(id="specialist", priority=8, state="ready", costs={"a": a})]
        self.assertEqual(self.assignments(), [{"job": "flex", "route": "b"},
                                              {"job": "specialist", "route": "a"}])

    def test_short_pool_alone_never_funds_a_route(self):
        self.data["routes"]["a"] = ["a"]
        del self.data["jobs"][0]["costs"]["a"]["week"]
        self.assertEqual(self.assignments(), [])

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
