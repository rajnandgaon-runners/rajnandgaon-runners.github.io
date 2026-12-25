#!/usr/bin/env python3
"""Apply the runner queries that MURLI approved in the app ("क्वेरी" tab, page ?admin).

Usage: apply_queries.py QUERIES.json      (run BEFORE activity_log.py and leaderboard_update.py)
QUERIES.json = the body of  GET <SHEET_URL>?type=kh_query_public , read in the browser.

Only status "approved" is applied, each query once (data/queries-applied.json; the page reads
that file to show "added"). What is written:
  missing/manual Run  -> data/activity-feed.json   (so max(leaderboard, log) can't double count)
  missing/manual Walk -> data/extra-ledger.json
  fix                 -> data/activity-corrections.json (re-applied on every activity_log.py run)
                         or the extra-ledger entry itself
Every missing/manual query carries a Strava link: MURLI wants all entries on Strava first (24 Dec).
The 19 Dec rules (one a day, 11 PM-4 AM) still apply to approved activities.
"""
import json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leaderboard_update import ROOT, load, save, roster, match, parse_t, NAMES, EXTRA, RULE, START

FEED = os.path.join(ROOT, "data", "activity-feed.json")
FIX = os.path.join(ROOT, "data", "activity-corrections.json")
DONE = os.path.join(ROOT, "data", "queries-applied.json")
EXCL = os.path.join(ROOT, "data", "excluded-activities.json")


def fix_el(el, old, t, old_t, km):
    """Elapsed time for a corrected activity: the runner's own, else 0 (= unknown) when the date moved and
    the old recording is a watch left on (over 30 min/km); it would break the 11 PM rule on the new date.
    A believable old time is kept, so moving a run by a few minutes can't dodge that rule."""
    if el:
        return {"el": el}, ""
    if t != old_t and (old.get("el") or 0) > km * 1800:
        return {"el": 0}, f" | old elapsed time {old['el'] / 3600:.1f} h dropped, check that it ended before 11 PM"
    return {}, ""


def apply(q, feed, extra, fixes, excluded, names, mapping, now):
    """Returns (applied?, message)."""
    n, km, el = q["runner"], round(float(q["km"]), 2), int(q.get("el") or 0)
    if n not in names:
        return False, "runner not in any team"
    t = q["date"][5:16]
    if not (0 < km <= 250) or parse_t(t).strftime("%Y-%m-%d %H:%M") != q["date"] or not (START <= parse_t(t) <= now):
        return False, "bad date or km"
    act, run = str(q.get("act") or ""), q.get("kind") != "Walk"
    timed = {"el": el} if el else {}

    if q["type"] == "fix":
        old = q["oldDate"][5:16]
        if act and act in feed:
            if match(feed[act]["who"], names, mapping) != n:
                return False, f"activity {act} belongs to {feed[act]['who']}"
            timed, note = fix_el(el, feed[act], t, feed[act]["t"], km)
            fixes[act] = {"t": t, "km": km, **timed, "query": q["id"], "was": [feed[act]["t"], feed[act]["km"]]}
            if min(parse_t(t), parse_t(feed[act]["t"])) < RULE:
                note += " | before 19 Dec: weekly leaderboard km may still hold the old value, check the total"
            return True, f"corrected {feed[act]['t']} {feed[act]['km']} -> {t} {km}{note}"
        when = lambda x: x.get("date") or x["added"][5:16].replace("T", " ")
        keys = ["act-" + act] if act else [k for k, x in extra.items() if x["runner"] == n and when(x) == old
                                           and abs(x["km"] - float(q["oldKm"])) < 0.01]
        if len(keys) != 1 or keys[0] not in extra or extra[keys[0]]["runner"] != n:
            return False, "the activity to correct was not found"
        x = extra[keys[0]]
        timed, note = fix_el(el, x, t, when(x), km)
        msg = f"corrected {when(x)} {x['km']} -> {t} {km}{note}"
        x.update({"date": t, "km": km, "query": q["id"], **timed})
        return True, msg

    if act:
        if act in excluded:
            return False, f"activity {act} was ruled out earlier: {excluded[act]}"
        if act in feed or "act-" + act in extra:
            return True, "already in the log"
    if run:
        feed[act or q["id"]] = {"who": n, "t": t, "km": km, "type": "", **timed}
        return True, f"added run {t} {km} km" + ("" if act else " | short Strava link, no id: remove it if the same run arrives later")
    extra["act-" + act if act else q["id"]] = {"runner": n, "km": km, "type": "Walk",
                                               "added": now.isoformat(timespec="minutes"), "date": t, **timed}
    return True, f"added {q['type']} {q.get('kind')} {t} {km} km"


def main(path):
    d = json.load(open(path, encoding="utf-8"))
    names, mapping = roster(), load(NAMES, {})
    feed, extra, fixes, done = load(FEED, {}), load(EXTRA, {}), load(FIX, {}), load(DONE, {})
    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    excluded, n = load(EXCL, {}), 0
    for q in sorted(d["queries"], key=lambda q: q["at"]):
        if q["status"] != "approved" or q["id"] in done:
            continue
        ok, msg = apply(q, feed, extra, fixes, excluded, names, mapping, now)
        print(("OK   " if ok else "SKIP ") + f"{q['id']} {q['runner']} ({q['type']}): {msg}")
        if ok:
            n += 1
            done[q["id"]] = {"runner": q["runner"], "at": now.isoformat(timespec="minutes"), "what": msg}
    save(FEED, feed); save(EXTRA, extra); save(FIX, fixes); save(DONE, done)
    print(f"{n} applied, {sum(q['status'] == 'pending' for q in d['queries'])} still waiting for MURLI")


if __name__ == "__main__":
    main(sys.argv[1])
