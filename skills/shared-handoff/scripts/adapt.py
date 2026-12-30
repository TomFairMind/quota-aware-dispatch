#!/usr/bin/env python3
"""Personal list order from confirmed choices. Pure local calculation, no persistence."""
import json
from pathlib import Path
from runpy import run_path
import sys

read_json = run_path(str(Path(__file__).with_name("handoff.py")))["read_json"]
ORDERS = ("original", "group", "open_first")
MODES = ("fixed", "suggest", "auto")


def require(ok):
    if not ok:
        raise ValueError("check the local profile, scope, action and list")


def label(x):
    return isinstance(x, str) and 0 < len(x.strip()) <= 96


def options(rows):
    # Move whole rows only. Missing metadata makes that method unavailable.
    require(isinstance(rows, list) and all(isinstance(r, dict) and label(r.get("id")) for r in rows))
    ids = [r["id"] for r in rows]
    require(len(ids) == len(set(ids)))
    choices = {"original": ids}
    if all(label(r.get("group")) for r in rows):
        groups = {}
        for r in rows:
            groups.setdefault(r["group"], []).append(r["id"])
        choices["group"] = [i for group in groups.values() for i in group]
    if all(type(r.get("done")) is bool for r in rows):
        choices["open_first"] = [r["id"] for r in sorted(rows, key=lambda r: r["done"])]
    return choices


def adapt(owner, context, profile, action, **data):
    """The host supplies current local identity and context, never an incoming card."""
    require(label(owner) and label(context))
    if profile is None:
        profile = dict(owner=owner, context=context, mode="fixed", order="original",
                       previous=None, learned=False, candidate=None, last=0)
    require(isinstance(profile, dict) and set(profile) == {
        "owner", "context", "mode", "order", "previous", "learned", "candidate", "last"})
    p = profile.copy()
    require(p["owner"] == owner and p["context"] == context)
    require(p["mode"] in MODES and p["order"] in ORDERS and type(p["last"]) is int and p["last"] >= 0)
    require(p["previous"] in (None, *ORDERS) and p["candidate"] in (None, *ORDERS))
    require(type(p["learned"]) is bool)
    require(not p["learned"] or (p["mode"] == "auto" and p["previous"] is not None))
    require(p["candidate"] is None or p["mode"] == "auto")
    order = p["order"]

    def result(status, **extra):
        return dict(profile=p, status=status, **extra)

    def change(choice, mode):
        if choice != order:
            p["previous"] = order
        p.update(order=choice, mode=mode, learned=mode == "auto", candidate=None)

    if action == "choose":
        require(set(data) == {"order"} and data["order"] in ORDERS)
        change(data["order"], "fixed")
        return result("fixed")
    if action == "mode":
        require(set(data) == {"mode"} and data["mode"] in MODES)
        if p["mode"] != data["mode"]:
            p.update(mode=data["mode"], learned=False, candidate=None)
        return result("mode_set")
    if action == "undo":
        require(not data)
        p.update(order=p["previous"] or order, previous=None, learned=False,
                 mode="fixed", candidate=None)
        return result("fixed")
    if action == "view":
        require(set(data) == {"rows"})
        choices = options(data["rows"])
        # Return positions by ID, never copies of private row contents.
        if order not in choices:
            return result("missing_fields", ids=choices["original"])
        return result("view", ids=choices[order])

    require(action == "feedback" and set(data) == {"rows","preferred","confirmed","event"})
    if data["confirmed"] is not True:
        return result("ignored")
    require(type(data["event"]) is int and data["event"] > 0)
    # event is the original list sequence, never a new number for a replay or edit.
    if data["event"] <= p["last"]:
        return result("already_seen")
    choices = options(data["rows"])
    selected = data["preferred"]
    require(isinstance(selected, list) and all(label(i) for i in selected)
            and sorted(selected) == sorted(choices["original"]))
    p["last"] = data["event"]
    # Remember just the sequence number so replaying a correction made while
    # learning was off cannot turn it into evidence after a mode change.
    if p["mode"] == "fixed":
        return result("ignored")
    matches = [name for name, ids in choices.items() if ids == selected]
    if order not in choices or choices[order] == selected or len(matches) != 1:
        p["candidate"] = None
        return result("no_clear_gain")
    winner, = matches
    if p["mode"] == "suggest":
        return result("suggest", suggestion=winner)
    # One correction can reverse an automatic change, never a manual choice.
    if p["learned"] and winner == p["previous"]:
        p.update(order=winner, previous=None, learned=False, mode="fixed", candidate=None)
        return result("restored")
    if p["candidate"] != winner:
        p["candidate"] = winner
        return result("trial")
    change(winner, "auto")
    return result("adapted")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        request = read_json("-")
        print(json.dumps(adapt(**request), ensure_ascii=False, indent=2))
    except (ValueError, TypeError, OSError):
        sys.exit("No update. Check the local profile, scope, action and list.")
