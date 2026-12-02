#!/usr/bin/env python3
"""
Writes data/responses-sample.csv: made-up survey answers in the same column
layout as the Google Forms responses sheet (File > Download > CSV), so the
page can be built and tested before real answers come in.

    python3 scripts/make_fake_responses.py
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "responses-sample.csv"
N = 120
rng = random.Random(7)

THINGS = "What 1–3 things helped your one-foot jump the most? (optional)"
CONTACT = "Can I contact you or feature your numbers by name?"
ONE = "Your best one-foot vertical, with a run-up"
TWO = "Highest measured two-foot vertical, with a run-up (optional)"

HEADER = [
    "Timestamp",
    "I confirm I am 18 or older",
    "Sex",
    "Which sports have you played before? (optional)",
    "Which units will you answer in?",
    # kg and cm page
    "Height (cm)",
    "Body weight (kg)",
    ONE,
    TWO,
    "Best back squat, one rep in kg (optional)",
    "Best power clean, one rep in kg (optional)",
    "Best hang power clean, one rep in kg (optional)",
    THINGS,
    CONTACT,
    # lb and inches page (same titles repeat)
    "Height",
    "Body weight (lb)",
    ONE,
    TWO,
    "Best back squat, one rep in lb (optional)",
    "Best power clean, one rep in lb (optional)",
    "Best hang power clean, one rep in lb (optional)",
    THINGS,
    CONTACT,
    # contact page
    "Instagram handle",
    "What are you OK with?",
]

SPORTS = ["Basketball", "Volleyball", "High jump", "Long jump or triple jump", "Dunking"]
SPORT_WEIGHTS = [0.65, 0.3, 0.15, 0.12, 0.35]
OTHER_SPORTS = ["Handball", "Football", "Parkour", "Gymnastics"]
HELPED = [
    "Squatting heavy", "Sprinting", "Losing weight", "Approach technique",
    "Depth jumps", "Just playing", "Bounding", "Hip thrusts", "Single-leg work",
]


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def cm_band(cm):
    if cm < 60:
        return "Under 60 cm"
    if cm >= 120:
        return "120 cm or more"
    lo = int(cm // 5 * 5)
    return f"{lo}–{lo + 4} cm"


def in_band(inches):
    if inches < 24:
        return "Under 24 in"
    if inches >= 48:
        return "48 in or more"
    lo = int(inches // 2 * 2)
    return f"{lo}–{lo + 1} in"


def feet_inches(total):
    if total < 58:
        return "Under 4'10\""
    if total > 86:
        return "Over 7'2\""
    return f"{total // 12}'{total % 12}\""


def maybe(p, value):
    return value if rng.random() < p else None


def fmt(x):
    if x is None:
        return ""
    return str(int(round(x)))


def person(i, start):
    sex = rng.choices(["Male", "Female", "Prefer not to say"], [0.84, 0.13, 0.03])[0]
    female = sex == "Female"

    height = rng.gauss(170 if female else 183, 7)
    height = clamp(height, 152, 212)
    bmi = clamp(rng.gauss(22 if female else 23.5, 2.2), 18, 32)
    weight = bmi * (height / 100) ** 2

    rel_squat = clamp(rng.gauss(1.35 if female else 1.65, 0.33), 0.7, 2.8)
    # Real answers are lumpy: lifters fill in a few lifts, non-lifters skip them all,
    # and Olympic lifts are much rarer than squats.
    lifter = rng.random() < 0.55
    squat = maybe(0.88 if lifter else 0.08, rel_squat * weight)
    clean = maybe(0.45 if lifter else 0.0, (rel_squat * 0.66 + rng.gauss(0, 0.08)) * weight)
    hang = maybe((0.55 if clean else 0.15) if lifter else 0.0,
                 (clean if clean else rel_squat * 0.66 * weight) * rng.uniform(0.9, 1.0))

    # One-foot vertical in cm: helped by strength and height, hurt by extra mass.
    one = (
        (62 if female else 82)
        + 18 * (rel_squat - 1.6)
        + 0.25 * (height - 183)
        - 1.6 * (bmi - 23.5)
        + rng.gauss(0, 9)
    )
    one = clamp(one, 40, 135)
    no_idea = rng.random() < 0.05
    two = maybe(0.5, one - rng.gauss(4, 6))

    sports = [s for s, w in zip(SPORTS, SPORT_WEIGHTS) if rng.random() < w]
    if rng.random() < 0.08:
        sports.append(rng.choice(OTHER_SPORTS))

    metric = rng.random() < 0.7
    helped = ", ".join(rng.sample(HELPED, rng.randint(1, 3))) if rng.random() < 0.6 else ""

    yes = rng.random() < 0.3
    ok = []
    if yes:
        ok = rng.choices(
            [["OK to contact me"], ["OK to feature my numbers by name"],
             ["OK to contact me", "OK to feature my numbers by name"]],
            [0.35, 0.3, 0.35],
        )[0]

    row = dict.fromkeys(range(len(HEADER)), "")
    row[0] = (start + timedelta(minutes=37 * i + rng.randint(0, 30))).strftime("%Y/%m/%d %H:%M:%S")
    row[1] = "Yes, I am 18 or older"
    row[2] = sex
    row[3] = ", ".join(sports)
    row[4] = "kg and cm" if metric else "lb and inches"

    contact = "Yes" if yes else "No, keep me anonymous"
    if metric:
        row[5] = fmt(height)
        row[6] = f"{weight:.1f}".rstrip("0").rstrip(".") if rng.random() < 0.3 else fmt(weight)
        row[7] = "No idea" if no_idea else cm_band(one)
        row[8] = cm_band(two) if two else ""
        row[9] = fmt(squat and round(squat / 2.5) * 2.5)
        row[10] = fmt(clean and round(clean / 2.5) * 2.5)
        row[11] = fmt(hang and round(hang / 2.5) * 2.5)
        row[12] = helped
        row[13] = contact
    else:
        row[14] = feet_inches(int(round(height / 2.54)))
        row[15] = fmt(weight * 2.20462)
        row[16] = "No idea" if no_idea else in_band(one / 2.54)
        row[17] = in_band(two / 2.54) if two else ""
        row[18] = fmt(squat and round(squat * 2.20462 / 5) * 5)
        row[19] = fmt(clean and round(clean * 2.20462 / 5) * 5)
        row[20] = fmt(hang and round(hang * 2.20462 / 5) * 5)
        row[21] = helped
        row[22] = contact

    if yes:
        row[23] = ("@" if rng.random() < 0.6 else "") + f"sample_jumper_{i:03d}"
        row[24] = ", ".join(ok)
    return [row[k] for k in range(len(HEADER))]


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 11, 27, 18, 0, 0)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for i in range(N):
            w.writerow(person(i, start))
    print(f"Wrote {N} fake responses to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
