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
# MURLI 18 Dec: from 19 Dec only ONE activity per runner per day counts (the longest,
# by km; runs and walks alike), and nothing between 11 PM and 4 AM IST counts: an
# activity must start at/after 4 AM and finish by 11 PM ("el" = elapsed seconds).
RULE = datetime.fromisoformat("2026-12-19T00:00+05:30")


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


def parse_t(t):
    """'MM-DD HH:MM' (IST) -> datetime; Dec = 2026, Jan-Mar = 2027."""
    yr = START.year if t[:2] >= "07" else START.year + 1
    return datetime.fromisoformat(f"{yr}-{t[:5]}T{(t[6:11] or '12:00')}+05:30")


def night(dt, el):
    if dt.hour >= 23 or dt.hour < 4:
        return True
    return bool(el) and dt + timedelta(seconds=float(el)) > dt.replace(hour=23, minute=0, second=0)


def rule_status(names, mapping, feed=None, extra=None):
    """Activities on/after RULE -> {key: (runner, dt, km, status)}; status '' counts,
    'n' = 11 PM-4 AM, 'd' = not that day's longest. Keys: feed id / extra-ledger key."""
    feed = load(os.path.join(ROOT, "data", "activity-feed.json"), {}) if feed is None else feed
    extra = load(EXTRA, {}) if extra is None else extra
    acts = {}
    for i, a in feed.items():
        r = match(a["who"], names, mapping)
        if r:
            acts[i] = [r, parse_t(a["t"]), float(a["km"]), a.get("el")]
    for k, x in extra.items():
        if k.startswith("act-") and k[4:] in feed:
            continue
        t = x.get("date") or x["added"][5:16].replace("T", " ")
        acts[k] = [x["runner"], parse_t(t), float(x["km"]), x.get("el")]
    out, best = {}, {}
    # MURLI-approved exceptions to the 11 PM-4 AM rule (e.g. 20 Dec official marathon started 3:59)
    okn = load(os.path.join(ROOT, "data", "rule-exceptions.json"), {})
    for k, (r, dt, km, el) in acts.items():
        if dt < RULE:
            continue
        if night(dt, el) and k not in okn:
            out[k] = (r, dt, km, "n"); continue
        out[k] = (r, dt, km, "d")
        b = best.get((r, dt.date()))
        if b is None or km > out[b][2] or (km == out[b][2] and dt < out[b][1]):
            best[(r, dt.date())] = k
    for k in best.values():
        out[k] = out[k][:3] + ("",)
    return out


def feed_runs(names, mapping):
    """Runs seen in the Strava feeds (data/activity-feed.json), summed per roster runner per week."""
    out, post = {}, {}
    for a in load(os.path.join(ROOT, "data", "activity-feed.json"), {}).values():
        if a.get("type", "") not in RUN_TYPES:
            continue
        r = match(a["who"], names, mapping)
        if not r:
            continue
        dt = parse_t(a["t"])
        if dt < START:
            continue
        w = out.setdefault(week_of(dt), {})
        w[r] = round(w.get(r, 0) + float(a["km"]), 2)
        if dt >= RULE:
            w = post.setdefault(week_of(dt), {})
            w[r] = round(w.get(r, 0) + float(a["km"]), 2)
    return out, post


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
        extra[e["key"]] = {"runner": r, "km": round(float(e["km"]), 2), "type": e.get("type", "Walk"), "added": snap["at"], **({"date": e["date"]} if e.get("date") else {}), **({"el": int(e["el"])} if e.get("el") else {})}
    # The club leaderboard sometimes misses a run that the feed shows (Strava caching),
    # so each runner's week counts max(leaderboard km, sum of that week's feed runs).
    # From RULE on, km come only from single activities (rule_status); the leaderboard's
    # weekly km can't be split per activity, so it only counts for the days before RULE.
    feed_w, post_w = feed_runs(names, mapping)
    keys = sorted(set(weeks) | set(feed_w))
    rw = week_of(RULE)

    def pre(k, n):
        if k > rw:
            return 0
        b, f, p = weeks.get(k, {}).get(n, 0), feed_w.get(k, {}).get(n, 0), post_w.get(k, {}).get(n, 0)
        return max(b, f) if k < rw else max(b - p, f - p, 0)
    rs = rule_status(names, mapping, extra=extra)
    def pre_extra(x):
        t = x.get("date") or x["added"][5:16].replace("T", " ")
        return parse_t(t) < RULE
    total = {n: round(sum(pre(k, n) for k in keys if k >= START.date().isoformat())
                      + sum(x["km"] for x in extra.values() if x["runner"] == n and pre_extra(x))
                      + sum(v[2] for v in rs.values() if v[0] == n and not v[3]), 1) for n in names}
    if at >= RULE:  # leaderboard runs the feeds never showed: find them (profile/interval) before publishing
        miss = {n: round(b - feed_w.get(this_w, {}).get(n, 0), 2) for n, b in weeks[this_w].items()
                if b - feed_w.get(this_w, {}).get(n, 0) > 0.15}
        if miss:
            print("Leaderboard > log this week (missing activities?):", miss)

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
