#!/usr/bin/env python3
"""
One-step site update.

  1. In the responses Google Sheet: File > Download > Comma-separated values (.csv).
  2. Double-click "Update site.command" (or run: python3 scripts/update_site.py).

It finds the newest survey CSV, rebuilds docs/data.json from it (privacy rules and
data/removals.txt in build_data.py), asks about anyone who answered a second time, shows
what changed, and after you confirm, publishes it.

Where it looks for the CSV:
  * a path you pass:            python3 scripts/update_site.py ~/Downloads/file.csv
  * otherwise the newest survey CSV in  new-csv/  (this project), ~/Downloads or ~/Desktop.
    It recognises the survey by its column headers, so the file name doesn't matter.

How it publishes: the live site is served from the "gh-pages" branch, which holds only the
files in PUBLISH in ONE commit with no history. Every publish replaces that commit. GitHub
still keeps the replaced commits, and anyone with a commit's ID can open them, so taking
someone off fully also needs the repo recreated (README: "Someone wants to be taken off").
The data is never committed to the main branch (docs/data.json is git-ignored there).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DATA_JSON = DOCS / "data.json"
RAW_COPY = ROOT / "data" / "responses.csv"  # git-ignored
DROP = ROOT / "new-csv"
LIVE_URL = "https://henrykgo.github.io/one-foot-survey/"
SITE_BRANCH = "gh-pages"
# the only files that go public
PUBLISH = ["index.html", "data.json", "d3.min.js", "og.jpg", "icon.svg", "icon.png"]

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data  # noqa: E402


def git(*args, check=True, env=None, input=None):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, env=env, input=input)
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stderr}")
    return r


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


def published_data():
    """The data.json that's live right now (from the gh-pages branch on GitHub)."""
    git("fetch", "-q", "origin", SITE_BRANCH, check=False)
    r = git("show", f"origin/{SITE_BRANCH}:data.json", check=False)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else {"responses": 0, "people": []}
    except ValueError:
        return {"responses": 0, "people": []}


def site_tree():
    """A git tree holding only the files in PUBLISH (plus .nojekyll), built without touching main."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(tmp, "index")}
        files = [(name, git("hash-object", "-w", str(DOCS / name)).stdout.strip()) for name in PUBLISH]
        files.append((".nojekyll", git("hash-object", "-w", "--stdin", input="").stdout.strip()))
        for name, sha in files:
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{name}", env=env)
        return git("write-tree", env=env).stdout.strip()


def publish(tree, message):
    commit = git("commit-tree", tree, "-m", message).stdout.strip()  # no parent: no history
    git("push", "-q", "--force", "origin", f"{commit}:refs/heads/{SITE_BRANCH}")
    git("fetch", "-q", "origin", SITE_BRANCH, check=False)


def review_updates(pending):
    """Ask about each second answer from the same handle; remember the decision."""
    lines = []
    for u in pending:
        old, new = build_data.describe(u["old"]), build_data.describe(u["new"])
        diffs = [f"{k} {old[k]} -> {new[k]}" for k in old if old[k] != new[k]]
        print(f"\n@{u['handle']} answered again ({u['ts']}):")
        print("   " + (", ".join(diffs) if diffs else "same answers as before"))
        ok = input("   Use the new answer? [y/N] ").strip().lower() in ("y", "yes")
        lines.append(f"{'yes' if ok else 'no'}  @{u['handle']}  {u['ts']}")
    new_file = not build_data.UPDATES.exists()
    with open(build_data.UPDATES, "a", encoding="utf-8") as f:
        if new_file:
            f.write("# Your decisions on people who answered the survey again (written by Update site).\n"
                    "# yes = use that newer answer, no = keep their earlier one. Edit freely.\n")
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?", help="CSV to use (default: newest one found)")
    ap.add_argument("--yes", action="store_true", help="publish without asking")
    ap.add_argument("--no-publish", action="store_true", help="rebuild only, don't publish")
    ap.add_argument("--trailer", default="", help=argparse.SUPPRESS)
    args = ap.parse_args()

    src = find_csv(args.csv)
    print(f"Using: {src}")

    before = published_data()
    if src.resolve() != RAW_COPY.resolve():
        RAW_COPY.parent.mkdir(exist_ok=True)
        shutil.copyfile(src, RAW_COPY)
    info = build_data.build(RAW_COPY, sample=False)
    if info["pending"]:
        if args.yes:
            print(f"\n{len(info['pending'])} second answer(s) are waiting for your OK. "
                  "Run Update site without --yes to review them.")
        else:
            review_updates(info["pending"])
            build_data.build(RAW_COPY, sample=False)
    after = json.loads(DATA_JSON.read_text(encoding="utf-8"))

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
        print("Taken off the page: " + ", ".join("@" + h for h in sorted(old_h - new_h, key=str.lower)))
        print("   GitHub still keeps the older versions with their name. To clear those too, follow\n"
              "   \"Someone wants to be taken off\" in README.md.")

    tree = site_tree()
    live = git("rev-parse", "-q", "--verify", f"origin/{SITE_BRANCH}^{{tree}}", check=False).stdout.strip()
    if tree == live:
        print("\nThe live site already matches. Nothing to publish.")
        return
    if args.no_publish:
        print("\nRebuilt docs/data.json (not published).")
        return
    if not args.yes:
        if input("\nPublish to the live site now? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Not published. Run this again when you're ready.")
            return

    msg = f"Site: {after['responses']} responses"
    if args.trailer:
        msg += "\n\n" + args.trailer
    publish(tree, msg)
    print(f"\nPublished. The site updates in about a minute: {LIVE_URL}")


if __name__ == "__main__":
    main()
