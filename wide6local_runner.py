#!/usr/bin/env python3
"""Wave 6 local visiting-seat series (Casey 2026-12-24: local models, no pay).
Cells: existing 30B seats vs ceiling, then HF arrivals smoke -> seat.
One match at a time, replay-verify before counting, PAUSE/STOP honoured.
Design/state: docs/wide/wide6-local-design.md"""
import json, os, subprocess, sys, threading, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
SYS=Path.home()/"neon-brass-thor/system"; ROOT=Path.home()/"neon-brass-thor"; NB=ROOT/"neon-brass"
RESULTS=SYS/"results"; BATCHES=RESULTS/"batches"; PROFILES=SYS/"profiles"
STATE=RESULTS/"wide6local-state.json"; LOGF=RESULTS/"wide6local-runner.log"
PAUSE=RESULTS/"wide6local-PAUSE"; STOP=RESULTS/"wide6local-STOP"
ACQ=RESULTS/"wide6local-acquisition.json"
sys.path.insert(0,str(SYS)); import league
state={"started_at":None,"phase":"init","current":None,"completed":[],"failed":[],"updated_at":None}
if STATE.exists():
    try: state.update(json.loads(STATE.read_text()))
    except Exception: pass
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
    for pat in (r"cli_main\.gd -- --match=",r"run_batch\.py",r"profiles\.py league",r"scenarios\.py",r"online_cli\.gd"):
        for ln in pgrep(pat):
            if own and own in ln: continue
            if "wide6local_runner" in ln: continue
            out.append(ln)
    return out
def wait_clean(own,sustained=45):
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
def warm_ollama(model):
    if not model: return True
    req=urllib.request.Request("http://127.0.0.1:11434/api/generate",
        data=json.dumps({"model":model,"prompt":"warm","stream":False,"keep_alive":"60m","think":False}).encode(),
        headers={"Content-Type":"application/json"})
    t0=time.time()
    try:
        with urllib.request.urlopen(req,timeout=900) as r: r.read(256)
        log(f"warm {model} {time.time()-t0:.1f}s"); return True
    except Exception as e:
        log(f"warm {model} failed {e}"); return False
def http_ok(url,timeout=5):
    try:
        with urllib.request.urlopen(url,timeout=timeout) as r: return r.status==200
    except Exception: return False
class Server:
    """llama-server for an arrival GGUF, on demand."""
    def __init__(self,cell):
        self.cell=cell; self.proc=None
    def __enter__(self):
        gguf=self.cell.get("gguf")
        if not gguf: return self
        port=self.cell.get("port",18091)
        if http_ok(f"http://127.0.0.1:{port}/health"):
            log(f"llama-server already up :{port}"); return self
        cmd=[str(Path.home()/"llama.cpp/build/bin/llama-server"),"-m",gguf,
             "--host","127.0.0.1","--port",str(port),"-ngl","999","-c","16384",
             "--parallel","1","--flash-attn","on","--alias",self.cell["alias"],"--jinja"]
        log("start "+" ".join(cmd))
        lf=open(RESULTS/f"wide6local-{self.cell['alias']}-server.log","ab")
        self.proc=subprocess.Popen(cmd,stdout=lf,stderr=lf)
        for _ in range(120):
            if http_ok(f"http://127.0.0.1:{port}/health"): log(f"llama-server :{port} healthy"); return self
            if self.proc.poll() is not None: raise RuntimeError(f"llama-server exited {self.proc.returncode}")
            time.sleep(5)
        raise RuntimeError("llama-server health timeout")
    def __exit__(self,*a):
        if self.proc:
            self.proc.terminate()
            try: self.proc.wait(timeout=30)
            except Exception: self.proc.kill()
            log("llama-server stopped")
def batch_count(bid):
    mf=BATCHES/bid/"manifest.json"
    if not mf.exists(): return 0
    try: return len(json.loads(mf.read_text()).get("matches",[]))
    except Exception: return 0
def cell_done(bid,expected):
    if batch_count(bid)<expected: return False
    sf=RESULTS/f"{bid}-standings.json"
    if not sf.exists(): return False
    try: return (json.loads(sf.read_text()).get("verify") or {}).get("checked",0)>=expected
    except Exception: return False
