#!/usr/bin/env python3
"""Install AwakeMesh skills locally. No model calls or account changes."""
import argparse
import hashlib
from pathlib import Path
import platform
from runpy import run_path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import uuid

FILES = {
    "quota-aware-dispatch": ["references/inputs.md", "scripts/dispatch.py", "scripts/normalize.py"],
    "independent-review": ["scripts/review.py", "scripts/team.py"],
    "shared-handoff": ["scripts/handoff.py", "scripts/share.py", "people.md",
                       "scripts/adapt.py", "preferences.md"],
}


APP_NAME = "AI Quota.app"
APP_VERSION = "0.1.2"
APP_URL = ("https://github.com/TomFairMind/ai-quota-mac/releases/download/"
           f"v{APP_VERSION}/AI-Quota-macOS-arm64-preview.zip")
APP_SHA256 = "09e032e90fe8fb8fdf32911f2f42a4250fa0b4dcb4aac7525cc7f6f793bed1bb"
APP_GUIDE = "https://github.com/TomFairMind/ai-quota-mac"


def supports_ai_quota():
    if sys.platform != "darwin":
        return False
    major = platform.mac_ver()[0].split(".")[0]
    if not major.isdigit() or int(major) < 13:
        return False
    if platform.machine() == "arm64":
        return True
    # Python may be running through Rosetta on Apple silicon.
    try:
        return subprocess.check_output(
            ["/usr/sbin/sysctl", "-n", "hw.optional.arm64"], stderr=subprocess.DEVNULL
        ).strip() == b"1"
    except (OSError, subprocess.CalledProcessError):
        return False


def download_ai_quota(archive):
    subprocess.run(["/usr/bin/curl", "-q", "-fsSL", "--proto", "=https",
                    "--proto-redir", "=https", "--connect-timeout", "15",
                    "--max-time", "180", "-o", str(archive), APP_URL], check=True)


def install_ai_quota(folder):
    # The only archive we unpack is the pinned public standalone release.
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / APP_NAME
    with TemporaryDirectory(dir=folder) as tmp:
        archive = Path(tmp) / "preview.zip"
        download_ai_quota(archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != APP_SHA256:
            raise ValueError("AI Quota download failed its SHA-256 check")
        subprocess.run(["/usr/bin/ditto", "-x", "-k", "--qtn", str(archive), tmp], check=True)
        app = Path(tmp) / APP_NAME
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)],
                       check=True)
        # Command-line downloads may lack the normal first-open quarantine flag.
        attrs = subprocess.check_output(["/usr/bin/xattr", str(app)])
        if b"com.apple.quarantine" not in attrs.splitlines():
            flag = f"0081;{int(time.time()):x};AwakeMesh;{uuid.uuid4()}"
            subprocess.run(["/usr/bin/xattr", "-w", "com.apple.quarantine", flag, str(app)],
                           check=True)
        if target.exists() or target.is_symlink():
            raise ValueError(f"Leaving existing path unchanged: {target}")
        app.rename(target)
    print(f"AI Quota {APP_VERSION} installed. Open {target} in Finder when ready.")
    print("First launch and optional local data exchange:", APP_GUIDE)


def offer_ai_quota(home, requested):
    if requested is False:
        return
    if not supports_ai_quota():
        if requested:
            raise ValueError("AI Quota requires Apple silicon and macOS 13 or newer")
        return
    for folder in (home / "Applications", Path("/Applications")):
        for name in (APP_NAME, "AI余量.app"):
            existing = folder / name
            if existing.exists() or existing.is_symlink():
                print("Skipped AI Quota. Existing path left unchanged:", existing)
                return
    if requested is None:
        if not sys.stdin or not sys.stdin.isatty():
            print("Optional AI Quota for Mac skipped. To opt in, rerun --setup --with-ai-quota.")
            return
        print("AI Quota for Mac shows remaining subscription limits and reset times.")
        print(f"Optional v{APP_VERSION} preview from GitHub. Not notarized by Apple.")
        try:
            answer = input("Install it in ~/Applications without launching it? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            print("Skipped AI Quota. You can add it later with --setup --with-ai-quota.")
            return
    install_ai_quota(home / "Applications")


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
    optional = parser.add_mutually_exclusive_group()
    optional.add_argument("--with-ai-quota", dest="ai_quota", action="store_true",
                          help="also install AI Quota for Mac (Apple silicon, macOS 13+)")
    optional.add_argument("--no-ai-quota", dest="ai_quota", action="store_false",
                          help="install only the three skills without prompting")
    parser.set_defaults(ai_quota=None)
    parser.add_argument("destination", nargs="?", type=Path)
    parser.add_argument("skills", nargs="*", help="omit for all, or select from " + ", ".join(FILES))
    args = parser.parse_args()
    if args.setup == (args.destination is not None):
        parser.error("choose --setup or an explicit destination")
    if not args.setup and args.ai_quota is not None:
        parser.error("AI Quota options require --setup")
    try:
        if args.setup:
            setup(Path.home())
            try:
                offer_ai_quota(Path.home(), args.ai_quota)
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                parser.exit(1, f"Skills verified. AI Quota setup failed: {exc}\n{APP_GUIDE}\n")
        else:
            copied = install(args.destination, args.skills)
            print("Installed " + ", ".join(copied) if copied else "Already installed")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
