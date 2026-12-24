#!/usr/bin/env python3
"""Wave 5 serial runner: coaching uplift + new drills. Design docs/wide/wide5-design.md.
Order: sft1 normal block, v2f normal block, best-script vs easy, drills field.
Coaching injection: profiles.py league --dry-run, then batch.json controller
mode=coached + orders=[{tick,text}] (docs/orders.md headless route). Twin untouched.
One match at a time, replay-verify, dashboard per cell, PAUSE/STOP honoured."""
import json, os, shutil, subprocess, sys, threading, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
SYS=Path.home()/"neon-brass-thor/system"; ROOT=Path.home()/"neon-brass-thor"; NB=ROOT/"neon-brass"
RESULTS=SYS/"results"; BATCHES=RESULTS/"batches"; PROFILES=SYS/"profiles"
STATE=RESULTS/"wide5-state.json"; LOGF=RESULTS/"wide5-runner.log"
PAUSE=RESULTS/"wide5-PAUSE"; STOP=RESULTS/"wide5-STOP"
EXPECTED=6; CELL_TIMEOUT_S=2*3600
COACH={
 "mil":[(2500,"Build a depot now for population, then train infantry at your barracks nonstop. Stop training workers. Army first: every spare brass goes to infantry."),
        (3500,"Train infantry nonstop and build another depot if population is full. Do not attack yet. Keep all infantry together near your hq."),
        (4500,"If you have at least 6 infantry, attack-move them together to the enemy hq now. Otherwise keep training infantry and build a depot if population is full.")],
 "eco":[(2500,"Keep at least 12 workers gathering brass. Train workers until you have 12, send every idle worker to gather, and only order what you can afford right now."),
        (3500,"Check your brass before every order: never queue a unit or building you cannot afford. Keep 12 or more workers gathering; replace lost workers first."),
        (4500,"Keep workers gathering and do not waste orders you cannot afford. If brass is above 300, train infantry; otherwise save for workers and a depot.")],
 "comb":[(2500,"Build a depot for population, keep 12 workers gathering, then train infantry nonstop. Only order what you can afford right now."),
         (3500,"Keep 12 or more workers gathering, train infantry nonstop, build another depot if population is full. Never queue what you cannot afford."),
         (4500,"If you have at least 6 infantry, attack-move them together to the enemy hq now. Keep workers gathering and keep training infantry.")],
}
SUBJECTS=[("sft1","wide4-gemma3-sft1","wide4-gemma3-sft1"),("v2f","wide-gemma-v2f","neon-brass-gemma-v2f")]
DRILL_SEATS=[("v2f","profile:wide-gemma-v2f","neon-brass-gemma-v2f"),("v2g","profile:wide-gemma","neon-brass-gemma"),
 ("qwen35","profile:wide-qwen35","qwen3.5:9b"),("llama32","profile:wide-llama32","llama3.2:3b"),
 ("nemotron30","profile:wide-nemotron30","nemotron-3-nano:30b"),("gemma3-base","profile:wide-gemma3-4b","gemma3:4b"),
 ("sft1","profile:wide4-gemma3-sft1","wide4-gemma3-sft1"),
 ("scripted-easy","scripted:easy",None),("scripted-normal","scripted:normal",None),("scripted-hard","scripted:hard",None)]
sys.path.insert(0,str(SYS)); import league
state={"started_at":None,"phase":"init","current":None,"completed":[],"updated_at":None}
def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def log(m):
    line=f"{now()} {m}"; print(line,flush=True)
    with open(LOGF,"a") as f: f.write(line+"\n")
def save(**kw):
    state.update(kw); state["updated_at"]=now(); STATE.write_text(json.dumps(state,indent=1))
def pgrep(pat):
    r=subprocess.run(["pgrep","-af",pat],capture_output=True,text=True)
    return [l for l in r.stdout.splitlines() if l.strip()]
