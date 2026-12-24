#!/usr/bin/env python3
"""Gemma lane league programme (coordinator-run, gated):
L1 v1 top-ups | L2 profile A/B | L3 think-cap sweep (temp 0.4 default) |
L4 quant/stack brackets (managed llama-server per variant) |
L5 sampling grid (temperature x cap).
Gates: drills done, round2.done, PM-AR E2 complete. Every batch replay-verified."""
import json, subprocess, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path.home()/"neon-brass-thor/system"; NB=ROOT.parent/"neon-brass"
RESULTS=ROOT/"results"; BATCHES=RESULTS/"batches"
GE=Path.home()/"neon-brass-thor/system/gemma-eval"
LOG=GE/"league-phase.log"
sys.path.insert(0,str(ROOT)); import league  # noqa

def log(m):
    line=f"{datetime.now(timezone.utc).strftime(chr(37)+chr(89)+chr(45)+chr(37)+chr(109)+chr(45)+chr(37)+chr(100)+chr(32)+chr(37)+chr(72)+chr(58)+chr(37)+chr(77)+chr(58)+chr(37)+chr(83)+chr(90))} {m}"
    print(line,flush=True)
    with open(LOG,"a") as f: f.write(line+"\n")

def batch_count(bid):
    mf=BATCHES/bid/"manifest.json"
    if mf.exists():
        try: return len(json.loads(mf.read_text()).get("matches",[]))
        except Exception: pass
    # PM-AR lane writes e2_results.json + per-match jsonl, no manifest.json
    bd=BATCHES/bid
    return len(list(bd.glob("*.jsonl"))) if bd.exists() else 0

def foreign_match_live():
    r=subprocess.run(["pgrep","-af","cli_main.gd -- --match="],capture_output=True,text=True)
    if r.returncode!=0: return False
    return any("gemma-" not in ln for ln in r.stdout.splitlines())

def courtesy_wait():
    for _ in range(10):
        t0=time.time()
        try:
            with urllib.request.urlopen("http://127.0.0.1:8100/",timeout=10) as r: r.read(64)
            dt=time.time()-t0
        except Exception as e:
            log(f"courtesy: portal check failed ({e}); proceeding"); return
        if dt<2.0: log(f"courtesy: portal {dt:.2f}s; proceeding"); return
        log(f"courtesy: portal slow ({dt:.2f}s); waiting 120s"); time.sleep(120)
    log("courtesy: still slow; proceeding (serial, light)")

def run_batch(batch_id, a, b, seeds, seed_start, max_ticks, ruleset):
    expected=2*seeds
    if batch_count(batch_id)>=expected:
        log(f"{batch_id}: already complete; skipping"); return
    while foreign_match_live():
        log(f"{batch_id}: foreign match live; waiting 30s"); time.sleep(30)
    courtesy_wait(); league.warm_models()
    cmd=[sys.executable,"harness/profiles.py","match",a,b,"--dir",str(ROOT/"profiles"),
         "--seeds",str(seeds),"--seed-start",str(seed_start),"--max-ticks",str(max_ticks),
         "--ruleset",ruleset,"--parallel","1","--batch-id",batch_id,"--out",str(BATCHES)]
    log("+ "+" ".join(cmd))
    r=subprocess.run(cmd,cwd=NB,env=league.env()); log(f"exit {r.returncode}")
    bd=BATCHES/batch_id
    agg=league.parse_batch(bd); checked,passed=league.verify_batch_replays(bd,agg)
    agg["verify"]={"checked":checked,"passed":passed}; agg["batch_id"]=batch_id
    agg["seeds"]=seeds; agg["seed_start"]=seed_start; agg["max_ticks"]=max_ticks; agg["ruleset"]=ruleset
    (RESULTS/f"{batch_id}-standings.json").write_text(json.dumps(agg,indent=1))
    log(f"{batch_id}: replay verify {passed}/{checked}")

def wait_gates():
    dl=GE/"drills-driver.log"
    while not (dl.exists() and "DRILLS10-DONE" in dl.read_text()):
        time.sleep(60)
    log("gate: drills done")
    while not (RESULTS/"round2.done").exists(): time.sleep(120)
    log("gate: round2 done")
    t0=time.time()
    while batch_count("pmar-ab-20261219")<24 and time.time()-t0<36*3600:
        time.sleep(300)
    log("gate: PM-AR E2 complete or timeout; proceeding")

def start_llama(gguf, extra):
    cmd=[str(Path.home()/"llama.cpp/build/bin/llama-server"),"-m",str(gguf),
         "--host","127.0.0.1","--port","18080","-ngl","999","-c","8192","--jinja",
         "--alias","gemma-variant"]+extra
    log("+ "+" ".join(cmd))
    p=subprocess.Popen(cmd,stdout=open(GE/"llama-variant.log","ab"),stderr=subprocess.STDOUT)
    for _ in range(120):
        try:
            with urllib.request.urlopen("http://127.0.0.1:18080/health",timeout=5) as r:
                if r.status==200: log("llama-server healthy"); return p
        except Exception: pass
        time.sleep(5)
    log("llama-server FAILED to become healthy"); p.kill(); return None

