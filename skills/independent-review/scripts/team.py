#!/usr/bin/env python3
"""Combine the three sibling skills locally. No model calls or writes."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import sys
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ["codex", "claude", "gemini"]


def load_skill(name, script):
    return run_path(str(ROOT / name / "scripts" / (script + ".py")))


def check_request(case, request, required):
    result = load_skill("independent-review", "review")["review"](request)
    if any(case[k] != request[k] for k in ("case", "revision")):
        raise ValueError("case or revision mismatch")
    if request["required"] != required:
        raise ValueError("reviewer roster differs from the agreed roster")
    return result


def check_saved(saved, packet):
    if saved.get("status") != "ready" or saved.get("packet") != packet:
        raise ValueError("expected a saved ready plan with the same question and evidence")
    return saved["request"]


def prepare(case, snapshot, required, at=None, resume=None, unstarted=()):
    handoff = load_skill("shared-handoff", "handoff")["handoff"]
    dispatch = load_skill("quota-aware-dispatch", "dispatch")
    packet = handoff("blind", case)
    request = dict(case=case["case"], revision=case["revision"], required=list(required),
                   receipts=[], decisions=[])
    if resume is not None:
        request = deepcopy(check_saved(resume, packet))
    elif unstarted:
        raise ValueError("--unstarted needs --resume")
    missing = check_request(case, request, required)["missing"]
    if len(set(unstarted)) != len(unstarted) or not set(unstarted).issubset(missing):
        raise ValueError("only name missing reviewers once")
    # A missing receipt alone never proves a worker did not start.
    uncertain = resume is not None and set(unstarted) != set(missing)
    jobs = snapshot["jobs"]
    targets = [job for job in jobs if job["id"] == "review"]
    if len(targets) != 1:
        raise ValueError("expected exactly one review job")
    job = targets[0]
    names = {name: "review/" + name for name in missing}
    reserved = {"review/" + r for r in required}
    if any(other["id"] in reserved for other in jobs):
        raise ValueError("reviewer job ID already in use")
    split = []
    if not uncertain:
        for name, key in names.items():
            split.append({**job, "id": key, "costs": {name: job["costs"].get(name)}})
    i = jobs.index(job)
    now = dispatch["instant"](at) if at else datetime.now(timezone.utc)
    plan = dispatch["plan"]({**snapshot, "jobs": jobs[:i] + split + jobs[i + 1:]}, now)
    assigned = {row["job"] for row in plan["assignments"]}
    if not missing:
        return dict(status="collected", waiting=[], plan=plan, packet=None, request=request)
    waiting = [r for r in missing if names[r] not in assigned]
    if uncertain:
        for r in missing:
            reason = "review group on hold" if r in unstarted else "start state unconfirmed"
            plan["held"].append({"job": names[r], "reason": reason})
    elif waiting and len(waiting) < len(missing):
        # No reviewer starts on hold. Replan unrelated work without phantom reservations.
        reasons = {x["job"]: x["reason"] for x in plan["held"]}
        plan = dispatch["plan"]({**snapshot, "jobs": jobs[:i] + jobs[i + 1:]}, now)
        for key in names.values():
            plan["held"].append({"job": key, "reason": reasons.get(key, "review group on hold")})
    return dict(status="hold" if waiting else "ready", waiting=waiting,
                plan=plan, packet=None if waiting else packet, request=request)


def finish(case, request, required, resume=None):
    handoff = load_skill("shared-handoff", "handoff")["handoff"]
    packet = handoff("blind", case)
    result = check_request(case, request, required)
    if resume is not None:
        saved = check_saved(resume, packet)
        previous = check_request(case, saved, required)
        if any(receipt not in request["receipts"] for receipt in saved["receipts"]):
            raise ValueError("a saved first pass is missing or changed")
        # A later reviewer can reuse an issue ID for a claim the writer hasn't checked.
        prior = {issue["id"]: issue for issue in previous["issues"]}
        for issue in result["issues"]:
            old = prior.get(issue["id"])
            if not old or issue["status"] == "unresolved":
                continue
            if issue["status"] != old["status"] or issue["basis"] != old["basis"]:
                continue
            known = {c["claim"] for c in old["claims"]}
            if any(c["claim"] not in known for c in issue["claims"]):
                raise ValueError(f"new claim for {issue['id']}: recheck the basis or leave unresolved")
    proposed = None
    if result["status"] == "reviewed":
        outcomes = [f"{issue['id']} {issue['status']} ({issue['basis']})"
                    for issue in sorted(result["issues"], key=lambda row: row["id"])]
        entry = dict(id=f"review-{len(case['entries']) + 1}", revision=case["revision"],
                     state="proposed", text=" | ".join(outcomes) or "No issues reported.",
                     source=f"Review {case['case']} at {case['revision']} by {', '.join(required)}")
        # A replay of the same proposal must not append another copy.
        if any(all(item.get(k) == entry[k] for k in ("revision", "text", "source"))
               for item in case["entries"]):
            return {"review": result, "proposal": None}
        used = {item["id"] for item in case["entries"]}
        while entry["id"] in used:
            entry["id"] += "-next"
        proposed = handoff("record", case, entry)["entries"][-1]
    return {"review": result, "proposal": proposed}


def brief(result):
    """Show the review portion of a plan without exposing the review material."""
    request = result["request"]
    names = request["required"]
    received = {row["reviewer"] for row in request["receipts"]}
    planned = {row["job"] for row in result["plan"]["assignments"]}
    held = {row["job"]: row["reason"] for row in result["plan"]["held"]}
    count = sum("review/" + name in planned for name in names)
    rows = [f"Reviews received {len(received)}/{len(names)} | New reviews planned {count}"]
    for name in names:
        job = "review/" + name
        if name in received:
            state = "received"
        elif job in planned:
            state = "planned"
        elif held.get(job) == "start state unconfirmed":
            state = "check original run"
        else:
            state = "on hold"
        rows.append(f"  {json.dumps(name, ensure_ascii=False)}  {state}")
    rows.append({
        "hold": "Wait. Check the full plan before starting any reviews.",
        "ready": "Plan only. No reviews launched.",
        "collected": "All replies received. Verify the evidence before deciding.",
    }[result["status"]])
    return "\n".join(rows)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "finish"])
    parser.add_argument("case")
    parser.add_argument("input", help="quota snapshot for plan, review request for finish")
    parser.add_argument("--required", nargs="+", default=DEFAULT)
    parser.add_argument("--at", help="plan only, fixed time for examples")
    parser.add_argument("--resume", help="saved ready plan with original packet and updated request")
    parser.add_argument("--brief", action="store_true",
                        help="plan --resume only, print review progress instead of the full JSON")
    parser.add_argument("--unstarted", nargs="+", default=[],
                        help="plan only, missing reviewers verified never to have started")
    args = parser.parse_args()
    if args.action == "finish" and args.brief:
        parser.error("--brief applies to plan only")
    if args.brief and not args.resume:
        parser.error("--brief needs --resume with your saved plan and returned receipts")
    if args.action == "finish" and args.at is not None:
        parser.error("--at applies to plan only")
    if args.action == "finish" and args.unstarted:
        parser.error("--unstarted applies to plan only")
    if [args.case, args.input, args.resume].count("-") > 1:
        parser.error("only one input may use stdin")
    try:
        read = load_skill("shared-handoff", "handoff")["read_json"]
        case, data = read(args.case), read(args.input)
        saved = read(args.resume) if args.resume is not None else None
        if args.resume and not isinstance(saved, dict):
            raise ValueError("expected a saved plan object")
        if args.action == "plan":
            result = prepare(case, data, args.required, args.at, saved, args.unstarted)
            if args.brief:
                print(brief(result))
                return
        else:
            result = finish(case, data, args.required, saved)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except OSError:
        parser.error("check input files and sibling skill installation")
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "invalid input structure")


if __name__ == "__main__":
    main()
