from datetime import datetime, timedelta, timezone
from pathlib import Path
from runpy import run_path
from unittest import TestCase

monitor = run_path(str(Path(__file__).resolve().parents[1] /
                       "skills/ai-quota-reset-monitor/scripts/quota.py"))
NOW = datetime(2031, 1, 1, tzinfo=timezone.utc)


def after(seconds):
    return (NOW + timedelta(seconds=seconds)).isoformat()


class MonitorTests(TestCase):
    def test_age_with_offset_boundary_and_original_timestamp(self):
        for age, expected in ((-1, None), (0, 67), (900, 67), (901, None)):
            data = {"rate_limits": {"five_hour": {"used_percentage": 33, "resets_at": after(1200)}},
                    "observed_at": after(-age)}
            out = monitor["snapshot"]("claude", data, NOW)
            row = out["windows"]["5h"]
            self.assertEqual(row and row["remaining_pct"], expected)
            self.assertEqual(out.get("observed_at"), data["observed_at"])

    def test_disabled_is_not_a_valid_balance(self):
        for flag, pct in ((False, 80), (True, None), (None, None), (0, None)):
            item = dict(disabled=flag, remaining_fraction=0.8, reset_time=after(150), window="5h")
            groups = [dict(name="Gemini Models", buckets=[item])]
            out = monitor["snapshot"]("agy", dict(status="SUCCESS", command={"data": {"groups": groups}}), NOW)
            row = out["windows"]["5h"]
            self.assertEqual(row and row["remaining_pct"], pct)

    def test_zero_is_visible_and_expired_is_unknown(self):
        data = {"rateLimitsByLimitId":{"codex":{
            "primary": dict(windowDurationMins=10080, usedPercent=100, resetsAt=after(60)),
            "secondary": dict(windowDurationMins=300, usedPercent=0, resetsAt=after(0))}},
            "rateLimitResetCredits":{"availableCount":0}}
        ans = monitor["snapshot"]("codex", data, NOW)
        self.assertEqual(ans["windows"]["weekly"]["remaining_pct"], 0)
        self.assertIsNone(ans["windows"]["5h"])
        self.assertEqual(ans["resets"], 0)
        self.assertNotIn("observed_at", ans)

    def test_readback_keeps_old_credits_out(self):
        data = dict(observed_at=after(-901), rateLimitsByLimitId={"codex":{}},
                    rateLimitResetCredits={"availableCount":2})
        self.assertIsNone(monitor["snapshot"]("codex", data, NOW).get("resets"))
        for stamp in [None, "2031-01-01T00:00:00"]:
            data["observed_at"] = stamp
            with self.assertRaises(ValueError):
                monitor["snapshot"]("codex", data, NOW)

    def test_no_duplicate_reminders(self):
        cards = [dict(key="a", available=True, expires_at=after(3600), sent=[72]),
                 dict(key="b", available=True, expires_at=after(60), sent=[24]),
                 dict(key="c", available=True, expires_at=after(-1))]
        self.assertEqual(monitor["review"]({"cards":cards}, NOW)["alerts"], [["a",24]])

    def test_timestamps_required_for_comparisons(self):
        row = dict(reset_at=after(10), remaining_pct=12)
        for observed in (None, after(-901), after(1)):
            current = dict(row, observed_at=observed)
            x = monitor["review"]({"current":{"x":current}},NOW)
            self.assertEqual(x["unknown"], ["x"])
        row["observed_at"] = after(0)
        old = dict(row,observed_at=after(-7200),remaining_pct=15)
        result = monitor["review"]({"previous":{"x":old},"current":{"x":row}},NOW)
        self.assertEqual((result["unknown"],result["rebase"]),([],[]))
        old["observed_at"] = after(0)
        self.assertEqual(monitor["review"]({"previous":{"x":old},"current":{"x":row}},NOW)["rebase"],["x"])

    def test_unknown_credit_cannot_look_like_none(self):
        out = monitor["review"]({"cards":[{"key":"x","expires_at":after(300)},
                                        {"key":"y","available":False}]}, NOW)
        self.assertEqual(out["unknown_availability"],["x"])
        self.assertEqual(out["alerts"],[])

    def test_missing_time_and_error_response(self):
        out = monitor["snapshot"]("claude", {"rate_limits":{}},NOW)
        self.assertEqual(out["freshness"],"unverified")
        with self.assertRaises(ValueError):
            monitor["snapshot"]("claude", {"error":"not available"}, NOW)

    def test_unsupported_window_is_ignored_without_poisoning_other_buckets(self):
        readings=[dict(window=window,reset_time=after(5),remaining_fraction=0.7)
                  for window in ("5h","daily")]
        data={"status":"SUCCESS","command":{"data":{"groups":[{"name":"Gemini Models","buckets":readings}]}}}
        result=monitor["snapshot"]("agy",data,NOW)
        self.assertEqual(result["windows"]["5h"]["remaining_pct"],70)
        self.assertEqual(result["unsupported_windows"],1)
        self.assertIsNone(result["windows"]["weekly"])
