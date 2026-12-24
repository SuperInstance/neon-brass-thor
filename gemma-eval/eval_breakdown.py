#!/usr/bin/env python3
"""Per-phase / per-intent breakdown of decision-eval rows (all seeds pooled)."""
import json, collections, statistics, sys
from pathlib import Path
BASE=Path.home()/"neon-brass-thor/system/gemma-eval"
items=[json.loads(l) for l in open(BASE/"eval_v2.jsonl")]
def load(model):
    rows=[]
    for s in (0,1,2):
        p=BASE/f"results/{model}-s{s}.jsonl"
        if p.exists(): rows+=[json.loads(l) for l in open(p)]
    return rows
def agg(rows, keyfn):
    g=collections.defaultdict(list)
    for r in rows: g[keyfn(r)].append(r["agreement"])
    return {k:(round(statistics.mean(v),3), len(v)) for k,v in sorted(g.items())}
for model in sys.argv[1:]:
    rows=load(model)
    if not rows: print(model, "no rows"); continue
    byid={i["id"]:i for i in items}
    for r in rows:
        it=byid.get(r.get("id")) or items[r["idx"]]
        r["_phase"]=it["phase"]; r["_intent"]=(it["reference_intent"][0].split(":")[0] if it["reference_intent"] else "none")
        r["_faction"]=it["faction"]
    print(f"=== {model} n={len(rows)} agreement={statistics.mean(r[chr(97)+chr(103)+chr(114)+chr(101)+chr(101)+chr(109)+chr(101)+chr(110)+chr(116)] for r in rows):.3f}")
    print(" by phase:", agg(rows, lambda r: r["_phase"]))
    print(" by intent:", agg(rows, lambda r: r["_intent"]))
    print(" by faction:", agg(rows, lambda r: r["_faction"]))
    print(" valid_call_rate:", round(sum(r["n_valid"] for r in rows)/max(sum(r["n_calls"] for r in rows),1),3))
    print(" parse_rate:", round(statistics.mean(1.0 if r["parsed"] else 0.0 for r in rows),3))
