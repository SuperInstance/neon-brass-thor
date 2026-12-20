#!/usr/bin/env python3
"""Independent playtest check: public Neon Brass ladder vs Thor disk truth.

W-D-L recomputed from the raw league standings files (not the exporter
outbox); ratings verified as the rating_after chain of the posted result
payloads. Run on the Thor.
"""
import collections
import glob
import json
import urllib.request

BASE = "https://thor-plane.casey-digennaro.workers.dev"
SYS = "/home/caseydigennaro/neon-brass-thor/system"

req = urllib.request.Request(
    f"{BASE}/api/neon-brass/ladder",
    headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"},
)
ladder = json.load(urllib.request.urlopen(req))
pub = {s["bot_id"]: s for s in ladder["standings"]}
print("headline season:", ladder["season"]["season_id"])

v2 = [
    "league-20261219-b",
    "league-20261219-b-ab2-cap-gemma",
    "league-20261219-b-ab2-cap-hard",
    "league-20261219-b-ab2-qwen-gemma",
    "league-20261219-b-ab2-qwen-hard",
]
wdl = collections.defaultdict(lambda: [0, 0, 0])


def slug(seat):
    return "neon:" + seat.replace("profile:", "").replace(":", "-")


for b in v2:
    s = json.load(open(f"{SYS}/results/{b}-standings.json"))
    for m in s["recent_matches"]:
        if not m.get("verified") or m.get("status") != "ok":
            continue
        seats = m["seats"]
        if m["winner"] == 2:
            wdl[slug(seats[0])][1] += 1
            wdl[slug(seats[1])][1] += 1
        else:
            wdl[slug(seats[m["winner"]])][0] += 1
            wdl[slug(seats[1 - m["winner"]])][2] += 1

ok = True
for bot, s in sorted(pub.items()):
    w, d, l = wdl[bot]
    match = w == s["wins"] and (w + d + l) == s["matches"]
    ok = ok and match
    print(f"{bot}: disk W-D-L {w}-{d}-{l} vs public {s['wins']} wins / {s['matches']} matches "
          f"{'OK' if match else 'MISMATCH'}")

last = {}
for f in glob.glob(f"{SYS}/results/plane-outbox/*.result.json"):
    r = json.load(open(f))
    if r["season_id"] != "neon-v2":
        continue
    for p in r["participants"]:
        if p["bot_id"] not in last or r["played_at"] > last[p["bot_id"]][0]:
            last[p["bot_id"]] = (r["played_at"], p["rating_after"], p["rd_after"])

for bot, s in sorted(pub.items()):
    t, ra, rd = last[bot]
    match = ra == s["rating"] and abs(rd - s["rd"]) < 0.05
    ok = ok and match
    print(f"{bot}: rating chain disk {ra} (rd {rd}) vs public {s['rating']} (rd {s['rd']}) "
          f"{'OK' if match else 'MISMATCH'}")

print("ALL OK" if ok else "FAILURES PRESENT")