def run_cell(cell):
    bid=cell["batch_id"]; expected=cell.get("expected",6)
    if cell_done(bid,expected): log(f"cell {bid} done; skip"); return True
    if (BATCHES/bid).exists():
        q=BATCHES/f"{bid}-partial-{datetime.now(timezone.utc).strftime('%d%H%M%S')}"
        (BATCHES/bid).rename(q); log(f"cell {bid} partial quarantined {q.name}")
    wait_pause(); wait_clean(bid); courtesy()
    for m in cell.get("warm",[]):
        if not warm_ollama(m): log(f"cell {bid} warm failed {m}"); return False
    save(phase=cell.get("phase","cell"),current=bid)
    (RESULTS/f"{bid}-cell.json").write_text(json.dumps(cell,indent=1))
    env=dict(os.environ,GODOT=str(ROOT/"tools/godot"))
    overlap={"s":0,"stop":False}
    def watch():
        while not overlap["stop"]:
            if [l for l in pgrep(r"cli_main\.gd -- --match=") if bid not in l]: overlap["s"]+=20
            time.sleep(20)
    try:
        with Server(cell):
            th=threading.Thread(target=watch,daemon=True); th.start(); t0=time.time()
            cmd=[sys.executable,"harness/profiles.py","league",cell["profile"],cell["opponent"],
                 "--dir",str(PROFILES),"--seeds",str(cell.get("seeds",3)),"--seed-start","1",
                 "--max-ticks",str(cell.get("max_ticks",12000)),"--ruleset","v2","--parallel","1",
                 "--batch-id",bid,"--out",str(BATCHES)]
            log("run "+" ".join(cmd))
            try:
                r=subprocess.run(cmd,cwd=str(NB),env=env,timeout=cell.get("timeout_s",3*3600),
                                 capture_output=True,text=True)
                log(f"cell {bid} exit {r.returncode} {time.time()-t0:.0f}s")
                if r.returncode!=0: log(f"cell {bid} stderr {(r.stderr or '')[-600:]}")
            except subprocess.TimeoutExpired:
                log(f"cell {bid} TIMEOUT"); return False
            finally:
                overlap["stop"]=True; th.join(timeout=25)
    except Exception as e:
        log(f"cell {bid} server error {e}"); return False
    log(f"cell {bid} foreign overlap {overlap['s']}s matches {batch_count(bid)}")
    if batch_count(bid)<expected: return False
    if overlap["s"]>300:
        (BATCHES/bid).rename(BATCHES/f"contended-{bid}-{datetime.now(timezone.utc).strftime('%d%H%M%S')}")
        log(f"cell {bid} CONTENDED quarantined"); return "contended"
    agg=league.parse_batch(BATCHES/bid)
    checked,passed=league.verify_batch_replays(BATCHES/bid,agg)
    agg["verify"]={"checked":checked,"passed":passed}; agg["batch_id"]=bid
    agg["wave"]="wide6local"; agg["cell"]=cell; agg["foreign_overlap_s"]=overlap["s"]
    (RESULTS/f"{bid}-standings.json").write_text(json.dumps(agg,indent=1,default=str))
    log(f"cell {bid} verify {passed}/{checked}")
    subprocess.run([sys.executable,str(SYS/"wide6local_metrics.py")],capture_output=True,text=True)
    subprocess.run([sys.executable,str(SYS/"league.py"),"dashboard"],capture_output=True,text=True)
    (RESULTS/f"{bid}.done").write_text(now()+"\n")
    if bid not in state["completed"]: state["completed"].append(bid)
    save(current=None); log(f"cell {bid} DONE total {len(state['completed'])}")
    return passed>=expected
def run_retry(cell):
    for a in range(1,4):
        r=run_cell(cell)
        if r is True: return True
        if r=="contended": log(f"cell {cell['batch_id']} retry {a}"); continue
        if cell["batch_id"] not in state["failed"]: state["failed"].append(cell["batch_id"])
        save(); return False
    return False
