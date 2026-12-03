#!/usr/bin/env python3
"""
Turns the Google Forms responses CSV into docs/data.json for the scatter page.

    python3 scripts/build_data.py data/responses.csv           # real answers
    python3 scripts/build_data.py data/responses-sample.csv    # fake answers (auto-flagged as sample)

Privacy rules (the page is public):
  * An Instagram handle is kept ONLY if "OK to feature my numbers by name" was ticked.
  * Timestamps, free-text answers and "OK to contact me" are never written out.
  * Rows are re-ordered by a content hash so their order can't be matched against the sheet.
Everything is stored in cm and kg; the page converts to inches / lb on demand.
"""

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data.json"
# People who asked to be taken off. Stays on your computer (git-ignored). One per line:
#   @name          -> their handle is removed; they stay as an anonymous dot
#   @name delete   -> their whole answer is left out
REMOVALS = ROOT / "data" / "removals.txt"

CM_PER_IN = 2.54
KG_PER_LB = 1 / 2.20462

SPORTS = ["Basketball", "Volleyball", "High jump", "Long jump or triple jump", "Dunking"]
FEATURE = "OK to feature my numbers by name"
HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")

ONE = "Your best one-foot vertical, with a run-up"
TWO = "Highest measured two-foot vertical, with a run-up (optional)"


class Columns:
    """Looks up columns by header text. Titles shared by the kg/cm and lb/in
    pages appear twice; occurrence 0 is the kg/cm page, 1 is the lb/in page."""

    def __init__(self, header):
        self.header = [h.strip() for h in header]
        self.where = {}
        for i, h in enumerate(self.header):
            self.where.setdefault(h, []).append(i)

    def idx(self, title, occurrence=0, required=True):
        hits = self.where.get(title, [])
        if len(hits) > occurrence:
            return hits[occurrence]
        if required:
            sys.exit(
                f'Column not found: "{title}" (occurrence {occurrence + 1}).\n'
                "The CSV doesn't match the survey layout. Did a question title change in the form?"
            )
        return None


def num(s):
    s = (s or "").strip().replace(",", ".")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_band(label, unit):
    """'80–84 cm' -> (80, 85) cm; '38–39 in' -> (38, 40) in -> cm.
    Open bands get a band the same width as the regular ones."""
    s = (label or "").strip()
    if not s or s == "No idea":
        return None
    step = 5 if unit == "cm" else 2
    m = re.match(r"^Under (\d+)", s)
    if m:
        hi = float(m.group(1))
        lo = hi - step * 2
    else:
        m = re.match(r"^(\d+)\s*[–-]\s*(\d+)", s)
        if m:
            lo, hi = float(m.group(1)), float(m.group(2)) + 1
        else:
            m = re.match(r"^(\d+) \w+ or more", s)
            if not m:
                print(f"  ! unrecognised vertical answer: {s!r}", file=sys.stderr)
                return None
            lo = float(m.group(1))
            hi = lo + step * 2
    f = 1 if unit == "cm" else CM_PER_IN
    return {"lo": round(lo * f, 1), "hi": round(hi * f, 1), "label": s,
            "open": s.startswith("Under") or "or more" in s}


def parse_feet_inches(s):
    s = (s or "").strip()
    m = re.match(r"^(Under |Over )?(\d+)'(\d+)\"?$", s)
    if not m:
        return None
    total = int(m.group(2)) * 12 + int(m.group(3))
    if m.group(1) == "Under ":
        total -= 1
    elif m.group(1) == "Over ":
        total += 1
    return round(total * CM_PER_IN, 1)


def parse_sports(s):
    # Google Sheets joins checkbox answers with ";" (some exports use ", ").
    tokens = [t.strip() for t in re.split(r"[;,]", s or "") if t.strip()]
    found = [sp for sp in SPORTS if sp in tokens]
    other = any(t not in SPORTS for t in tokens)
    return found, other


def clean_handle(s):
    h = (s or "").strip().lstrip("@").strip()
    return h if HANDLE_RE.match(h) else None