def quant_bracket(tag, gguf, extra, opponents):
    if not Path(gguf).exists():
        log(f"{tag}: GGUF missing ({gguf}); skipping"); return
    p=start_llama(gguf, extra)
    if p is None: return
    try:
        for opp,otag in opponents:
            run_batch(f"gemma-{tag}-{otag}", f"gemma-{tag}", opp, 3, 1, 12000, "v2")
    finally:
        p.terminate()
        try: p.wait(timeout=20)
        except Exception: p.kill()
        log(f"{tag}: llama-server stopped")

def main():
    wait_gates()
    # L0 thinking verification bracket (corrected 2026-12-21: seat (b) primary
    # evidence + coordinator trace check show league Gemma generated ZERO
    # reasoning tokens - llm_controller lite-mode default sets think=false and
    # max_tokens=384. Pre-registered null: nothink == baseline. A material
    # difference would refute the controller-default reading. Eval-route
    # thinking-on is a separate, confirmed finding. Baseline cells: round-2.)
    run_batch("gemma-nothink-normal","gemma-sft-balanced-nothink","scripted:normal",3,1,12000,"v2")
    run_batch("gemma-nothink-hard","gemma-sft-balanced-nothink","scripted:hard",3,1,12000,"v2")
    log("L0-DONE")
    # L1 v1 top-ups
    run_batch("gemma-v1top-normal","gemma-sft-balanced","scripted:normal",3,1,15000,"v1")
    run_batch("gemma-v1top-hard-s3","gemma-sft-balanced","scripted:hard",1,3,15000,"v1")
    run_batch("gemma-v1top-qwen-s3","gemma-sft-balanced","qwen35-rusher",1,3,15000,"v1")
    run_batch("gemma-v1top-llama-s3","gemma-sft-balanced","llama32-turtle",1,3,15000,"v1")
    log("L1-DONE")
    # L2 prompt-lever brackets (amended 2026-12-20 per seat (d) red-team:
    # profile text is a weak lever at probe horizon; ledger backwards.
    # Brackets test at league horizon; balanced cells reused from round 2.)
    for prof in ["rt-noprompt","rt-terse"]:
        for opp,tag in [("scripted:normal","normal"),("scripted:hard","hard")]:
            run_batch(f"gemma-{prof}-{tag}",prof,opp,3,1,12000,"v2")
    run_batch("gemma-ab-ledger-normal","gemma-sft-ledger","scripted:normal",3,1,12000,"v2")
    run_batch("gemma-ab-factory-normal","gemma-sft-factory","scripted:normal",3,1,12000,"v2")
    run_batch("gemma-rt-nofactory-normal","rt-nofactory","scripted:normal",3,1,12000,"v2")
    log("L2-DONE")
    # L3 think-cap sweep at default temperature 0.4
    for cap in [1000,2000,4000]:
        run_batch(f"gemma-cap{cap}-normal",f"gemma-cap{cap}","scripted:normal",3,1,12000,"v2")
    log("L3-DONE")
    # L5 sampling grid (temperature sweep uncapped + cap interaction at 0.7)
    for prof in ["gemma-t02","gemma-t07","gemma-t10","gemma-t07-cap1000","gemma-t07-cap2000"]:
        run_batch(f"{prof}-normal",prof,"scripted:normal",3,1,12000,"v2")
    log("L5-DONE")
    # L4 quant/stack brackets (managed llama-server)
    qdir=GE/"quants"
    both=[("scripted:normal","normal"),("scripted:hard","hard")]
    quant_bracket("ls-q4_0-fa", qdir/"neon-brass-e2b-sft-v2g-c610_q4_0.gguf", ["--flash-attn","on"], both)
    quant_bracket("ls-q4_0-fa-nothink", qdir/"neon-brass-e2b-sft-v2g-c610_q4_0.gguf", ["--flash-attn","on"], both)
    quant_bracket("ls-q4_0-nofa", qdir/"neon-brass-e2b-sft-v2g-c610_q4_0.gguf", ["--flash-attn","off"], [("scripted:normal","normal")])
    quant_bracket("ls-q4_0-kvq8", qdir/"neon-brass-e2b-sft-v2g-c610_q4_0.gguf", ["--flash-attn","on","--cache-type-k","q8_0","--cache-type-v","q8_0"], [("scripted:normal","normal")])
    for q in ["q8_0","q5_k_m","q4_k_m","f16"]:
        quant_bracket(f"ls-{q}", qdir/f"neon-brass-e2b-sft-v2g-c610_{q}.gguf", ["--flash-attn","on"], both)
    log("LEAGUE-PHASE-DONE")
if __name__=="__main__": main()
