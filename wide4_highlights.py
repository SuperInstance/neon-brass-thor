#!/usr/bin/env python3
"""Wave 4 highlights: economy curves (median workers vs tick) for base
gemma3:4b (Wave 1), tuned seat(s) (wide4 batches), SFT v2f reference
(Wave 1); plus a trace-rendered best-frame summary PNG (unit positions at
the tuned seat's peak-army decision). Game-rendered frame route is broken
on this box (make_video.sh ffmpeg crf, Waves 2-3) — labelled trace render."""
import json, glob, statistics, collections, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SYS = Path.home() / "neon-brass-thor/system"
OUT = SYS / "docs/wide"

def seat_series(batch_glob):
    """tick bucket -> list of worker counts (LLM seat side only)."""
    buckets = collections.defaultdict(list)
    best = None  # (army, tick, obs, match)
    for f in sorted(glob.glob(str(SYS / f"results/batches/{batch_glob}/*.jsonl"))):
        if "scripted-hard_vs_scripted" in f or "quarantine" in f:
            continue
        for line in open(f):
            r = json.loads(line)
            if r.get("type") != "decision" or r.get("controller") != "llm":
                continue
            obs = r.get("obs") or {}
            units = (obs.get("own") or {}).get("units") or {}
            if isinstance(units, dict):
                units = list(units.values())
            types = collections.Counter(u.get("type") for u in units if isinstance(u, dict))
            buckets[r["tick"] // 500 * 500].append(types.get("worker", 0))
            army = sum(types.values())  # peak own units (army stayed 0; economy peak)
            if best is None or army > best[0]:
                best = (army, r["tick"], obs, r.get("match_id"))
    xs = sorted(buckets)
    ys = [statistics.median(buckets[x]) for x in xs]
    return xs, ys, best

series = [("base gemma3:4b (Wave 1)", "wide1-wide-gemma3-4b", "#c0392b"),
          ("SFT v2f reference (Wave 1)", "wide1-wide-gemma-v2f", "#2471a3")]
for tag in sys.argv[1:]:
    series.append((f"tuned {tag}", f"wide4-{tag}", "#1e8449"))

fig, ax = plt.subplots(figsize=(10, 5.5))
best_overall = None
for label, globpat, color in series:
    xs, ys, best = seat_series(globpat)
    if xs:
        ax.plot(xs, ys, marker="o", ms=3, label=label, color=color)
    if label.startswith("tuned") and best:
        best_overall = (label, best)
ax.axvline(4000, ls="--", color="grey", lw=1)
ax.text(4050, ax.get_ylim()[1] * 0.95, "workers@4000 gate", fontsize=8, color="grey")
ax.set_xlabel("tick"); ax.set_ylabel("median workers (LLM seat)")
ax.set_title("Wave 4 — economy conversion: base vs tuned vs SFT reference")
ax.legend(); ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(OUT / "wide4-economy-curves.png", dpi=130)
print("wrote wide4-economy-curves.png")

if best_overall:
    label, (army, tick, obs, match) = best_overall
    fig, ax = plt.subplots(figsize=(7, 7))
    def plot_units(side, marker, color, lab):
        units = (obs.get(side) or {}).get("units") or {}
        if isinstance(units, dict):
            units = list(units.values())
        for u in units:
            if isinstance(u, dict) and "x" in u:
                ax.scatter(u["x"], u["y"], marker=marker, c=color, s=40)
        ax.scatter([], [], marker=marker, c=color, label=lab)
    plot_units("own", "o", "#1e8449", "tuned seat units")
    # enemy units may be under obs['enemy'] or visible list; best effort
    for key in ("enemy", "enemies", "visible_enemies"):
        if key in obs:
            plot_units(key, "x", "#c0392b", "enemy (visible)")
            break
    ax.set_title(f"Wave 4 best frame (trace-rendered): {label}\n{match} tick {tick}, own units {army} (army 0)")
    ax.set_xlabel("x"); ax.set_ylabel("y"); ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "wide4-best-frame.png", dpi=130)
    print(f"wrote wide4-best-frame.png army={army} tick={tick} match={match}")
