#!/usr/bin/env python3
"""Install QuantaOrbit skills locally. No model calls or account changes."""
import argparse
from pathlib import Path
import shutil
from runpy import run_path

FILES = {
    "quota-aware-dispatch": ["references/inputs.md", "scripts/dispatch.py", "scripts/normalize.py"],
    "independent-review": ["scripts/review.py", "scripts/team.py"],
    "shared-handoff": ["scripts/handoff.py"],
}


def plan(dest, names):
    src = Path(__file__).resolve().parent / "skills"
    pending = []
    for name in dict.fromkeys(names or FILES):
        if name not in FILES:
            raise ValueError("unknown skill " + name)
        target = dest / name
        files = ["SKILL.md", "agents/openai.yaml", *FILES[name]]
        if target.exists() or target.is_symlink():
            if all((target / f).is_file() and (target / f).read_bytes() ==
                   (src / name / f).read_bytes() for f in files):
                continue
            raise ValueError(f"{target} exists with different files, choose a new directory")
        pending.append((name, files))
    return pending


def copy_files(dest, pending):
    src = Path(__file__).resolve().parent / "skills"
    for name, files in pending:
        target = dest / name
        target.mkdir(parents=True)
        for file in files:
            (target / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / name / file, target / file)
    return [name for name, _ in pending]


def install(dest, names):
    return copy_files(dest, plan(dest, names))


def setup(home):
    # Codex and Gemini share one user directory. Claude Code has its own.
    hosts = [name for name in ("codex", "gemini", "claude") if shutil.which(name)]
    if not hosts:
        raise ValueError("No supported CLI found on PATH. Use an explicit skills directory.")
    destinations = []
    if "codex" in hosts or "gemini" in hosts:
        destinations.append(home / ".agents/skills")
    if "claude" in hosts:
        destinations.append(home / ".claude/skills")
    # Check every destination before writing to any of them.
    if "gemini" in hosts:
        # An existing Gemini-specific skill must not be silently shadowed.
        plan(home / ".gemini/skills", [])
    plans = [(dest, plan(dest, [])) for dest in destinations]
    print("Detected on PATH:", ", ".join(hosts))
    for dest, pending in plans:
        copied = copy_files(dest, pending)
        if plan(dest, []):
            raise ValueError(f"Incomplete installation in {dest}")
        print("Installed" if copied else "Already installed", "and verified:", dest)
        demo = run_path(str(Path(__file__).with_name("demo.py")), init_globals={"SKILLS": dest})
        *_, checked, _, repeat = demo["replay"]()
        if not checked["proposal"] or repeat["proposal"] is not None:
            raise ValueError(f"Offline handoff failed in {dest}")
        print("Offline demo passed. No model calls.")
    print("Client discovery is still unverified. In a fresh session, look for", ", ".join(FILES))
    for host in hosts:
        command = "/skills list" if host == "gemini" else "/skills"
        print(f"  {host}: {command}")
    print("Cloud dispatch, reviews and account connections were not enabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true",
                        help="install and test all three for this user's detected CLIs")
    parser.add_argument("destination", nargs="?", type=Path)
    parser.add_argument("skills", nargs="*", help="omit for all, or select from " + ", ".join(FILES))
    args = parser.parse_args()
    if args.setup == (args.destination is not None):
        parser.error("choose --setup or an explicit destination")
    try:
        if args.setup:
            setup(Path.home())
        else:
            copied = install(args.destination, args.skills)
            print("Installed " + ", ".join(copied) if copied else "Already installed")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
