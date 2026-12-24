#!/usr/bin/env python3
import json, statistics, math, os, collections
P = os.path.expanduser("~/neon-brass-thor/system/gemma-eval/perf/probe-rows.jsonl")
rows = [json.loads(l) for l in open(P)] if os.path.exists(P) else []
def pct(v, p):
    v = sorted(v); k = (len(v)-1)*p/100; f = math.floor(k); c = math.ceil(k)
    return v[int(k)] if f == c else v[f]*(c-k)+v[c]*(k-f)
def s(v):
    v = [x for x in v if x is not None]
    if not v: return "—"
    return f"{statistics.median(v):.0f} / {pct(v,90):.0f} (n={len(v)})"
groups = collections.defaultdict(list)
for r in rows: groups[(r["stack"], r.get("variant",""), r["level"], r["cache"])].append(r)
print(f"rows={len(rows)} clean={sum(1 for r in rows if not r['contaminated'])}")
for k in sorted(groups):
    rs = [r for r in groups[k] if not r["contaminated"]]
    allr = groups[k]
    print(f"\n== {k} clean={len(rs)}/{len(allr)}")
    if not rs: continue
    print(" ptok med", statistics.median([r["prompt_tokens"] for r in rs if r["prompt_tokens"]]),
          "ctok med", statistics.median([r["completion_tokens"] for r in rs if r["completion_tokens"] is not None]))
    print(" wall_ms med/p90", s([r["wall_ms"] for r in rs]))
    print(" ttft_ms med/p90", s([r["ttft_ms"] for r in rs]))
    print(" prompt_eval_ms med/p90", s([r["prompt_eval_ms"] for r in rs]))
    print(" eval_ms med/p90", s([r["eval_ms"] for r in rs]))
    pr = [1000*r["prompt_tokens"]/r["prompt_eval_ms"] for r in rs if r["prompt_tokens"] and r["prompt_eval_ms"]]
    dr = [1000*r["completion_tokens"]/r["eval_ms"] for r in rs if r["completion_tokens"] and r["eval_ms"]]
    if pr: print(" prefill tok/s med", round(statistics.median(pr)))
    if dr: print(" decode tok/s med", round(statistics.median(dr),1), "p10", round(pct(dr,10),1), "p90", round(pct(dr,90),1))
    tc = [r.get("thinking_chars") or 0 for r in rs]
    print(" thinking_chars med/max", statistics.median(tc), max(tc))
    ld = [r["load_ms"] for r in rs if r.get("load_ms")]
    if ld: print(" load_ms values", [round(x) for x in ld])
# prefill slope across levels (nonce = cold)
print("\n### prefill slope: prompt_eval_ms vs prompt_tokens (clean)")
for stack in ("ollama","llama"):
    for cache in ("nonce","rotate"):
        rs = [r for r in rows if r["stack"]==stack and r["cache"]==cache and not r["contaminated"] and r["prompt_tokens"] and r["prompt_eval_ms"] and (r.get("variant","") in ("","thinkon") or True)]
        rs = [r for r in rs if "thinkon" not in (r.get("variant") or "")]
        if len(rs) < 8: continue
        xs=[r["prompt_tokens"] for r in rs]; ys=[r["prompt_eval_ms"] for r in rs]
        n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
        b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs); a=my-b*mx
        ss=sum((y-(a+b*x))**2 for x,y in zip(xs,ys)); st=sum((y-my)**2 for y in ys)
        print(f"{stack} {cache}: n={n} peval = {a:.0f} + {b:.4f} ms/tok ({b*1000:.0f} ms/1k, {1000/b:.0f} tok/s) R2={1-ss/st:.3f}")
