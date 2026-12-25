#!/usr/bin/env python3
"""Triple R Index and Growth Index -> khardungla-index.json (read by triple-r.html and the home page).

Usage: index_update.py [YYYY-MM-DD]   (last day to show; default: today from 8:30 PM IST, else yesterday)
activity_log.py runs this by itself, so every 11 AM / 9 PM km update refreshes both indices.

January 2019 = 1000. Monthly points to Nov 2026 and days to 13 Dec 2026 are fixed (data/index-history.json).
From 14 Dec 2026 the days come from khardungla-activities.json, always recalculated (late uploads):
- Triple R Index: 7-day average of the counted km (longest activity per runner per day, nothing starting
  11 PM-4 AM), no runner above 5%. Chain-linked: day / previous day for the same runners, so somebody
  new changes nothing; they count from 30 days after their first activity.
- Growth Index: 7-day average of ALL run km (walks left out), new runners included, against January 2019.
Teams play no part. Murli Khandelwal is left out on every day (his request, 21 Dec).
"""
import json, os, sys
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "khardungla-activities.json")
HIST = os.path.join(ROOT, "data", "index-history.json")
EXC = os.path.join(ROOT, "data", "rule-exceptions.json")
OUT = os.path.join(ROOT, "khardungla-index.json")
LINK, OLD, CAP, WAIT = date(2026, 12, 14), date(2026, 12, 24), 0.05, 30
LEFT_OUT = {"Murli Khandelwal"}
RUNS = {"Run", "TrailRun", "VirtualRun"}
IST = timezone(timedelta(hours=5, minutes=30))
DAY = timedelta(days=1)


def load(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except FileNotFoundError:
        if default is None:
            raise
        return default


def capped(v):
    """Total with no runner above CAP of that total."""
    s = sorted(v, reverse=True)
    if not s or s[0] <= CAP * sum(s):
        return sum(s)
    for k in range(1, min(len(s), int(1 / CAP))):
        limit = CAP * sum(s[k:]) / (1 - k * CAP)
        if s[k] <= limit:
            return limit / CAP
    return sum(s)


def read_log():
    ok = set(load(EXC, {}))
    counted, runs, active, first = defaultdict(dict), defaultdict(float), defaultdict(set), {}
    for who, acts in load(LOG)["runners"].items():
        if who in LEFT_OUT:
            continue
        for e in acts:  # [MM-DD HH:MM, km, type, id, (why not counted), (real km)]
            m = int(e[0][:2])
            d, h = date(2026 if m >= 7 else 2027, m, int(e[0][3:5])), int(e[0][6:8] or 12)
            first[who] = min(first.get(who, d), d)
            if e[2] in RUNS:
                runs[d] += e[5] if len(e) > 5 else e[1]
                active[f"{d:%Y-%m}"].add(who)
            if (len(e) > 4 and e[4]) or ((h >= 23 or h < 4) and e[3] not in ok):
                continue
            counted[d][who] = max(counted[d].get(who, 0), e[1])
    return counted, runs, active, first


def build(last=None):
    hist = load(HIST)
    now = datetime.now(IST)
    last = last or (now.date() if (now.hour, now.minute) >= (20, 30) else now.date() - DAY)
    counted, log_runs, active, first = read_log()
    runs = {date.fromisoformat(k): v for k, v in hist["runs_daily"].items()}
    runs.update({d: v for d, v in log_runs.items() if d >= LINK})
    base = hist["monthly"][0][2] / 31  # km per day in January 2019

    def week(d, runners):
        days = [d - DAY * i for i in range(7)]
        return capped([sum(counted[x].get(r, 0) for x in days) for r in runners])

    def growth(d):
        return round(sum(runs.get(d - DAY * i, 0) for i in range(7)) / 7 / base * 1000, 1)

    monthly = [[ym, rrr, round(km / monthrange(int(ym[:4]), int(ym[5:]))[1] / base * 1000, 1), km, n]
               for ym, rrr, km, n in hist["monthly"]]
    daily = [[d, rrr, growth(date.fromisoformat(d)), km, round(runs[date.fromisoformat(d)], 1)]
             for d, rrr, km in hist["rrr_daily"]]
    value, d = daily[-1][1], LINK + DAY
    while d <= last:
        same = [r for r, f in first.items() if f <= OLD or (d - f).days >= WAIT]
        before = week(d - DAY, same)
        value = value * week(d, same) / before if before else value
        daily.append([d.isoformat(), round(value, 1), growth(d), round(sum(counted[d].values()), 1), round(runs.get(d, 0), 1)])
        d += DAY

    # months after Nov 2026: Triple R = last day, Growth = average per day so far
    for ym in sorted({x[0][:7] for x in daily}):
        rows = [x for x in daily if x[0][:7] == ym]
        km = sum(x[4] for x in rows)
        n = len(active[ym])
        if ym == "2026-12":
            n = max(n, hist["runners_dec_2026"])
        monthly.append([ym, rows[-1][1], round(km / len(rows) / base * 1000, 1), round(km), n, len(rows)])

    yearly = []
    for y in range(2019, last.year + 1):
        ms = [m for m in monthly if m[0][:4] == str(y)]
        size = [m[5] if len(m) > 5 else monthrange(y, int(m[0][5:]))[1] for m in ms]
        km = sum(m[3] for m in ms)
        rrr = sum(m[1] * s for m, s in zip(ms, size) if len(m) == 5) + sum(x[1] for x in daily if x[0][:4] == str(y))
        yearly.append([y, round(rrr / sum(size), 1), round(km / sum(size) / base * 1000, 1), km, round(km / sum(size), 1),
                       round(sum(m[4] for m in ms) / len(ms))])
    out = {"updated": now.isoformat(timespec="minutes"), "asOf": daily[-1][0], "monthly": monthly, "daily": daily, "yearly": yearly}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(json.dumps(out, ensure_ascii=False).replace("], [", "],\n[") + "\n")
    a, b = daily[-2:]
    print(f"Index {b[0]}: Triple R {b[1]} ({b[1] - a[1]:+.1f}), Growth {b[2]} ({b[2] - a[2]:+.1f})")
    return out


if __name__ == "__main__":
    build(date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None)