def foreign(own=None):
    out=[]
    for pat in (r"cli_main\.gd -- --match=",r"cli_main\.gd -- --scenario=",r"run_batch\.py",r"profiles\.py league",r"scenarios\.py",r"league_bracket",r"e2_series"):
        for ln in pgrep(pat):
            if own and own in ln: continue
            if "wide5_runner" in ln: continue
            out.append(ln)
    return out
def wait_clean(own,sustained=60):
    clean=None
    while True:
        f=foreign(own)
        if not f:
            clean=clean or time.time()
            if time.time()-clean>=sustained: return
        else:
            clean=None; log(f"clean-window wait: {f[0][:140]}")
        save(phase="waiting-clean-window",current=own); time.sleep(30)
def wait_pause():
    while PAUSE.exists(): log("PAUSE present; wait 300s"); save(phase="paused"); time.sleep(300)
    if STOP.exists(): log("STOP present; exit"); save(phase="stopped"); sys.exit(0)
def courtesy():
    for a in range(5):
        t0=time.time()
        try:
            with urllib.request.urlopen("http://127.0.0.1:8100/",timeout=10) as r: r.read(64)
            dt=time.time()-t0
        except Exception as e:
            log(f"courtesy portal check failed {e}; proceeding"); return
        if dt<1.5: return
        log(f"courtesy portal slow {dt:.2f}s wait 120s {a+1}/5"); time.sleep(120)
def warm(model):
    if not model: return True
    req=urllib.request.Request("http://127.0.0.1:11434/api/generate",
        data=json.dumps({"model":model,"prompt":"warm","stream":False,"keep_alive":"60m"}).encode(),
        headers={"Content-Type":"application/json"})
    t0=time.time()
    try:
        with urllib.request.urlopen(req,timeout=900) as r: r.read(256)
        log(f"warm {model} {time.time()-t0:.1f}s"); return True
    except Exception as e:
        log(f"warm {model} failed {e}"); return False
def batch_count(bid):
    mf=BATCHES/bid/"manifest.json"
    if not mf.exists(): return 0
    try: return len(json.loads(mf.read_text()).get("matches",[]))
    except Exception: return 0
def cell_done(bid):
    if batch_count(bid)<EXPECTED: return False
    sf=RESULTS/f"{bid}-standings.json"
    if not sf.exists(): return False
    try: return (json.loads(sf.read_text()).get("verify") or {}).get("checked",0)>=EXPECTED
    except Exception: return False
