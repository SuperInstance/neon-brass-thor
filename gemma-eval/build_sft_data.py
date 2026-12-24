#!/usr/bin/env python3
"""Build LoRA SFT rows from Gemma league traces.
Clean rows: decisions whose commands all succeeded (target = PLAN + calls).
Corrected rows: decisions with rejections; target = the surviving valid calls
(PLAN kept only if it does not mention a dropped order). Hold-out: Gemma vs
scripted:hard seed 3 matches are excluded (league validation set)."""
import json, collections, re
from pathlib import Path
B=Path.home()/"neon-brass-thor/system/results/batches"
OUT=Path.home()/"neon-brass-thor/system/gemma-eval/sft"
OUT.mkdir(exist_ok=True)

def mentions(plan, cmd):
    words=[str(cmd.get(k,"")) for k in ("building","unit_type","tool")]
    return any(w and w.lower() in plan.lower() for w in words)

rows=[]; stats=collections.Counter(); seen=collections.Counter()
for batch in ["league-20261219-b","playtest-20261219"]:
    m=json.load(open(B/batch/"manifest.json"))
    for x in m["matches"]:
        labels=x["labels"]; gi=[i for i,c in enumerate(labels) if "gemma" in c]
        if not gi: continue
        gi=gi[0]
        if "scripted:hard" in labels[1-gi] and x["seed"]==3:
            stats["holdout_match"]+=1; continue
        tr=[json.loads(l) for l in open(x["summary"]["trace"])]
        dec=[r for r in tr if r["type"]=="decision" and r["player"]==gi]
        # spread: bucket by tick band, cap 80/match
        picked=[]
        for r in dec:
            pm=r.get("prompt_meta") or {}
            if not pm.get("user_prompt") or not pm.get("system_prompt"): continue
            cmds=r["commands"]; res=r["results"]
            ok=[c for c,rr in zip(cmds,res) if rr.get("ok")]
            bad=[c for c,rr in zip(cmds,res) if not rr.get("ok")]
            nonwait=[c for c in ok if c.get("tool")!="wait"]
            if not nonwait: continue
            plan=(r.get("thinking") or "").strip()
            if not bad:
                kind="clean"; calls=ok; tgt_plan=plan
            else:
                kind="corrected"; calls=ok
                tgt_plan=plan if not any(mentions(plan,c) for c in bad) else "PLAN: Carry out the orders that can be done now and keep production moving."
                stats["corrected_dropped_cmds"]+=len(bad)
            key=(r["obs"]["resources"]["brass"]//100, r["obs"]["resources"]["pop"],
                 tuple(sorted(c.get("tool") for c in calls)))
            if seen[key]>=3: stats["dedupe_skip"]+=1; continue
            seen[key]+=1
            picked.append(dict(kind=kind, match=x["match_id"], tick=r["tick"],
                messages=[{"role":"system","content":pm["system_prompt"]},{"role":"user","content":pm["user_prompt"]}],
                plan=tgt_plan, calls=calls, ruleset=x["summary"].get("ruleset") or pm.get("ruleset")))
        # cap 80 per match, evenly by tick
        if len(picked)>80:
            step=len(picked)/80; picked=[picked[int(i*step)] for i in range(80)]
        rows+=picked; stats["matches_used"]+=1
# wait rows: small share from clean waits
stats["rows_total"]=len(rows)
stats["rows_clean"]=sum(1 for r in rows if r["kind"]=="clean")
stats["rows_corrected"]=sum(1 for r in rows if r["kind"]=="corrected")
with open(OUT/"gemma-sft-rows.jsonl","w") as f:
    for r in rows: f.write(json.dumps(r,ensure_ascii=False)+"\n")
print(json.dumps(dict(stats),indent=1))
print("sample corrected:", json.dumps([r for r in rows if r["kind"]=="corrected"][0]["calls"])[:200])
