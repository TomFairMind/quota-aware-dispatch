import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "quota-aware-dispatch" / "scripts"))
from dispatch import plan
from normalize import normalize

AT = "2030-05-01T12:00:00+00:00"
NOW = datetime.fromisoformat(AT)
RESET = "2030-05-01T20:00:00Z"


def demo():
    return json.loads((ROOT / "examples" / "demo.json").read_text())


class SnapshotTests(unittest.TestCase):
    def test_codex_week_can_be_primary(self):
        source = {"rateLimitsByLimitId": {"codex": {"secondary": None, "primary": {
            "windowDurationMins": 10080, "usedPercent": 23,
            "resetsAt": NOW.timestamp() + 3600}}}, "irrelevant": "must-stay-local"}
        result = normalize("codex", source, AT)
        self.assertEqual(list(result), ["codex-weekly"])
        self.assertEqual(result["codex-weekly"]["remaining_pct"], 77)
        self.assertNotIn("must-stay-local", json.dumps(result))
        self.assertIsNone(result["codex-weekly"]["subscription_only"])

    def test_technical_group_not_third_party_or_web(self):
        bucket = {"window": "5h", "remaining_fraction": 0.45, "reset_time": RESET}
        groups = [{"name": "Other", "buckets": []},
                  {"name": "Gemini Models", "buckets": [bucket]}]
        data = {"command": {"data": {"groups": groups}}}
        self.assertEqual(normalize("agy", data, AT)["agy-short"]["remaining_pct"], 45)
        bucket["remaining_fraction"] = 45
        with self.assertRaises(ValueError):
            normalize("agy", data, AT)

    def test_normalized_panels_require_a_billing_and_pending_check(self):
        panel = json.loads((ROOT / "examples" / "claude.json").read_text())
        result = normalize("claude", panel, AT)
        self.assertEqual(result["claude-specialist_weekly"]["remaining_pct"], 4)
        self.assertIsNone(result["claude-weekly"]["pending_pct"])
        self.assertIn("gemini-app-weekly", normalize("gemini-app", {"weekly": panel["weekly"]}, AT))

    def test_demo_exercises_reserves_and_state(self):
        out = plan(demo(), NOW)
        self.assertEqual(out["check_minutes"], 30)
        self.assertEqual([(a["job"], a["route"]) for a in out["assignments"]],
                         [("reconcile", "claude"), ("review", "claude"), ("summary", "codex")])
        self.assertEqual({h["job"] for h in out["held"]}, {"drawing", "double-check"})

    def test_pending_then_settled_not_charged_twice(self):
        data = demo()
        cap = data["pools"]["claude-session"]
        before = plan(data, NOW)["pools"]["claude-session"]["budget_pct"]
        cap.update(remaining_pct=17, pending_pct=0)
        self.assertEqual(plan(data, NOW)["pools"]["claude-session"]["budget_pct"], before)

    def test_changed_reset_or_scope_breaks_pace_history(self):
        data = demo()
        item = data["pools"]["claude-week"]
        old = {"reset_at": RESET, "remaining_pct": 80,
               "observed_at": "2030-05-01T11:30:00Z", "scope": "blue"}
        item.update(scope="blue", previous=old)
        out = plan(data, NOW)
        self.assertEqual(out["pools"]["claude-week"]["pace"], "essentials_only")
        self.assertFalse(any(a["route"] == "claude" for a in out["assignments"]))
        for new in ({"scope": "red"}, {"scope": "blue", "reset_at": "2030-05-08T20:00:00Z"}):
            item.update(new)
            self.assertEqual(plan(data, NOW)["pools"]["claude-week"]["pace"], "baseline")

    def test_constrained_job_wins_same_priority(self):
        data = demo()
        data["pools"]["claude-week"]["pending_pct"] = 2
        self.assertEqual(plan(data, NOW)["assignments"][:2],
                         [{"job": "reconcile", "route": "claude"}, {"job": "review", "route": "codex"}])

    def test_reset_and_naive_clock(self):
        data = demo()
        data["pools"]["claude-week"].update(reset_at=AT)
        self.assertIn("blocked", plan(data, NOW)["pools"]["claude-week"])
        with self.assertRaises(ValueError):
            plan(data, NOW.replace(tzinfo=None))

    def test_duplicate_job_ids_rejected(self):
        data = demo()
        data["jobs"].append(data["jobs"][0])
        with self.assertRaises(ValueError):
            plan(data, NOW)
