#!/usr/bin/env python3
"""Wave 6 highlights: trace-rendered headline frame + hash/latency chart."""
import json, statistics
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
SYS = Path.home() / "neon-brass-thor/system"
OUT = SYS / "docs/wide"; RES = SYS / "results/wide6"
trace = RES / "online_82MX33_p1.jsonl"
per, meta, peak_tick, peak = {}, {}, 0, -1
for line in trace.read_text().splitlines():
    r = json.loads(line)
    if r.get("type") == "match_start": meta["controllers"] = r.get("controllers", [])
    elif r.get("type") == "match_end": meta.update(winner=r.get("winner"), final_hash_hex=r.get("final_hash_hex"), ticks=r.get("ticks"))
    elif r.get("type") == "decision" and r.get("player") == 1:
        units = (r.get("obs") or {}).get("own", {}).get("units", {})
        if isinstance(units, dict): units = list(units.values())
        army = sum(1 for u in units if isinstance(u, dict) and u.get("type") != "worker")
        if army > peak: peak, peak_tick = army, r["tick"]
for line in trace.read_text().splitlines():
    r = json.loads(line)
    if r.get("type") == "decision" and r.get("tick", 0) <= peak_tick:
        per[r["player"]] = r.get("obs") or {}
mp = next(iter(per.values())).get("map", {"w": 72, "h": 72}); W, H = mp.get("w", 72), mp.get("h", 72)
colors = ["#1565c0", "#c62828"]
fig, ax = plt.subplots(figsize=(9, 9)); ax.set_xlim(0, W); ax.set_ylim(0, H)
ax.set_aspect("equal"); ax.set_facecolor("#f5f0e1")
for p, obs in sorted(per.items()):
    own = obs.get("own", {}) or {}; col = colors[p % 2]; hq = own.get("hq") or {}
    if hq:
        ax.scatter([hq.get("x", 0)], [hq.get("y", 0)], marker="*", s=420, c=col, edgecolors="k", zorder=5)
        ax.annotate(f"P{p} HQ", (hq.get("x", 0), hq.get("y", 0)), fontsize=9, xytext=(5, 5), textcoords="offset points")
    for b in own.get("buildings", []) or []:
        if isinstance(b, dict):
            ax.add_patch(patches.Rectangle((b.get("x", 0) - 1, b.get("y", 0) - 1), 2, 2, facecolor=col, alpha=0.55, edgecolor="k", linewidth=0.5))
    units = own.get("units", {})
    if isinstance(units, dict): units = list(units.values())
    for u in units:
        if isinstance(u, dict):
            marker = {"worker": "o", "infantry": "^", "tank": "s"}.get(u.get("type"), "x")
            size = {"worker": 26, "infantry": 52, "tank": 90}.get(u.get("type"), 40)
            ax.scatter([u.get("x", 0)], [u.get("y", 0)], marker=marker, s=size, c=col, edgecolors="k", linewidths=0.4, zorder=4)
ax.set_title(f"Wave 6 cross-box headline (trace-rendered): ProArt scripted:normal beat Thor wide-gemma-v2f\nHQ @ tick 7640, hash bb0649d2 both sides, frame tick {peak_tick} v2f army peak {peak}", fontsize=10)
ax.grid(True, alpha=0.2); fig.tight_layout(); fig.savefig(OUT / "wide6-best-frame.png", dpi=140); plt.close(fig)
print("wrote wide6-best-frame.png peak", peak, peak_tick)
