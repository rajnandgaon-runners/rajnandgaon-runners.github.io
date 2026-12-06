#!/usr/bin/env python3
"""Khardungla challenge: add new Strava club activities to khardungla-data.json.

Runs from GitHub Actions at 11 AM and 9 PM IST. Uses only the Python standard library.

Strava's club activity feed has no dates or ids, so each activity is
fingerprinted and remembered in data/strava-ledger.json; an activity is counted
once, the first time it is seen. Runs (incl. trail/treadmill) and walks count.

Env: STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET, STRAVA_REFRESH_TOKEN, STRAVA_CLUB_ID
Flags: --baseline  mark everything currently in the feed as seen, count nothing
       --dry-run   print what would change, write nothing
       --feed FILE read activities from a JSON file instead of Strava (testing)
"""
import argparse, hashlib, json, os, re, sys, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "khardungla.html")
DATA = os.path.join(ROOT, "khardungla-data.json")
LEDGER = os.path.join(ROOT, "data", "strava-ledger.json")
NAMES = os.path.join(ROOT, "data", "strava-names.json")
UNMATCHED = os.path.join(ROOT, "data", "strava-unmatched.json")
IST = timezone(timedelta(hours=5, minutes=30))
START = datetime(2026, 12, 7, tzinfo=IST)
END = datetime(2027, 3, 8, tzinfo=IST)
COUNTED = {"Run", "TrailRun", "VirtualRun", "Walk"}


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def roster():
    html = open(PAGE, encoding="utf-8").read()
    block = html[html.index("const TEAMS="):html.index("const GOAL=")]
    return re.findall(r'\["([^"]+)",\d+', block)


def norm(s):
    return re.sub(r"[^a-z ]", "", s.lower().replace("dr.", "").replace("dr ", "")).split()


def match(first, last, names):
    """Map Strava 'First L.' to a roster name if exactly one fits."""
    fw = norm(first)
    li = (norm(last) or [""])[0][:1]
    if not fw:
        return None
    hits = []
    for n in names:
        w = norm(n)
        if not w or w[0] != fw[0]:
            continue
        rest = w[1:]
        if not li or not rest or any(x.startswith(li) for x in rest):
            hits.append(n)
    return hits[0] if len(hits) == 1 else None


def token():
    body = urllib.parse.urlencode({
        "client_id": os.environ["STRAVA_CLIENT_ID"],
        "client_secret": os.environ["STRAVA_CLIENT_SECRET"],
        "refresh_token": os.environ["STRAVA_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    with urllib.request.urlopen("https://www.strava.com/oauth/token", body, timeout=30) as r:
        t = json.load(r)
    if t.get("refresh_token") and t["refresh_token"] != os.environ["STRAVA_REFRESH_TOKEN"]:
        print("::warning::Strava issued a new refresh token; update the STRAVA_REFRESH_TOKEN secret.")
    return t["access_token"]


def feed():
    tok = token()
    club = os.environ.get("STRAVA_CLUB_ID", "746980")
    out = []
    for page in range(1, 6):
        url = f"https://www.strava.com/api/v3/clubs/{club}/activities?per_page=200&page={page}"
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
        with urllib.request.urlopen(req, timeout=30) as r:
            items = json.load(r)
        out += items
        if len(items) < 200:
            break
    return out


def fingerprint(a):
    ath = a.get("athlete") or {}
    key = "|".join(str(x) for x in (
        ath.get("firstname"), ath.get("lastname"), a.get("name"), a.get("sport_type") or a.get("type"),
        round(a.get("distance") or 0), a.get("moving_time"), a.get("elapsed_time"),
        a.get("total_elevation_gain")))
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--feed")
    args = ap.parse_args()

    now = datetime.now(IST)
    names = roster()
    ledger = load(LEDGER, {"seen": {}})
    seen = ledger["seen"]
    mapping = load(NAMES, {})
    data = load(DATA, {"updates": []})
    items = json.load(open(args.feed, encoding="utf-8")) if args.feed else feed()

    added, unmatched = {}, load(UNMATCHED, {})
    # Names mapped since an earlier run: credit their parked activities now.
    for label in [l for l in unmatched if mapping.get(l) in names]:
        runner = mapping[label]
        for e in unmatched.pop(label):
            added[runner] = round(added.get(runner, 0) + e["km"], 2)
            if e["fp"] in seen:
                seen[e["fp"]].update(runner=runner, km=e["km"])
    for a in items:
        fp = fingerprint(a)
        if fp in seen:
            continue
        ath = a.get("athlete") or {}
        label = f"{ath.get('firstname', '')} {ath.get('lastname', '')}".strip()
        kind = a.get("sport_type") or a.get("type")
        km = round((a.get("distance") or 0) / 1000, 2)
        runner = mapping.get(label) or match(ath.get("firstname", ""), ath.get("lastname", ""), names)
        counts = (not args.baseline) and START <= now < END and kind in COUNTED and km > 0
        if counts and not runner:
            # Not a challenge runner we can identify: remember it so it can be mapped later.
            unmatched.setdefault(label, []).append({"fp": fp, "km": km, "type": kind, "seen": now.isoformat(timespec="minutes")})
        if counts and runner:
            added[runner] = round(added.get(runner, 0) + km, 2)
        seen[fp] = {"who": label, "runner": runner if counts else None, "km": km if counts and runner else 0,
                    "type": kind, "seen": now.isoformat(timespec="minutes"), "baseline": bool(args.baseline)}

    prev = data["updates"][-1]["km"] if data["updates"] else {}
    total = {n: round(prev.get(n, 0) + added.get(n, 0), 1) for n in names}
    print(f"{len(items)} activities in feed, new for challenge: {sum(added.values()):.1f} km across {len(added)} runners")
    for n, k in sorted(added.items(), key=lambda x: -x[1]):
        print(f"  +{k:6.1f} km  {n}")
    if unmatched:
        print("Unmatched Strava names (add to data/strava-names.json):", ", ".join(sorted(unmatched)))
    if args.dry_run:
        return
    if not args.baseline and START <= now < END:
        data["updates"].append({"at": now.isoformat(timespec="minutes"), "km": total})
    save(DATA, data)
    save(LEDGER, ledger)
    save(UNMATCHED, unmatched)


if __name__ == "__main__":
    sys.exit(main())