EXISTING=[
 {"batch_id":"wide6local-coder30b-normal","phase":"existing","profile":"wide6-coder30b","opponent":"scripted:normal","warm":["neon-brass-gemma-v2f"]},
 {"batch_id":"wide6local-coder30b-v2f","phase":"existing","profile":"wide6-coder30b","opponent":"wide-gemma-v2f-nothink","warm":["neon-brass-gemma-v2f"]},
 {"batch_id":"wide6local-nemotron30-normal","phase":"existing","profile":"wide6-nemotron30","opponent":"scripted:normal","warm":["nemotron-3-nano:30b"]},
 {"batch_id":"wide6local-nemotron30-v2f","phase":"existing","profile":"wide6-nemotron30","opponent":"wide-gemma-v2f-nothink","warm":["nemotron-3-nano:30b","neon-brass-gemma-v2f"]},
]
def arrival_cells():
    """Cells for hash-verified arrivals recorded by the acquisition script."""
    if not ACQ.exists(): return []
    try: acq=json.loads(ACQ.read_text())
    except Exception: return []
    cells=[]
    for a in acq.get("models",[]):
        if a.get("status")!="verified": continue
        base={"profile":a["profile"],"gguf":a["path"],"alias":a["alias"],"port":18091,"warm":[]}
        cells.append({**base,"batch_id":f"wide6local-smoke400-{a['slug']}","phase":"arrival-smoke",
                      "opponent":"scripted:easy","seeds":1,"expected":2,"max_ticks":400,"timeout_s":1800})
    return cells
def smoke_verdict(slug):
    f=RESULTS/"wide6local-metrics.json"
    if not f.exists(): return None
    try: return json.loads(f.read_text())["cells"].get(f"wide6local-smoke400-{slug}")
    except Exception: return None
def main():
    if not state.get("started_at"): state["started_at"]=now()
    save(phase="existing")
    for cell in EXISTING: run_retry(cell)
    # arrivals: wait for acquisition to verify each, smoke, then seat promising
    deadline=time.time()+12*3600
    seated=set()
    while time.time()<deadline:
        cells=arrival_cells()
        pending=[c for c in cells if not cell_done(c["batch_id"],2)]
        for c in pending: run_retry(c)
        # seat arrivals whose smoke shows valid tool-call orders
        acq=json.loads(ACQ.read_text()) if ACQ.exists() else {"models":[]}
        all_verified=all(a.get("status") in ("verified","failed") for a in acq.get("models",[])) and acq.get("models")
        for a in acq.get("models",[]):
            if a.get("status")!="verified" or a["slug"] in seated: continue
            v=smoke_verdict(a["slug"])
            if not v: continue
            seated.add(a["slug"])
            promising=(v.get("valid_rate") or 0)>=0.3 and (v.get("commands") or 0)>0
            log(f"arrival {a['slug']} smoke valid_rate={v.get('valid_rate')} commands={v.get('commands')} promising={promising}")
            if promising:
                base={"profile":a["profile"],"gguf":a["path"],"alias":a["alias"],"port":18091,"warm":[]}
                run_retry({**base,"batch_id":f"wide6local-{a['slug']}-normal","phase":"arrival-seat","opponent":"scripted:normal"})
                # extend vs v2f if anything showed: score>0 or economy conversion
                m=json.loads((RESULTS/"wide6local-metrics.json").read_text())["cells"].get(f"wide6local-{a['slug']}-normal",{})
                if (m.get("score") or 0)>0 or (m.get("workers_4000_med") or 0)>=10:
                    log(f"arrival {a['slug']} showed something; extending vs v2f")
                    run_retry({**base,"batch_id":f"wide6local-{a['slug']}-v2f","phase":"arrival-seat",
                               "opponent":"wide-gemma-v2f-nothink","warm":["neon-brass-gemma-v2f"]})
        if all_verified and not pending and len(seated)>=sum(1 for a in acq["models"] if a.get("status")=="verified"):
            break
        save(phase="waiting-acquisition",current=None); time.sleep(120)
    save(phase="done",current=None); log("wide6local runner DONE")
    (RESULTS/"wide6local.done").write_text(now()+"\n")
if __name__=="__main__": main()
