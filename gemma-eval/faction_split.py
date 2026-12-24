#!/usr/bin/env python3
"""Seat (a) faction-split agreement (decisive test for Suits passivity).

For each row file given: agreement by faction with 95% CI, hackers-suits
difference with CI, zero-agreement rate, valid-call rate by faction, and
intent x faction agreement. Items: eval_v2.jsonl (156 suits / 144 hackers).
Usage: faction_split.py results/<prefix>-s0.jsonl [more files pooled...]
"""
import json, math, statistics, collections, sys
from pathlib import Path

BASE = Path.home() / "neon-brass-thor/system/gemma-eval"
items = {i["id"]: i for i in (json.loads(l) for l in open(BASE / "eval_v2.jsonl"))}

def ci(v):
    m = statistics.mean(v); se = statistics.pstdev(v) / math.sqrt(len(v))
    return m, (m - 1.96 * se, m + 1.96 * se)

rows = []
for f in sys.argv[1:]:
    rows += [json.loads(l) for l in open(BASE / f)]
for r in rows:
    it = items[r["id"]]
    r["_faction"] = it["faction"]
    r["_intent"] = it["reference_intent"][0].split(":")[0] if it["reference_intent"] else "none"

print(f"n={len(rows)} rows from {sys.argv[1:]}")
g = collections.defaultdict(list)
for r in rows: g[r["_faction"]].append(r)
res = {}
for f in ("hackers", "suits"):
    v = [r["agreement"] for r in g[f]]
    m, c = ci(v)
    valid = sum(r["n_valid"] for r in g[f]) / max(1, sum(r["n_calls"] for r in g[f]))
    zr = sum(1 for x in v if x == 0) / len(v)
    res[f] = v
    print(f"{f}: n={len(v)} agreement={m:.4f} CI95=({c[0]:.3f},{c[1]:.3f}) zero-rate={zr:.3f} valid={valid:.4f}")
a, b = res["hackers"], res["suits"]
d = statistics.mean(a) - statistics.mean(b)
se = math.sqrt(statistics.pstdev(a)**2/len(a) + statistics.pstdev(b)**2/len(b))
print(f"hackers-suits diff={d:+.4f} CI95=({d-1.96*se:+.3f},{d+1.96*se:+.3f})")
print("intent x faction (agreement, n>=4):")
ig = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows: ig[r["_intent"]][r["_faction"]].append(r["agreement"])
for intent in sorted(ig):
    parts = []
    for f in ("hackers", "suits"):
        v = ig[intent][f]
        parts.append(f"{f} {statistics.mean(v):.3f} (n={len(v)})" if len(v) >= 4 else f"{f} n={len(v)}")
    print(f"  {intent}: " + " | ".join(parts))

# --- composition adjustment (appended 2026-12-20) ---
# Null: per-intent skill is faction-independent; faction agreement
# differences arise only from intent composition (workers refs are
# 23 suits / 5 hackers; train 26 hackers / 10 suits). Predicted faction
# agreement = sum over intents of share_f(intent) * pooled skill(intent).
# Observed - predicted is the faction-specific residual.
import random
skills = {}
ig2 = collections.defaultdict(list)
for r in rows: ig2[r["_intent"]].append(r["agreement"])
for k, v in ig2.items(): skills[k] = statistics.mean(v)
comp = {}
for f in ("hackers", "suits"):
    sel = [r for r in rows if r["_faction"] == f]
    comp[f] = sum(skills[r["_intent"]] for r in sel) / len(sel)
    obs = statistics.mean([r["agreement"] for r in sel])
    print(f"{f}: observed {obs:.4f} composition-predicted {comp[f]:.4f} residual {obs-comp[f]:+.4f}")
pred_diff = comp["hackers"] - comp["suits"]
print(f"predicted diff (composition only) {pred_diff:+.4f}; observed diff {d:+.4f}; residual diff {d-pred_diff:+.4f}")
rng = random.Random(20261220)
resid = []
for _ in range(2000):
    samp = [rows[rng.randrange(len(rows))] for _ in rows]
    sk = {}
    tmp = collections.defaultdict(list)
    for r in samp: tmp[r["_intent"]].append(r["agreement"])
    for k, v in tmp.items(): sk[k] = statistics.mean(v)
    vals = {}
    ok = True
    for f in ("hackers", "suits"):
        sel = [r for r in samp if r["_faction"] == f]
        if not sel: ok = False; break
        vals[f] = statistics.mean([r["agreement"] for r in sel]) - sum(sk[r["_intent"]] for r in sel) / len(sel)
    if ok: resid.append(vals["hackers"] - vals["suits"])
resid.sort()
print(f"residual diff bootstrap 95% CI ({resid[int(0.025*len(resid))]:+.3f},{resid[int(0.975*len(resid))]:+.3f})")
# workers detail: what the model does on workers-reference states
wrows = [r for r in rows if r["_intent"] == "workers"]
print(f"workers-reference rows: {len(wrows)}")
for r in wrows:
    print(" ", r["id"], r["_faction"], "ref:", items[r["id"]]["reference_intent"], "model:", r["intent"], "agr:", r["agreement"])
