#!/usr/bin/env python3
"""Build the public khardungla-weights.json from a PRIVATE weights file.

Private file (kept out of this repo): {"runners": {name: {"g": "M"|"F", "w": {"start": kg, "np": kg, ...}}}}
Public file holds only: gender, whether a start weight exists, change from start per
checkpoint (kg and %), and team totals/averages at each team's latest weigh-in.
Usage: weights_publish.py PRIVATE.json
"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CPS = ["start", "np", "kt", "sp", "mm", "leh"]
h = open(os.path.join(ROOT, "khardungla.html"), encoding="utf-8").read()
teams = re.findall(r'\{id:"(\w+)",name:"[^"]+".*?runners:\[(.*?)\]\]\}', h, re.S)
priv = json.load(open(sys.argv[1], encoding="utf-8"))["runners"]
pub = {"runners": {}, "teams": {}}
for n, o in priv.items():
    w = {k: float(v) for k, v in (o.get("w") or {}).items() if v}
    r = {"g": o.get("g", ""), "s": 1 if "start" in w else 0, "d": {}, "p": {}}
    for k in CPS[1:]:
        if k in w and "start" in w:
            r["d"][k] = round(w[k] - w["start"], 1)
            r["p"][k] = round((w[k] - w["start"]) / w["start"] * 100, 1)
    pub["runners"][n] = r
for tid, body in teams:
    names = re.findall(r'\["([^"]+)"', body)
    latest = []
    for n in names:
        w = (priv.get(n) or {}).get("w") or {}
        ks = [k for k in CPS if w.get(k)]
        if ks:
            latest.append((float(w[ks[-1]]), float(w["start"]) if w.get("start") and ks[-1] != "start" else None))
    tot = sum(x for x, _ in latest)
    pairs = [(x, s) for x, s in latest if s]
    pub["teams"][tid] = {"n": len(latest), "total": round(tot, 1), "avg": round(tot / len(latest), 1) if latest else 0,
                         "dPct": round(sum(x - s for x, s in pairs) / sum(s for _, s in pairs) * 100, 2) if pairs else None}
json.dump(pub, open(os.path.join(ROOT, "khardungla-weights.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({t: v for t, v in pub["teams"].items()})
