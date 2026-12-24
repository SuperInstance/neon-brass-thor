#!/usr/bin/env python3
"""Summarise a league batch from Gemma-seat perspective (coordinator).

Usage: summarise_batch.py <batch_dir> [match_id_substring]
Gemma seat = player 0 (first-named seat in these batches; faction from
match_id order). Reports W-L-D, mean return (match_end returns[0]),
rejection rate and median latency over Gemma decisions, gathered ratio.
"""
import json, pathlib, statistics, sys

bd = pathlib.Path(sys.argv[1])
substr = sys.argv[2] if len(sys.argv) > 2 else ""
files = sorted(f for f in bd.glob("*.jsonl") if substr in f.name)
W = L = D = 0
returns, rej_rates, lat, gathered = [], [], [], []
for f in files:
    end = None
    cmds = rej = 0
    for line in open(f):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("type") == "match_end":
            end = d
        elif d.get("type") == "decision" and d.get("player") == 0:
            results = d.get("results") or []
            cmds += len(results)
            rej += sum(1 for r in results if isinstance(r, dict) and not r.get("ok", True))
            if d.get("latency_ms") is not None:
                lat.append(d["latency_ms"])
    if end is None:
        print(f"{f.name}: NO match_end")
        continue
    w = end.get("winner")
    if w == 0:
        W += 1
    elif w == 1:
        L += 1
    else:
        D += 1
    rets = end.get("returns") or (end.get("stats") or {}).get("returns")
    if rets:
        returns.append(rets[0])
    st = end.get("stats") or {}
    if "0" in st and "1" in st and st["1"].get("resources_gathered"):
        gathered.append(st["0"]["resources_gathered"] / st["1"]["resources_gathered"])
    if cmds:
        rej_rates.append(rej / cmds)
    print(f"{f.name}: winner={w} ticks={end.get('ticks')} return={rets[0] if rets else '?'}")
print(f"== {bd.name} [{substr}] n={len(files)} W-L-D {W}-{L}-{D} "
      f"mean_return={statistics.mean(returns):.2f} " if returns else f"== {bd.name} n={len(files)} W-L-D {W}-{L}-{D} ",
      f"rej={statistics.mean(rej_rates):.3f} " if rej_rates else "",
      f"lat_med={statistics.median(lat):.0f}ms " if lat else "",
      f"gathered_ratio={statistics.mean(gathered):.2f}" if gathered else "")
