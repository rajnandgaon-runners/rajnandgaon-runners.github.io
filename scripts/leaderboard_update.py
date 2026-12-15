#!/usr/bin/env python3
"""Khardungla challenge: update khardungla-data.json from Strava club leaderboard snapshots.

The club leaderboard (strava.com/clubs/rajnandgaonrunners/leaderboard) shows
"This Week" and "Last Week" (Mon-Sun, runs only). The challenge starts on a
Monday, so each runner's total = sum of finished weeks + this week.

Usage: leaderboard_update.py SNAPSHOT.json
SNAPSHOT = {"at": "2026-12-07T11:00+05:30",
            "this_week": {"Strava name": km, ...},
            "last_week": {"Strava name": km, ...},  # optional, freezes the previous week
            "extra": [{"who": "Strava name", "km": 4.2, "key": "unique id", "type": "Walk"}]
           }
"extra" = walks and manual/treadmill entries (valid with photo) that the running
leaderboard does not show. Each key is counted once (data/extra-ledger.json).
Strava display names are mapped to roster names via data/strava-names.json
(exact) or a unique first-name + surname-initial match; leftovers are printed.
"""
import json, os, re, sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "khardungla.html")
DATA = os.path.join(ROOT, "khardungla-data.json")
WEEKS = os.path.join(ROOT, "data", "leaderboard-weeks.json")
RC = os.path.join(ROOT, "data", "roster-changes.json")
EXTRA = os.path.join(ROOT, "data", "extra-ledger.json")
NAMES = os.path.join(ROOT, "data", "strava-names.json")
START = datetime.fromisoformat("2026-12-07T00:00+05:30")


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except FileNotFoundError:
        return d


def save(p, o):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1); f.write("\n")


def roster():
    h = open(PAGE, encoding="utf-8").read()
    return re.findall(r'\["([^"]+)",\d+', h[h.index("const TEAMS="):h.index("const GOAL=")])


def words(s):
    s = re.sub(r"(?i)\bdr\.?\s*", "", s)
    return re.sub(r"[^a-z ]", " ", s.lower()).split()


def match(strava, names, mapping):
    strava = " ".join(strava.split())
    if strava in mapping:
        return mapping[strava]
    w = words(strava)
    if not w:
        return None
    exact = [n for n in names if words(n) == w[:len(words(n))]]
    if len(exact) == 1:
        return exact[0]
    hits = [n for n in names if words(n)[0] == w[0] and
            (len(words(n)) == 1 or len(w) == 1 or any(x[0] == y[0] for x in words(n)[1:] for y in w[1:]))]
    return hits[0] if len(hits) == 1 else None


def week_of(dt):
    return (dt - timedelta(days=dt.weekday())).date().isoformat()


RUN_TYPES = {"", "Run", "TrailRun", "VirtualRun"}


def feed_runs(names, mapping):
    """Runs seen in the Strava feeds (data/activity-feed.json), summed per roster runner per week."""
    out = {}
    for a in load(os.path.join(ROOT, "data", "activity-feed.json"), {}).values():
        if a.get("type", "") not in RUN_TYPES:
            continue
        r = match(a["who"], names, mapping)
        if not r:
            continue
        yr = START.year if a["t"][:2] >= "07" else START.year + 1
        dt = datetime.fromisoformat(f"{yr}-{a['t'][:5]}T{a['t'][6:11]}+05:30")
        if dt < START:
            continue
        w = out.setdefault(week_of(dt), {})
        w[r] = round(w.get(r, 0) + float(a["km"]), 2)
    return out


def main(path):
    snap = json.load(open(path, encoding="utf-8"))
    at = datetime.fromisoformat(snap["at"])
    names, mapping = roster(), load(NAMES, {})
    weeks = load(WEEKS, {})
    unknown = set()

    def mapped(board):
        out = {}
        for s, km in board.items():
            r = match(s, names, mapping)
            if r:
                out[r] = round(out.get(r, 0) + float(km), 2)
            else:
                unknown.add(s)
        return out

    this_w = week_of(at)
    weeks[this_w] = mapped(snap.get("this_week", {}))
    prev_w = week_of(at - timedelta(days=7))
    if "last_week" in snap and datetime.fromisoformat(prev_w + "T00:00+05:30") >= START:
        weeks[prev_w] = mapped(snap["last_week"])
    extra = load(EXTRA, {})
    for e in snap.get("extra", []):
        if e["key"] in extra:
            continue
        r = match(e["who"], names, mapping)
        if not r:
            unknown.add(e["who"]); continue
        extra[e["key"]] = {"runner": r, "km": round(float(e["km"]), 2), "type": e.get("type", "Walk"), "added": snap["at"], **({"date": e["date"]} if e.get("date") else {})}
    # The club leaderboard sometimes misses a run that the feed shows (Strava caching),
    # so each runner's week counts max(leaderboard km, sum of that week's feed runs).
    feed_w = feed_runs(names, mapping)
    keys = sorted(set(weeks) | set(feed_w))
    total = {n: round(sum(max(weeks.get(k, {}).get(n, 0), feed_w.get(k, {}).get(n, 0))
                          for k in keys if k >= START.date().isoformat())
                      + sum(x["km"] for x in extra.values() if x["runner"] == n), 1) for n in names}

    data = load(DATA, {"updates": []})
    # Roster changes (data/roster-changes.json), e.g. MURLI 15 Dec: Murli's km up to
    # "until" stay in his team, nothing after; Alok counts only km added after "from".
    rc = load(RC, {})
    for n, c in rc.items():
        if n not in total:
            continue
        if c.get("until") and at > datetime.fromisoformat(c["until"]):
            prev = [u for u in data["updates"] if datetime.fromisoformat(u["at"]) <= datetime.fromisoformat(c["until"])]
            total[n] = prev[-1]["km"].get(n, 0) if prev else 0
        if c.get("from"):
            if "base" not in c:
                c["base"] = total[n]; save(RC, rc)
            total[n] = round(max(0, total[n] - c["base"]), 1)
    data["updates"].append({"at": snap["at"], "km": total})
    save(DATA, data); save(WEEKS, weeks); save(EXTRA, extra)
    print(f"Update {snap['at']}: team-runner km total {sum(total.values()):.1f}, {sum(1 for v in total.values() if v)} runners with km")
    if unknown:
        print("Not in challenge / unmapped:", ", ".join(sorted(unknown)))


if __name__ == "__main__":
    main(sys.argv[1])