def load_removals():
    hide, delete = set(), set()
    if REMOVALS.exists():
        for line in REMOVALS.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            parts = line.split()
            h = parts[0].lstrip("@").lower()
            (delete if len(parts) > 1 and parts[1].lower() == "delete" else hide).add(h)
    return hide, delete


# Your decisions on second answers from the same handle. Written by update_site.py:
#   yes  @handle  <timestamp of that answer>
#   no   @handle  <timestamp of that answer>
UPDATES = ROOT / "data" / "updates.txt"


def load_updates():
    out = {}
    if UPDATES.exists():
        for line in UPDATES.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(maxsplit=2)
            if len(parts) == 3 and parts[0].lower() in ("yes", "no"):
                out[(parts[1].lstrip("@").lower(), parts[2].strip())] = parts[0].lower() == "yes"
    return out


def describe(entry):
    """A person's answer as readable fields, in the units they answered in."""
    p = entry["person"] or {}
    imp = p.get("unit") == "imperial"
    def mass(kg):
        return "–" if kg is None else (f"{round(kg / KG_PER_LB)} lb" if imp else f"{kg:g} kg")
    def height(cm):
        if cm is None:
            return "–"
        if imp:
            t = round(cm / CM_PER_IN)
            return f"{t // 12}'{t % 12}\""
        return f"{round(cm)} cm"
    band = lambda b: b["label"] if b else "–"
    return {
        "one-foot": "no idea" if p.get("oneNoIdea") else band(p.get("one")),
        "two-foot": band(p.get("two")),
        "height": height(p.get("height")),
        "weight": mass(p.get("weight")),
        "squat": mass(p.get("squat")),
        "power clean": mass(p.get("clean")),
        "hang clean": mass(p.get("hang")),
        "named": "yes" if entry["consent"] else "no",
    }


