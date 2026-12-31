#!/usr/bin/env python3
"""Plan one batch from subscription readings. No network, storage or task execution."""
import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from itertools import groupby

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
        # A one-point move on an integer meter can just cross a display boundary.
        if drop == 1 and float(start).is_integer() and float(pool["remaining_pct"]).is_integer():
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


def capabilities(labels):
    if not isinstance(labels, list) or not all(
            isinstance(label, str) and label and label == label.strip() for label in labels):
        raise ValueError("capabilities must be a list of trimmed names")
    return frozenset(labels)


def plan(data, now):
    if now.tzinfo is None:
        raise ValueError("clock needs a timezone")
    now = now.astimezone(UTC)
    pools, routes, jobs = data["pools"], data["routes"], data["jobs"]
    if not isinstance(pools, dict) or not isinstance(routes, dict) or not isinstance(jobs, list):
        raise ValueError("expected pools and routes as maps and jobs as a list")
    # A stale ready flag cannot override evidence that the original run exists.
    jobs = [dict(j, state="unknown") if j.get("state") == "ready"
            and (j.get("run_id") or j.get("turn_id")) else j for j in jobs]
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

    declared = data.get("route_capabilities", {})
    if not isinstance(declared, dict):
        raise ValueError("route_capabilities must be a map")
    offered = {r: capabilities(tags) for r, tags in declared.items()}
    needed = {j["id"]: capabilities(j.get("requires", [])) for j in jobs}

    report, hours, free = {}, {}, {}
    for key, pool in pools.items():
        error = inspect_pool(pool, now)
        if error:
            report[key] = {"blocked": error}
            continue
        hours[key] = (instant(pool["reset_at"]) - now).total_seconds() / 3600
    interval = min((cadence(h) for k, h in hours.items()
                    if pools[k]["kind"] == "weekly"), default=240)
    # Exclude watched-only and depleted windows from this batch's spending clock.
    def above_reserve(k):
        if k not in hours:
            return False
        floor = band(hours[k])[1]
        if pools[k]["kind"] == "weekly":
            floor = max(floor, 2)
        return pools[k]["remaining_pct"] - pools[k]["pending_pct"] > floor

    def route_problem(name, costs, job):
        if "mac_pressure" in data and data["mac_pressure"] != 1:
            if data.get("route_execution", {}).get(name) != "hosted":
                return "local execution unavailable"
        if tiers.get(name, 0) < job.get("min_tier", 0):
            return "tier unknown or below minimum"
        if not needed[job["id"]].issubset(offered.get(name, ())):
            return "required capability missing or unknown"
        keys = routes.get(name)
        if (not isinstance(keys, list) or not keys or not isinstance(costs, dict)
                or len(set(keys)) != len(keys) or set(keys) != set(costs)):
            return "route or cost coverage incomplete"
        if any(points(costs[k]) == 0 for k in keys):
            return "zero estimate"
        return None

    active = set()
    for job in jobs:
        if job.get("state") != "ready":
            continue
        for route, costs in job["costs"].items():
            if route_problem(route, costs, job) is None and all(above_reserve(k) for k in routes[route]):
                active.update(routes[route])
    budget_minutes = min((cadence(hours[k]) for k in active
                          if pools[k]["kind"] == "weekly"), default=interval)
    for k, h in hours.items():
        pool = pools[k]
        left, pending = pool["remaining_pct"], pool["pending_pct"]
        reserve = band(h)[1]
        cap = max(0, left - reserve)
        result = report[k] = {"reserve_pct": reserve}
        if pool["kind"] == "weekly":
            target = max(0, left - 2) / h
            minutes = budget_minutes if k in active else interval
            cap = min(cap, target * min(h, minutes / 60))
            result.update(target_pct_per_hour=round(target, 6), pace=pace(pool))
        free[k] = max(0, cap - pending)
        result["budget_pct"] = round(free[k], 6)

    def evaluate(name, costs, job):
        error = route_problem(name, costs, job)
        if error:
            return None, error
        keys = routes[name]
        optional = job.get("essential") is not True
        capacity, weekly_hours = [], []
        for key in keys:
            if key not in free:
                return None, f"{key} unavailable"
            cost = points(costs[key])
            if not cost or free[key] <= 0 or (cost > free[key] and not math.isclose(cost, free[key], rel_tol=1e-12)):
                return None, f"{key} insufficient or zero estimate"
            capacity.append(free[key] / cost)
            if pools[key]["kind"] == "weekly":
                if optional and report[key]["pace"] == "essentials_only":
                    return None, f"{key} above target pace"
                weekly_hours.append(hours[key])
        # Compare capacity in equivalent jobs. Never add points from different windows.
        if not weekly_hours:
            return None, "no weekly budget"
        return (min(capacity), -min(weekly_hours)), None

    def options(job, largest):
        eligible = 0
        if job.get("state") == "ready":
            for route, costs in job["costs"].items():
                _, error = evaluate(route, costs, job)
                if error is None:
                    eligible += 1
                    for k, cost in costs.items():
                        largest[k] = max(largest.get(k, 0), cost)
        return eligible

    def ordered_jobs():
        by_priority = sorted(jobs, key=lambda j: -j["priority"])
        for _, group in groupby(by_priority, key=lambda j: j["priority"]):
            remaining = {j["id"]: j for j in group}
            while remaining:
                largest = {}
                order = sorted(remaining, key=lambda jid: options(remaining[jid], largest))
                for jid in order:
                    yield remaining.pop(jid)
                    # Budgets only fall. Resort when a previously viable option may no longer fit.
                    if any(free[k] < cost for k, cost in largest.items()):
                        break

    assignments, held = [], []
    for job in ordered_jobs():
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
    result = {"check_minutes": round(interval, 6),
              "next_check": (now + timedelta(minutes=interval)).isoformat(),
              "pools": report, "assignments": assignments, "held": held}
    if budget_minutes > interval:
        result["budget_until"] = (now + timedelta(minutes=budget_minutes)).isoformat()
    # Zero actual balance and a spent interval allowance are different signals.
    exhausted = {}
    for route, keys in routes.items():
        if not isinstance(keys, list) or not all(k in hours for k in keys):
            continue
        resets = [instant(pools[k]["reset_at"]) for k in keys if pools[k]["remaining_pct"] == 0]
        if resets:
            exhausted[route] = max(resets).isoformat()
    if exhausted:
        result["exhausted_resets"] = exhausted
    return result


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
