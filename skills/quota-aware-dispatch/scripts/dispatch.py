#!/usr/bin/env python3
"""Plan one batch from subscription readings. No network, storage or task execution."""
import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
# Hours remaining, reserve in percentage points, check interval in minutes.
BANDS = [(4, 1, 15), (12, 3, 30), (24, 5, 60), (48, 7, 120), (math.inf, 10, 240)]


def instant(value):
    if not isinstance(value, str):
        raise ValueError("expected a timestamp with a timezone")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("missing timezone")
    return dt.astimezone(UTC)


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def points(value):
    if type(value) not in (float, int) or not 0 <= value <= 100:
        raise ValueError("expected 0 to 100 points")
    return value


def band(hours):
    return next(row for row in BANDS if hours <= row[0])


def cadence(hours):
    # Stop at a band edge if a full interval would skip it.
    edge = max([0] + [limit for limit, _, _ in BANDS if limit < hours])
    return min(band(hours)[2], (hours - edge) * 60)


def pace(pool):
    """Use observations only for the same quota key, account label and reset."""
    prev = pool.get("previous")
    if not isinstance(prev, dict) or not pool.get("scope") or prev.get("scope") != pool["scope"]:
        return "baseline"
    try:
        reset = instant(pool["reset_at"])
        if instant(prev["reset_at"]) != reset:
            return "baseline"
        at = instant(prev["observed_at"])
        elapsed = (instant(pool["observed_at"]) - at).total_seconds()
        start = points(prev["remaining_pct"])
        drop = start - pool["remaining_pct"]
        if elapsed <= 0 or drop <= 0 or start <= 2:
            return "baseline"
        ratio = drop / elapsed * (reset - at).total_seconds() / (start - 2)
    except (KeyError, ValueError, TypeError, OverflowError):
        return "baseline"
    if ratio < 0.5:
        return "expand"
    if ratio < 0.8:
        return "add"
    if ratio <= 1.1:
        return "steady"
    return "reduce" if ratio <= 1.3 else "essentials_only"


def inspect_pool(pool, now):
    if not isinstance(pool, dict) or pool.get("kind") not in ("weekly", "short"):
        return "unknown window"
    try:
        observed = instant(pool["observed_at"])
        reset = instant(pool["reset_at"])
        points(pool["remaining_pct"])
        points(pool["pending_pct"])
    except (KeyError, TypeError, ValueError, OverflowError):
        return "missing or invalid quota"
    if reset <= now:
        return "reset passed; refresh"
    if not timedelta(0) <= now - observed <= timedelta(minutes=15):
        return "stale or future reading"
    if pool.get("subscription_only") is not True:
        return "billing unconfirmed"
    return None


