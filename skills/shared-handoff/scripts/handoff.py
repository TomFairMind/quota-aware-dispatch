#!/usr/bin/env python3
"""Project a case for a reader or append one decision to a copy of its history."""
import argparse
import json
import sys

PUBLIC = ("case", "revision", "question", "evidence")
ENTRY = {"id", "revision", "state", "text", "source"}


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def active_entries(entries):
    """Replay in append order. Only an accepted replacement retires a decision."""
    active = {}
    seen = set()
    for row in entries:
        if not isinstance(row, dict) or set(row) not in (ENTRY, ENTRY | {"supersedes"}):
            raise ValueError("unexpected or missing entry fields")
        if not all(map(nonempty, row.values())):
            raise ValueError("entry fields must be nonempty strings")
        if row["state"] not in ("proposed", "accepted"):
            raise ValueError("expected proposed or accepted")
        if row["id"] in seen:
            raise ValueError("duplicate entry id")
        seen.add(row["id"])
        target = row.get("supersedes")
        if target is not None and target not in active:
            raise ValueError("supersedes must name an active accepted decision")
        if row["state"] == "accepted":
            if target is not None:
                del active[target]
            active[row["id"]] = row
    return active.values()


def handoff(action, data, entry=None):
    if not isinstance(data, dict) or set(data) != {*PUBLIC, "entries"}:
        raise ValueError("unexpected or missing case fields")
    if not all(nonempty(data[key]) for key in ("case", "revision", "question")):
        raise ValueError("case, revision and question must be nonempty strings")
    if not isinstance(data["evidence"], list) or not all(map(nonempty, data["evidence"])):
        raise ValueError("evidence must be a list of nonempty strings")
    if not isinstance(data["entries"], list):
        raise ValueError("entries must be a list")
    revision = data["revision"]
    if action == "record":
        if not isinstance(entry, dict) or entry.get("revision") != revision:
            raise ValueError("new entry must match the current revision")
        entries = [*data["entries"], entry]
        active_entries(entries)
        # Each validated row contains strings only. Keep the draft independent of both inputs.
        return {**data, "evidence": list(data["evidence"]), "entries": [dict(row) for row in entries]}
    if action not in ("blind", "resume") or entry is not None:
        raise ValueError("only record takes an entry")
    active = active_entries(data["entries"])
    packet = {key: data[key] for key in PUBLIC}
    packet["evidence"] = list(data["evidence"])
    if action == "resume":
        packet["entries"] = [
            {**row, "stale": row["revision"] != revision} for row in active
        ]
    return packet


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def read_json(name):
    if name == "-":
        return json.load(sys.stdin.buffer, object_pairs_hook=unique_fields)
    with open(name, encoding="utf-8-sig") as stream:
        return json.load(stream, object_pairs_hook=unique_fields)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("blind", "resume", "record"))
    parser.add_argument("input", help="case JSON file or - for stdin")
    parser.add_argument("entry", nargs="?", help="new entry JSON file or - for stdin")
    args = parser.parse_args()
    if (args.action == "record") != (args.entry is not None):
        parser.error("record requires an entry file, blind and resume take only a case")
    if args.input == args.entry == "-":
        parser.error("only one input can use stdin")
    try:
        data = read_json(args.input)
        entry = read_json(args.entry) if args.entry is not None else None
        print(json.dumps(handoff(args.action, data, entry), indent=2, ensure_ascii=False))
    except OSError:
        parser.error("cannot read input")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
