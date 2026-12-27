#!/usr/bin/env python3
"""Read a quota report from stdin. Emit only supported window data, never raw input."""
import argparse
import json
import sys
from datetime import datetime
from dispatch import UTC, instant, points, unique_fields


def normalize(source, raw, observed_at):
    observed = instant(observed_at).isoformat()
    pools = {}

    def add(label, kind, left, reset):
        if label in pools:
            raise ValueError("ambiguous duplicate window")
        pools[label] = dict(kind=kind, remaining_pct=round(points(left), 8),
                            observed_at=observed, reset_at=reset.isoformat(),
                            pending_pct=None, subscription_only=None)

    if source == "codex":
        record = raw["rateLimitsByLimitId"]["codex"]
        for field in ("primary", "secondary"):
            item = record.get(field)
            if item is None:
                continue
            kind = {300: "short", 10080: "weekly"}[item["windowDurationMins"]]
            if type(item["resetsAt"]) not in (int, float):
                raise ValueError("expected seconds")
            add("codex-" + kind, kind, 100 - points(item["usedPercent"]),
                datetime.fromtimestamp(item["resetsAt"], UTC))
    elif source == "agy":
        if "status" in raw and raw["status"] != "SUCCESS":
            raise ValueError("unsuccessful usage read")
        groups = raw["command"]["data"]["groups"]
        match, = [g for g in groups if g.get("name") == "Gemini Models"]
        for bucket in match["buckets"]:
            if bucket.get("disabled", False) is not False:
                raise ValueError("disabled or uncertain quota window")
            kind = {"5h": "short", "weekly": "weekly"}[bucket["window"]]
            frac = points(bucket["remaining_fraction"])
            if frac > 1:
                raise ValueError("expected a fraction")
            add("agy-" + kind, kind, frac * 100, instant(bucket["reset_time"]))
    elif source in ("claude", "gemini-app"):
        # Structured transcription from a visible usage panel. Explicit extra weeklies
        # let a specialist share the overall cap while retaining its own limit.
        for key, item in raw.items():
            kind = {"5h": "short", "current": "short", "weekly": "weekly",
                    "specialist_weekly": "weekly"}[key]
            add(source + "-" + key, kind, 100 - points(item["used_pct"]),
                instant(item["reset_at"]))
    if not pools:
        raise ValueError("no compatible windows")
    return pools


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["codex", "agy", "claude", "gemini-app"])
    parser.add_argument("--observed-at", required=True, help="actual capture time with offset")
    args = parser.parse_args()
    try:
        pools = normalize(args.source, json.load(sys.stdin, object_pairs_hook=unique_fields), args.observed_at)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError):
        parser.error("invalid or unsupported snapshot; check source, windows and timestamps")
    print(json.dumps({"pools": pools}, indent=2))


if __name__ == "__main__":
    main()