def run_cell(cell):
    bid=cell["batch_id"]
    if cell_done(bid): log(f"cell {bid} done; skip"); return True
    if (BATCHES/bid).exists():
        q=BATCHES/f"{bid}-partial-{datetime.now(timezone.utc).strftime('%d%H%M%S')}"
        (BATCHES/bid).rename(q); log(f"cell {bid} partial quarantined {q.name}")
    wait_pause(); wait_clean(bid); courtesy()
    if not warm(cell["ollama"]): log(f"cell {bid} warm failed"); return False
    save(phase=cell["phase"],current=bid)
    (RESULTS/f"{bid}-cell.json").write_text(json.dumps(cell,indent=1))
    env=dict(os.environ,GODOT=str(ROOT/"tools/godot"))
    dry=[sys.executable,"harness/profiles.py","league",cell["profile"],cell["opponent"],
         "--dir",str(PROFILES),"--seeds","3","--seed-start","1","--max-ticks","12000",
         "--ruleset","v2","--parallel","1","--batch-id",bid,"--out",str(BATCHES),"--dry-run"]
    r0=subprocess.run(dry,cwd=str(NB),env=env,timeout=600,capture_output=True,text=True)
    bj_path=BATCHES/bid/"batch.json"
    if r0.returncode!=0 or not bj_path.exists():
        log(f"cell {bid} batch gen failed rc={r0.returncode} {(r0.stderr or '')[-400:]}"); return False
    bj=json.loads(bj_path.read_text()); injected=0
    for pairing in bj.get("pairings",[]):
        for side in ("p0","p1"):
            cfg=pairing.get(side) or {}
            if cfg.get("profile")==cell["profile"]:
                assert "Keep 10 workers" in cfg.get("strategy",""), cfg.get("strategy")
                if cell["script"]!="twin":
                    cfg["mode"]="coached"
                    cfg["orders"]=[{"tick":t,"text":x} for t,x in COACH[cell["script"]]]
                    injected+=1
    bj_path.write_text(json.dumps(bj,indent=1))
    log(f"cell {bid} profile={cell['profile']} script={cell['script']} vs {cell['opponent']} injected={injected}")
    overlap={"s":0,"stop":False}
    def watch():
        while not overlap["stop"]:
            if [l for l in pgrep(r"cli_main\.gd -- --match=") if bid not in l]: overlap["s"]+=20
            time.sleep(20)
    th=threading.Thread(target=watch,daemon=True); th.start(); t0=time.time()
    try:
        r=subprocess.run([sys.executable,"harness/run_batch.py",str(bj_path),"--parallel","1","--out",str(BATCHES)],
                         cwd=str(NB),env=env,timeout=CELL_TIMEOUT_S,capture_output=True,text=True)
        tail="\n".join((r.stdout or "").splitlines()[-4:])
        log(f"cell {bid} exit {r.returncode} {time.time()-t0:.0f}s tail={tail}")
        if r.returncode!=0: log(f"cell {bid} stderr {(r.stderr or '')[-500:]}")
    except subprocess.TimeoutExpired:
        overlap["stop"]=True; log(f"cell {bid} TIMEOUT"); return False
    overlap["stop"]=True; th.join(timeout=25)
    log(f"cell {bid} foreign overlap {overlap['s']}s matches {batch_count(bid)}")
    if batch_count(bid)<EXPECTED: return False
    if overlap["s"]>300:
        (BATCHES/bid).rename(BATCHES/f"contended-{bid}-{datetime.now(timezone.utc).strftime('%d%H%M%S')}")
        log(f"cell {bid} CONTENDED quarantined"); return "contended"
    agg=league.parse_batch(BATCHES/bid)
    cmds=errs=0
    mf=json.loads((BATCHES/bid/"manifest.json").read_text())
    for m in mf.get("matches",[]):
        lab=m.get("labels") or []
        if f"profile:{cell['profile']}" in lab:
            p=((m.get("summary") or {}).get("players") or [{}])[lab.index(f"profile:{cell['profile']}")]
            cmds+=p.get("commands") or 0; errs+=p.get("errors") or 0
    if cmds==0 and errs>0:
        (BATCHES/bid).rename(BATCHES/f"invalid-server-down-{bid}-{datetime.now(timezone.utc).strftime('%d%H%M%S')}")
        log(f"cell {bid} INVALID 0 cmds {errs} errors"); return "contended"
    checked,passed=league.verify_batch_replays(BATCHES/bid,agg)
    agg["verify"]={"checked":checked,"passed":passed}; agg["batch_id"]=bid; agg["wave"]="wide5"; agg["cell"]=cell
    agg["foreign_overlap_s"]=overlap["s"]
    (RESULTS/f"{bid}-standings.json").write_text(json.dumps(agg,indent=1,default=str))
    log(f"cell {bid} verify {passed}/{checked}")
    subprocess.run([sys.executable,str(SYS/"wide5_metrics.py")],capture_output=True,text=True)
    subprocess.run([sys.executable,str(SYS/"league.py"),"dashboard"],capture_output=True,text=True)
    (RESULTS/f"{bid}.done").write_text(now()+"\n")
    if bid not in state["completed"]: state["completed"].append(bid)
    save(current=None); log(f"cell {bid} DONE total {len(state['completed'])}")
    return True
