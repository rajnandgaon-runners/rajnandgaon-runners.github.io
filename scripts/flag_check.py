#!/usr/bin/env python3
"""Flag suspicious activities in a feed file (MURLI 18 Dec: keep highlighting slow/odd ones).
Usage: flag_check.py FEED.txt   (lines id|name|MM-DD HH:MM|km|type|elapsed_s)
Flags: runs slower than 15:00/km (elapsed), any recording over 4 h, walks faster than 6:00/km."""
import sys
for line in open(sys.argv[1], encoding="utf-8"):
    p = line.rstrip("\n").split("|")
    if len(p) < 6 or not p[5].strip() or not float(p[3] or 0):
        continue
    km, el, typ = float(p[3]), float(p[5]), p[4] or "Run"
    pace = el / 60 / km
    why = []
    if typ == "Run" and pace > 15: why.append(f"pace {int(pace)}:{int(pace % 1 * 60):02d}/km")
    if el > 4 * 3600: why.append(f"recording {int(el // 3600)}h{int(el % 3600 // 60):02d}")
    if typ == "Walk" and pace < 6: why.append(f"walk at {pace:.1f} min/km")
    if why:
        print(f"{p[1]} | {p[2]} | {km} km {typ} | id {p[0]} | " + ", ".join(why))