def plan(data, now):
    if now.tzinfo is None:
        raise ValueError("clock needs a timezone")
    now = now.astimezone(UTC)
    pools, routes, jobs = data["pools"], data["routes"], data["jobs"]
    if not isinstance(pools, dict) or not isinstance(routes, dict) or not isinstance(jobs, list):
        raise ValueError("expected pools and routes as maps and jobs as a list")
    ids = [j["id"] for j in jobs]
    if any(not isinstance(i, str) or not i.strip() for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("job IDs must be unique nonempty strings")
    if any(type(j.get("priority")) is not int for j in jobs):
        raise ValueError("integer priorities required")

    tiers = data.get("route_tiers", {})
    if not isinstance(tiers, dict) or any(type(t) is not int or t <= 0 for t in tiers.values()):
        raise ValueError("route tiers must be positive integers")
    if any("min_tier" in j and (type(j["min_tier"]) is not int or j["min_tier"] <= 0)
           for j in jobs):
        raise ValueError("minimum tiers must be positive integers")

    report, hours, free = {}, {}, {}
    for key, pool in pools.items():
        error = inspect_pool(pool, now)
        if error:
            report[key] = {"blocked": error}
            continue
        hours[key] = (instant(pool["reset_at"]) - now).total_seconds() / 3600
    interval = min((cadence(h) for k, h in hours.items()
                    if pools[k]["kind"] == "weekly"), default=240)
    for k, h in hours.items():
        pool = pools[k]
        left, pending = pool["remaining_pct"], pool["pending_pct"]
        reserve = band(h)[1]
        cap = max(0, left - reserve)
        result = report[k] = {"reserve_pct": reserve}
        if pool["kind"] == "weekly":
            target = max(0, left - 2) / h
            cap = min(cap, target * min(h, interval / 60))
            result.update(target_pct_per_hour=round(target, 6), pace=pace(pool))
        free[k] = max(0, cap - pending)
        result["budget_pct"] = round(free[k], 6)

    def evaluate(name, costs, job):
        if tiers.get(name, 0) < job.get("min_tier", 0):
            return None, "tier unknown or below minimum"
        optional = job.get("essential") is not True
        keys = routes.get(name)
        if (not isinstance(keys, list) or not keys or not isinstance(costs, dict)
                or len(set(keys)) != len(keys) or set(keys) != set(costs)):
            return None, "route or cost coverage incomplete"
        weekly = []
        for key in keys:
            if key not in free:
                return None, f"{key} unavailable"
            cost = points(costs[key])
            if not cost or free[key] <= 0 or (cost > free[key] and not math.isclose(cost, free[key], rel_tol=1e-12)):
                return None, f"{key} insufficient or zero estimate"
            if pools[key]["kind"] == "weekly":
                if optional and report[key]["pace"] == "essentials_only":
                    return None, f"{key} above target pace"
                weekly.append(free[key] / cost)
        # Compare capacity in equivalent jobs. Never add points from different windows.
        if not weekly:
            return None, "no weekly budget"
        return (min(weekly), -min(hours[k] for k in keys if pools[k]["kind"] == "weekly")), None

    def order(job):
        # Protect constrained jobs at the same priority. Re-evaluate after each award.
        eligible = 0
        if job.get("state") == "ready":
            for route, costs in job["costs"].items():
                _, error = evaluate(route, costs, job)
                eligible += error is None
        return -job["priority"], eligible

    assignments, held = [], []
    for job in sorted(jobs, key=order):
        jid = job["id"]
        if job.get("state") != "ready":
            held.append({"job": jid, "reason": "not ready"})
            continue
        candidates, why = {}, {}
        for name, costs in job["costs"].items():
            score, error = evaluate(name, costs, job)
            if error:
                why[name] = error
            else:
                candidates[name] = score
        if not candidates:
            held.append({"job": jid, "reason": why or "no eligible route"})
            continue
        winner = max(sorted(candidates), key=candidates.get)
        for key, cost in job["costs"][winner].items():
            free[key] = max(0, free[key] - cost)
        assignments.append({"job": jid, "route": winner})

    for key, amount in free.items():
        report[key]["unassigned_pct"] = round(amount, 6)
    return {"check_minutes": round(interval, 6),
            "next_check": (now + timedelta(minutes=interval)).isoformat(),
            "pools": report, "assignments": assignments, "held": held}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", help="JSON file or - for stdin")
    parser.add_argument("--at", help="explicit time for deterministic replay only")
    args = parser.parse_args()
    try:
        if args.snapshot == "-":
            data = json.load(sys.stdin, object_pairs_hook=unique_fields)
        else:
            with open(args.snapshot, encoding="utf-8") as file:
                data = json.load(file, object_pairs_hook=unique_fields)
        now = instant(args.at) if args.at else datetime.now(UTC)
        print(json.dumps(plan(data, now), indent=2, ensure_ascii=False, allow_nan=False))
    except (ValueError, TypeError, KeyError, OSError, AttributeError, OverflowError) as exc:
        parser.error(f"check snapshot and timestamps ({type(exc).__name__})")


if __name__ == "__main__":
    main()