def build(csv_path, sample):
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if not rows:
        sys.exit("The CSV is empty.")
    c = Columns(rows[0])

    col = {
        "sex": c.idx("Sex"),
        "sports": c.idx("Which sports have you played before? (optional)"),
        "units": c.idx("Which units will you answer in?"),
        "handle": c.idx("Instagram handle"),
        "ok": c.idx("What are you OK with?"),
    }
    metric = {
        "height": c.idx("Height (cm)"),
        "weight": c.idx("Body weight (kg)"),
        "one": c.idx(ONE, 0),
        "two": c.idx(TWO, 0),
        "squat": c.idx("Best back squat, one rep in kg (optional)"),
        "clean": c.idx("Best power clean, one rep in kg (optional)"),
        "hang": c.idx("Best hang power clean, one rep in kg (optional)"),
    }
    imperial = {
        "height": c.idx("Height"),
        "weight": c.idx("Body weight (lb)"),
        "one": c.idx(ONE, 1),
        "two": c.idx(TWO, 1),
        "squat": c.idx("Best back squat, one rep in lb (optional)"),
        "clean": c.idx("Best power clean, one rep in lb (optional)"),
        "hang": c.idx("Best hang power clean, one rep in lb (optional)"),
    }

    ts_col = c.idx("Timestamp", required=False)
    hide, delete = load_removals()
    decisions = load_updates()

    # 1) Parse every row.
    parsed = []  # dicts: person (or None if unusable), handle, key (lowercase handle), ts, consent
    for r in rows[1:]:
        r = r + [""] * (len(c.header) - len(r))
        get = lambda i: r[i].strip() if i is not None else ""
        handle = clean_handle(get(col["handle"]))
        is_metric = get(col["units"]) == "kg and cm"
        m = metric if is_metric else imperial
        unit_len = "cm" if is_metric else "in"

        if is_metric:
            height = num(get(m["height"]))
            weight = num(get(m["weight"]))
        else:
            height = parse_feet_inches(get(m["height"]))
            w = num(get(m["weight"]))
            weight = w * KG_PER_LB if w else None

        def lift(key):
            v = num(get(m[key]))
            if v is None:
                return None
            return round(v if is_metric else v * KG_PER_LB, 1)

        p = None
        if height and weight:
            one_raw = get(m["one"])
            sports, other = parse_sports(get(col["sports"]))
            p = {
                "sex": get(col["sex"]) or "Prefer not to say",
                "sports": sports + (["Other"] if other else []),
                "unit": "metric" if is_metric else "imperial",
                "height": round(height, 1),
                "weight": round(weight, 1),
                "one": parse_band(one_raw, unit_len),
                "oneNoIdea": one_raw == "No idea",
                "two": parse_band(get(m["two"]), unit_len),
                "squat": lift("squat"),
                "clean": lift("clean"),
                "hang": lift("hang"),
            }
        parsed.append({"person": p, "handle": handle, "key": handle.lower() if handle else "",
                       "ts": get(ts_col), "consent": FEATURE in get(col["ok"])})

    # 2) One answer per Instagram handle: the first one, or the newest later answer you've
    #    approved in data/updates.txt. Later answers you haven't decided on yet are "pending".
    use = set(range(len(parsed)))
    pending = []
    by_key = {}
    for i, e in enumerate(parsed):
        if e["key"]:
            by_key.setdefault(e["key"], []).append(i)
    for key, idxs in by_key.items():
        if len(idxs) < 2:
            continue
        chosen, waiting = idxs[0], []
        for j in idxs[1:]:
            d = decisions.get((key, parsed[j]["ts"]))
            if d is True:
                chosen = j
            elif d is None:
                waiting.append(j)
        use -= set(idxs)
        use.add(chosen)
        for j in waiting:
            pending.append({"handle": parsed[j]["handle"], "ts": parsed[j]["ts"],
                            "old": parsed[chosen], "new": parsed[j]})

    # 3) Apply removals and consent, keep sheet order for now.
    people, skipped, consent_count, hidden, deleted, superseded = [], 0, 0, 0, 0, 0
    for i, e in enumerate(parsed):
        if e["key"] and e["key"] in delete:
            deleted += 1
            continue
        if i not in use:
            superseded += 1
            continue
        p = e["person"]
        if p is None:
            skipped += 1
            continue
        p = dict(p)
        if e["consent"] and e["handle"]:
            if e["key"] in hide:
                hidden += 1
            else:
                p["handle"] = e["handle"]
                consent_count += 1
        people.append(p)

    # Safety net: no handle may appear without the consent box.
    assert sum(1 for p in people if "handle" in p) == consent_count

    # Order rows by a hash of their contents: unrelated to the sheet's order (so rows can't be
    # matched back to timestamps), but stable, so rebuilding unchanged data changes nothing.
    people.sort(key=lambda p: hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest())
    out = {
        "generated": date.today().isoformat(),
        "sample": sample,
        "responses": len(rows) - 1 - deleted - superseded,
        "people": people,
    }
    # keep the old "updated" date when nothing else changed, so a re-run publishes nothing
    try:
        prev = json.loads(OUT.read_text(encoding="utf-8"))
        if {k: v for k, v in prev.items() if k != "generated"} == {k: v for k, v in out.items() if k != "generated"}:
            out["generated"] = prev["generated"]
    except (OSError, ValueError, KeyError):
        pass
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(people)} jumpers to {OUT.relative_to(ROOT)} "
          f"({consent_count} named, {skipped} skipped for missing height/weight"
          + (f", {hidden} un-named and {deleted} left out by removals.txt" if hidden or deleted else "") + ")"
          + (" [SAMPLE DATA]" if sample else ""))
    return {"pending": pending}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="Responses CSV downloaded from the Google Sheet")
    ap.add_argument("--sample", action="store_true", help="Mark the page as sample data")
    args = ap.parse_args()
    sample = args.sample or "sample" in Path(args.csv).name.lower()
    build(args.csv, sample)


if __name__ == "__main__":
    main()
