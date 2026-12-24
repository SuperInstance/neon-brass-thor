#!/usr/bin/env python3
"""Wave 6 local metrics: per-cell W-D-L, survival, workers@4000, army, validity,
rejection, latency — from verified traces only. Writes results/wide6local-metrics.json."""
import json, statistics, collections
from pathlib import Path
SYS=Path.home()/"neon-brass-thor/system"; RESULTS=SYS/"results"; BATCHES=RESULTS/"batches"
MIL={"infantry","antiarmor","tank","siege","raider","drone"}
def med(v):
    v=[x for x in v if x is not None]
    return round(statistics.median(v),2) if v else None
def parse_match(tp,profile):
    start=end=None; decisions=[]
    for line in tp.read_text().splitlines():
        try: r=json.loads(line)
        except Exception: continue
        if r.get("type")=="match_start": start=r
        elif r.get("type")=="match_end": end=r
        elif r.get("type")=="decision": decisions.append(r)
    if not start or not end: return None
    ctrls=start.get("controllers",[])
    idx=[i for i,c in enumerate(ctrls) if c.get("profile")==profile]
    if not idx: return None
    p=idx[0]; winner=end.get("winner"); ticks=end.get("ticks")
    s=dict(outcome="D" if winner not in (0,1) else ("W" if winner==p else "L"),ticks=ticks,
           decisions=0,valid=0,commands=0,rejected=0,cant_afford=0,errors=collections.Counter(),
           mil_train_ok=0,worker_curve=[],army_curve=[],lat=[],trace=tp.name)
    for d in [d for d in decisions if d.get("player")==p]:
        tick=d["tick"]; s["decisions"]+=1; s["lat"].append(d.get("latency_ms",0))
        obs=d.get("obs",{}) or {}; own=obs.get("own",{}) or {}; units=own.get("units",{})
        if isinstance(units,dict): units=list(units.values())
        uc=collections.Counter(u.get("type") for u in units if isinstance(u,dict))
        s["worker_curve"].append((tick,uc.get("worker",0)))
        s["army_curve"].append((tick,sum(v for k,v in uc.items() if k!="worker")))
        any_ok=False
        for cmd,res in zip(d.get("commands",[]),d.get("results",[])):
            s["commands"]+=1
            if res.get("ok",True): any_ok=True
            else:
                s["rejected"]+=1; s["errors"][res.get("error","?")]+=1
                if res.get("error")=="cant_afford": s["cant_afford"]+=1
            if cmd.get("tool")=="train" and cmd.get("unit") in MIL and res.get("ok",True):
                s["mil_train_ok"]+=cmd.get("count",1) or 1
        if any_ok: s["valid"]+=1
    def at(curve,t):
        v=[x for tk,x in curve if tk<=t]; return v[-1] if v else None
    s["workers_4000"]=at(s["worker_curve"],4000)
    s["army_max"]=max([a for _,a in s["army_curve"]],default=None)
    s["errors"]=dict(s["errors"]); del s["worker_curve"],s["army_curve"]
    return s
def agg(bid):
    bdir=BATCHES/bid
    cell=json.loads((RESULTS/f"{bid}-cell.json").read_text()) if (RESULTS/f"{bid}-cell.json").exists() else {}
    sf=RESULTS/f"{bid}-standings.json"
    vmap={}
    if sf.exists():
        for m in json.loads(sf.read_text()).get("recent_matches",[]):
            vmap[m.get("match_id")]=m.get("verified")
    mf=json.loads((bdir/"manifest.json").read_text())
    rows=[]; unverified=[]
    for m in mf.get("matches",[]):
        if vmap.get(m.get("match_id")) is not True:
            unverified.append(m.get("match_id")); continue
        trace=(m.get("summary") or {}).get("trace")
        if not trace: continue
        tp=Path(trace)
        if not tp.exists(): tp=bdir/Path(trace).name
        r=parse_match(tp,cell.get("profile"))
        if r: rows.append(r)
    n=len(rows); w=sum(r["outcome"]=="W" for r in rows); d=sum(r["outcome"]=="D" for r in rows); l=n-w-d
    cmds=sum(r["commands"] for r in rows); rej=sum(r["rejected"] for r in rows)
    dec=sum(r["decisions"] for r in rows); valid=sum(r["valid"] for r in rows)
    lat=[x for r in rows for x in r["lat"]]
    for r in rows: del r["lat"]
    return {"cell":cell,"n":n,"W":w,"D":d,"L":l,"score":round((w+0.5*d)/n,3) if n else None,
      "survival_med":med([r["ticks"] for r in rows]),"workers_4000_med":med([r["workers_4000"] for r in rows]),
      "army_max_med":med([r["army_max"] for r in rows]),"mil_train_ok_total":sum(r["mil_train_ok"] for r in rows),
      "commands":cmds,"decisions":dec,
      "rejection_rate":round(rej/cmds,4) if cmds else None,
      "valid_rate":round(valid/dec,4) if dec else None,"lat_med_ms":med(lat),
      "errors":dict(sum((collections.Counter(r["errors"]) for r in rows),collections.Counter())),
      "unverified":unverified,"matches":rows}
def main():
    cells={}
    for bdir in sorted(BATCHES.glob("wide6local-*")):
        if not bdir.is_dir() or "partial" in bdir.name or "contended" in bdir.name: continue
        if not (bdir/"manifest.json").exists(): continue
        try: cells[bdir.name]=agg(bdir.name)
        except Exception as e: cells[bdir.name]={"error":str(e)}
    out={"cells":cells}
    (RESULTS/"wide6local-metrics.json").write_text(json.dumps(out,indent=1))
    for k,v in cells.items():
        print(k, v.get("W"),v.get("D"),v.get("L"),"score",v.get("score"),
              "workers@4000",v.get("workers_4000_med"),"valid",v.get("valid_rate"),
              "rej",v.get("rejection_rate"),"lat",v.get("lat_med_ms"))
if __name__=="__main__": main()
