#!/usr/bin/env python3
"""Decision-eval runner: replicates halo_task/eval.py exactly (same items, tools,
per-item seed = seed*100003+index, same score_item/aggregate), but pauses
between items while a league match is live, and resumes from partial output.
Usage: run_eval_guarded.py MODEL SEED OUTPREFIX"""
import json, statistics, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.home()/"neon-brass-thor/system/gemma-eval/halo-src/competition/neon_brass/halo_task"))
from items import read_jsonl, items_ruleset, check_rules_only  # noqa
from score import aggregate, load_tools, score_item, tools_by_name  # noqa
import backend_openai  # noqa

def match_live():
    r=subprocess.run(["pgrep","-f","cli_main.gd -- --match="],capture_output=True)
    return r.returncode==0

def main():
    model, seed, outprefix = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    items=read_jsonl(str(Path.home()/"neon-brass-thor/system/gemma-eval/eval_v2.jsonl"))
    rs=items_ruleset(items); check_rules_only(items)
    tools=load_tools(rs); spec=tools_by_name(tools)
    backend=backend_openai.Backend("http://127.0.0.1:11434", model, 0.7, 384, 1)
    outp=Path(outprefix+".jsonl"); rows=[]
    done=0
    if outp.exists():
        rows=[json.loads(l) for l in open(outp)]; done=len(rows)
        print(f"resume: {done} rows present", flush=True)
    t0=time.time(); waited=0.0
    with open(outp,"a") as f:
        for idx in range(done, len(items)):
            w0=time.time()
            while match_live():
                time.sleep(1)
            waited+=time.time()-w0
            reply=backend._one(items[idx]["messages"], tools, seed*100003+idx)
            row=dict(score_item(items[idx], reply, spec), seed=seed, reply=reply, idx=idx)
            rows.append(row); f.write(json.dumps(row,ensure_ascii=False)+"\n"); f.flush()
            if idx%25==0: print(f"item {idx}/{len(items)} waited_total={waited:.0f}s", flush=True)
    agg=aggregate(rows)
    summary={"model":model,"backend":"openai","items":len(items),"seeds":[seed],
             "agreement":agg["agreement"],"per_seed":{str(seed):dict(agg,seconds=round(time.time()-t0,1),waited_s=round(waited,1))}}
    Path(outprefix+"-summary.json").write_text(json.dumps(summary,indent=1))
    print(json.dumps(summary,indent=1))
if __name__=="__main__": main()
