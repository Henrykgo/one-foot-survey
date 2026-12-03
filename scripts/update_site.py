#!/usr/bin/env python3
"""
One-step site update.

  1. In the responses Google Sheet: File > Download > Comma-separated values (.csv).
  2. Double-click "Update site.command" (or run: python3 scripts/update_site.py).

It finds the newest survey CSV, rebuilds docs/data.json from it (privacy rules in
build_data.py), shows what changed, and after you confirm, pushes it live.

Where it looks for the CSV:
  * a path you pass:            python3 scripts/update_site.py ~/Downloads/file.csv
  * otherwise the newest survey CSV in  new-csv/  (this project), ~/Downloads or ~/Desktop.
    It recognises the survey by its column headers, so the file name doesn't matter.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_JSON = ROOT / "docs" / "data.json"
RAW_COPY = ROOT / "data" / "responses.csv"  # git-ignored
DROP = ROOT / "new-csv"
LIVE_URL = "https://henrykgo.github.io/one-foot-survey/"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data  # noqa: E402


def is_survey_csv(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            head = f.readline()
    except OSError:
        return False
    return "Your best one-foot vertical" in head and "Instagram handle" in head


def find_csv(arg):
    if arg:
        p = Path(arg).expanduser()
        if not p.is_file():
            sys.exit(f"Not found: {p}")
        return p
    # Any CSV in these folders whose header is this survey's, whatever the file is called
    # (Google Forms and Google Sheets name their downloads differently). Newest one wins.
    candidates = []
    for folder in (DROP, Path.home() / "Downloads", Path.home() / "Desktop"):
        if folder.is_dir():
            candidates += [p for p in folder.glob("*.csv") if is_survey_csv(p)]
    if not candidates:
        sys.exit("No survey CSV found. Download it from the Google Sheet (File > Download > CSV) "
                 "or drop it in the new-csv folder, then run this again.")
    return max(candidates, key=lambda p: p.stat().st_mtime)


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"responses": 0, "people": []}


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?", help="CSV to use (default: newest one found)")
    ap.add_argument("--yes", action="store_true", help="publish without asking")
    ap.add_argument("--no-publish", action="store_true", help="rebuild only, don't push")
    ap.add_argument("--trailer", default="", help=argparse.SUPPRESS)
    args = ap.parse_args()

    src = find_csv(args.csv)
    print(f"Using: {src}")

    # compare against what's published (last commit), not a local rebuild that wasn't pushed
    shown = git("show", "HEAD:docs/data.json", check=False)
    try:
        before = json.loads(shown.stdout) if shown.returncode == 0 else load(DATA_JSON)
    except ValueError:
        before = load(DATA_JSON)
    if src.resolve() != RAW_COPY.resolve():
        RAW_COPY.parent.mkdir(exist_ok=True)
        shutil.copyfile(src, RAW_COPY)
    build_data.build(RAW_COPY, sample=False)
    after = load(DATA_JSON)

    old_h = {p["handle"] for p in before["people"] if "handle" in p}
    new_h = {p["handle"] for p in after["people"] if "handle" in p}
    gained = after["responses"] - before["responses"]
    print()
    print(f"Responses: {before['responses']} -> {after['responses']}"
          + (f"  (+{gained} new)" if gained > 0 else ""))
    if new_h - old_h:
        print("New named jumpers (worth a quick look before publishing):")
        for h in sorted(new_h - old_h, key=str.lower):
            print(f"   @{h}   https://www.instagram.com/{h}/")
    if old_h - new_h:
        print("No longer named: " + ", ".join("@" + h for h in sorted(old_h - new_h, key=str.lower)))

    if git("diff", "--quiet", "--", "docs/data.json", check=False).returncode == 0:
        print("\nNothing changed, so there's nothing to publish.")
        return
    if args.no_publish:
        print("\nRebuilt docs/data.json (not published).")
        return
    if not args.yes:
        if input("\nPublish to the live site now? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Not published. Run this again when you're ready.")
            return

    msg = f"Update results: {after['responses']} responses"
    if args.trailer:
        msg += "\n\n" + args.trailer
    git("add", "docs/data.json")
    git("commit", "-q", "-m", msg)
    push = git("push", "-q", check=False)
    if push.returncode != 0:
        sys.exit("Push failed:\n" + push.stderr)
    print(f"\nPublished. The site updates in about a minute: {LIVE_URL}")


if __name__ == "__main__":
    main()