def run_retry(cell):
    for a in range(1,4):
        r=run_cell(cell)
        if r is True: return True
        if r=="contended": log(f"cell {cell['batch_id']} retry {a}"); continue
        return False
    return False
def best_script(subj):
    data=json.loads((RESULTS/"wide5-standings.json").read_text())["cells"]
    cand=[]
    for script in ("mil","eco","comb"):
        c=data.get(f"wide5-{subj}-{script}-normal")
        if c: cand.append((c["score"] or 0,c["survival_med"] or 0,c["army_max_med"] or 0,c["workers_4000_med"] or 0,script))
    cand.sort(reverse=True); log(f"best script {subj}: {cand}")
    return cand[0][-1] if cand else "comb"
def run_drills():
    userp=Path.home()/".local/share/godot/app_userdata/Neon Brass/profiles"; userp.mkdir(parents=True,exist_ok=True)
    for p in PROFILES.glob("wide*.md"): shutil.copy(p,userp/p.name)
    for f in (SYS/"docs/wide/wide5-drills").glob("*.json"):
        shutil.copy(f,NB/"game/data/scenarios"/f.name)
    env=dict(os.environ,GODOT=str(ROOT/"tools/godot"))
    for label,p0,model in DRILL_SEATS:
        out=RESULTS/"wide5-drills"/label
        if (out/"results.json").exists():
            try:
                d=json.loads((out/"results.json").read_text())
                if sum(len(s.get("runs",[])) for s in d.get("scenarios",{}).values())>=10:
                    log(f"drills {label} done; skip"); continue
            except Exception: pass
        wait_pause(); wait_clean(f"wide5-drills-{label}"); courtesy(); warm(model)
        save(phase="drills",current=label); log(f"drills {label} p0={p0}")
        cmd=[sys.executable,"harness/scenarios.py","--p0",p0,"--scenarios","defend_the_expansion,counter_harassment",
             "--seeds","1-5","--verify","--parallel","1","--out",str(out),"--godot",str(ROOT/"tools/godot")]
        r=subprocess.run(cmd,cwd=str(NB),env=env,timeout=3600,capture_output=True,text=True)
        tail="\n".join((r.stdout or "").splitlines()[-6:])
        log(f"drills {label} exit {r.returncode} tail={tail}")
        if r.returncode!=0: log(f"drills {label} stderr {(r.stderr or '')[-500:]}")
        subprocess.run([sys.executable,str(SYS/"wide5_metrics.py")],capture_output=True,text=True)
        if f"drills-{label}" not in state["completed"]: state["completed"].append(f"drills-{label}")
        save(current=None)
def main():
    if STATE.exists():
        try: state.update(json.loads(STATE.read_text()))
        except Exception: pass
    save(started_at=state.get("started_at") or now(),phase="start")
    for subj,profile,ollama in SUBJECTS:
        for script in ("twin","mil","eco","comb"):
            cell={"batch_id":f"wide5-{subj}-{script}-normal","subject":subj,"profile":profile,"ollama":ollama,
                  "script":script,"opponent":"scripted:normal","phase":f"{subj}-normal"}
            if not run_retry(cell): log(f"FAILED {cell['batch_id']}"); save(phase="failed",current=cell["batch_id"]); return
    for subj,profile,ollama in SUBJECTS:
        script=best_script(subj)
        cell={"batch_id":f"wide5-{subj}-{script}-easy","subject":subj,"profile":profile,"ollama":ollama,
              "script":script,"opponent":"scripted:easy","phase":f"{subj}-easy"}
        if not run_retry(cell): log(f"FAILED {cell['batch_id']}"); save(phase="failed",current=cell["batch_id"]); return
    run_drills()
    subprocess.run([sys.executable,str(SYS/"wide5_metrics.py")],capture_output=True,text=True)
    subprocess.run([sys.executable,str(SYS/"league.py"),"dashboard"],capture_output=True,text=True)
    save(phase="done",current=None); log("WIDE5 DONE")
if __name__=="__main__": main()
