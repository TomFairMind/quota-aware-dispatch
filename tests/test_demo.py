import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
demo = run_path(str(ROOT / "demo.py"))
CLOCK = demo["AT"]


class ReplayTests(unittest.TestCase):
    def test_resume_demo_preserves_original_and_counts_only_review_jobs(self):
        ready = demo["replay"]()[1]
        before = json.dumps(ready)
        unknown, unstarted, arrived = demo["resume_demo"](ready)
        self.assertEqual(json.dumps(ready), before)
        self.assertEqual([r["status"] for r in (unknown, unstarted, arrived)],
                         ["hold", "ready", "collected"])
        self.assertEqual(unknown["plan"]["assignments"], [])
        self.assertEqual(unstarted["plan"]["assignments"],
                         [{"job": "review/gemini", "route": "gemini"}])
        self.assertEqual(arrived["plan"]["assignments"], [])
        for result, got, planned in [(unknown, 2, 0), (unstarted, 2, 1), (arrived, 3, 0)]:
            brief = demo["team"]["brief"](result)
            self.assertIn(f"Reviews received {got}/3 | New reviews planned {planned}", brief)
            self.assertIn('"codex"  received', brief)
            self.assertIn('"claude"  received', brief)
            pool = result["plan"]["pools"]["codex-week"]
            self.assertEqual(pool["unassigned_pct"], pool["budget_pct"])

    def test_hold_releases_reservations_before_retry(self):
        hold, ready, *_ = demo["replay"]()
        self.assertEqual(hold["waiting"], ["gemini"])
        self.assertIsNone(hold["packet"])
        self.assertEqual(hold["plan"]["assignments"], [])
        for pool in hold["plan"]["pools"].values():
            self.assertEqual(pool["budget_pct"], pool["unassigned_pct"])
        self.assertEqual(hold["plan"]["pools"]["codex-week"]["unassigned_pct"], 0.30)
        self.assertEqual(ready["plan"]["pools"]["codex-week"]["unassigned_pct"], 0.05)
        self.assertNotIn("entries", ready["packet"])

    def test_independent_job_can_use_released_capacity(self):
        data = demo["example"]("team")
        job, = data["jobs"]
        job["costs"].pop("gemini")
        data["jobs"].append(dict(job, id="other", priority=1, costs={"codex": job["costs"]["codex"]}))
        result = demo["team"]["prepare"](demo["example"]("handoff"), data, demo["ROSTER"], CLOCK)
        self.assertEqual(result["status"], "hold")
        self.assertEqual([a["job"] for a in result["plan"]["assignments"]], ["other"])

    def test_no_proposal_until_verified_and_no_replay_duplicate(self):
        _, _, partial, pending, checked, updated, repeat = demo["replay"]()
        for result, status in ((partial, "incomplete"), (pending, "needs_verification")):
            self.assertEqual(result["review"]["status"], status)
            self.assertIsNone(result["proposal"])
        self.assertIn("15", checked["proposal"]["text"])
        self.assertEqual(updated["entries"][-1]["state"], "proposed")
        self.assertIsNone(repeat["proposal"])
        self.assertTrue(demo["handoff"]("resume", updated)["entries"][0]["stale"])
        self.assertEqual(demo["handoff"]("blind", updated),
                         demo["handoff"]("blind", demo["example"]("handoff")))

    def test_unusable_usage_and_ambiguous_billing_are_rejected(self):
        folder = ROOT / "skills/quota-aware-dispatch/scripts"
        bucket = dict(window="weekly", remaining_fraction=0.82, reset_time="2030-05-01T20:00:00Z")
        source = dict(command=dict(data=dict(groups=[dict(name="Gemini Models", buckets=[bucket])])))
        cmd = [sys.executable, "-B", str(folder / "normalize.py"), "agy", "--observed-at", CLOCK]
        def invoke(args, text):
            return subprocess.run(args, input=text, capture_output=True, text=True, timeout=10)
        self.assertEqual(invoke(cmd, json.dumps(source)).returncode, 0)
        self.assertEqual(invoke(cmd, json.dumps(dict(source, status="FAILED"))).returncode, 2)
        bucket["disabled"] = True
        self.assertEqual(invoke(cmd, json.dumps(source)).returncode, 2)
        text = json.dumps(demo["example"]("team")).replace(
            '"subscription_only": true', '"subscription_only": false, "subscription_only": true', 1)
        args = [sys.executable, "-B", str(folder / "dispatch.py"), "-", "--at", CLOCK]
        self.assertEqual(invoke(args, text).returncode, 2)
