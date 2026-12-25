#!/usr/bin/env python3
"""Build khardungla-activities.json (per-runner activity log) for the Runner tab.

Usage: activity_log.py [FEED.txt]
FEED.txt lines: id|strava name|MM-DD HH:MM (IST)|km|type ('' = Run), taken from the
Strava club feed. New lines are merged into data/activity-feed.json (by id).
Manual/walk entries from data/extra-ledger.json are added too.
Output: {"runners": {roster name: [[ "MM-DD HH:MM", km, type, id ]...]}} newest first.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leaderboard_update import ROOT, load, save, roster, match, NAMES, EXTRA, rule_status

FEED = os.path.join(ROOT, "data", "activity-feed.json")
OUT = os.path.join(ROOT, "khardungla-activities.json")


def main(path=None):
    feed = load(FEED, {})
    if path:
        for line in open(path, encoding="utf-8"):
            p = line.rstrip("\n").split("|")
            if len(p) >= 4 and p[0].strip():
                feed[p[0]] = {"who": p[1], "t": p[2], "km": float(p[3] or 0), "type": p[4] if len(p) > 4 else ""}
                if len(p) > 5 and p[5].strip():
                    feed[p[0]]["el"] = int(float(p[5]))  # elapsed seconds (11 PM rule)
    # activities MURLI ruled out (e.g. 18 Dec: Hardeep's 10 h 51 min recording)
    for i in load(os.path.join(ROOT, "data", "excluded-activities.json"), {}):
        feed.pop(i, None)
    # date/km corrections from approved runner queries (apply_queries.py); kept apart because
    # a later Strava read would overwrite the feed entry
    fixes = load(os.path.join(ROOT, "data", "activity-corrections.json"), {})
    for i, c in fixes.items():
        if i in feed:
            feed[i].update({k: c[k] for k in ("t", "km", "el") if k in c})
    if path or fixes:
        save(FEED, feed)
    names, mapping = roster(), load(NAMES, {})
    out, unknown = {}, set()
    rs = rule_status(names, mapping, feed=feed)

    def entry(k, t, km, typ, sid):
        st = rs.get(k, (0, 0, 0, ""))[3]
        # not counted (MURLI 18 Dec rules): km 0 so every sum in the app stays right; [4]=reason, [5]=real km
        return [t, 0, typ, sid, st, round(km, 2)] if st else [t, round(km, 2), typ, sid]
    for i, a in feed.items():
        r = match(a["who"], names, mapping)
        if not r:
            unknown.add(a["who"]); continue
        out.setdefault(r, []).append(entry(i, a["t"], a["km"], a["type"] or "Run", i if i.isdigit() else ""))
    for k, x in load(EXTRA, {}).items():
        if k.startswith("act-") and k[4:] in feed:
            continue  # walk already listed from the feed
        out.setdefault(x["runner"], []).append(entry(k, x.get("date") or x["added"][5:16].replace("T", " "), x["km"], x.get("type", "Walk"), k[4:] if k.startswith("act-") else ""))
    lk = lambda t: ("1" if t < "07" else "0") + t  # MM-DD HH:MM, Jan sorts after Dec
    for n, c in load(os.path.join(ROOT, "data", "roster-changes.json"), {}).items():
        if n in out and c.get("until_log"):
            out[n] = [e for e in out[n] if lk(e[0]) <= lk(c["until_log"])]
        if n in out and c.get("from_log"):
            out[n] = [e for e in out[n] if lk(e[0]) > lk(c["from_log"])]
    for v in out.values():
        v.sort(key=lambda e: e[0], reverse=True)
    save(OUT, {"runners": out})
    print(f"{sum(len(v) for v in out.values())} activities for {len(out)} runners; unmapped: {', '.join(sorted(unknown)) or '-'}")
    try:  # Triple R Index + Growth Index (triple-r.html, home page) follow the log
        import index_update
        index_update.build()
    except Exception as e:
        print("WARNING: khardungla-index.json was not updated:", repr(e))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
