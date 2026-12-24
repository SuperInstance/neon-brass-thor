#!/usr/bin/env python3
"""Seat (d) red-team trace analyser. Drills + short-match probes -> JSON + markdown tables."""
import json, glob, pathlib, collections, re, statistics
RT = pathlib.Path.home()/"neon-brass-thor/system/gemma-eval/redteam"

def load(f):
    out=[]
    for l in open(f):
        try: out.append(json.loads(l))
        except Exception: pass
    return out

def drill_summary():
    rows={}
    for rj in sorted(list(RT.glob("drills/*/results.json"))+list(RT.glob("drills/*/*/results.json"))):
        prof=rj.parent.name if rj.parent.parent.name=="drills" else rj.parent.parent.name
        d=json.load(open(rj))
        for name,s in d.get("scenarios",{}).items():
            runs=s.get("runs",[])
            if not runs: continue
            dec=sum(r.get("decisions",0) for r in runs); rej=sum(r.get("rejected",0) for r in runs)
            rows.setdefault(prof,{})[name]={"n":len(runs),"mean_score":round(s.get("mean_score",0),1),
              "wins":s.get("win",0),"rej_rate":round(rej/dec,3) if dec else 0,"decisions":dec,"rejected":rej,
              "mean_ticks":round(statistics.mean([r.get("ticks",0) for r in runs]),0)}
    return rows

PLAN_KEYS={"attack":["attack","hq","push","advance"],"defend":["defend","pull back","retreat","base","hold"],
 "economy":["worker","brass","gather","mine","economy"],"build":["build","barracks","factory"],
 "wait":["wait"],"ledger":["afford","brass","queue","cap","depot"],"research":["research","lab"]}

def match_metrics(f):
    ev=load(f); dec=[e for e in ev if e.get("type")=="decision" and e.get("player")==0]
    if not dec: return None
    m={"file":pathlib.Path(f).name,"decisions":len(dec)}
    cmds=[]; rej=collections.Counter(); ncmd=0
    plans=[]
    for d in dec:
        plans.append((d.get("raw") or {}).get("plan","") or "")
        for c,r in zip(d.get("commands",[]), d.get("results",[])+[{}]*99):
            cmds.append((d.get("tick",0),c,r)); ncmd+=1
            if r and not r.get("ok"): rej[r.get("error","?")]+=1
    m["commands"]=ncmd; m["rejections"]=dict(rej); m["rej_total"]=sum(rej.values())
    m["rej_rate"]=round(sum(rej.values())/ncmd,3) if ncmd else 0
    tools=collections.Counter(c.get("tool") for _,c,_ in cmds); m["tools"]=dict(tools)
    m["wait_frac"]=round(tools.get("wait",0)/ncmd,3) if ncmd else 0
    # trains by unit (ok only + attempted)
    tr_ok=collections.Counter(); tr_att=collections.Counter()
    for t,c,r in cmds:
        if c.get("tool")=="train":
            tr_att[c.get("unit")]+=1
            if r.get("ok"): tr_ok[c.get("unit")]+=1
    m["train_ok"]=dict(tr_ok); m["train_attempted"]=dict(tr_att)
    # builds attempted/ok by building, first-ok tick
    b_ok=collections.Counter(); b_att=collections.Counter(); first={}
    for t,c,r in cmds:
        if c.get("tool")=="build":
            b_att[c.get("building")]+=1
            if r.get("ok"):
                b_ok[c.get("building")]+=1
                first.setdefault(c.get("building"),t)
    m["build_ok"]=dict(b_ok); m["build_attempted"]=dict(b_att); m["first_build_tick"]=first
    # worker counts at ticks 1000/2000/4000 (nearest obs at or before target, else nearest)
    def workers_at(target):
        best=None
        for d in dec:
            t=d.get("tick",0)
            if t<=target: best=d
            else: break
        if best is None: best=dec[0]
        units=(best.get("obs",{}).get("own",{}) or {}).get("units",[])
        return sum(1 for u in units if u.get("type")=="worker"), best.get("tick",0)
    m["workers_at"]={str(t):workers_at(t) for t in (1000,2000,4000)}
    maxw=0; maxarmy=0
    for d in dec:
        units=(d.get("obs",{}).get("own",{}) or {}).get("units",[])
        maxw=max(maxw,sum(1 for u in units if u.get("type")=="worker"))
        maxarmy=max(maxarmy,sum(1 for u in units if u.get("type")!="worker"))
    m["max_workers"]=maxw; m["max_army"]=maxarmy
    # first attack-ish command: army size then, tick
    first_atk=None
    for d in dec:
        t=d.get("tick",0)
        for c in d.get("commands",[]):
            if c.get("tool") in ("attack","attack_move"):
                units=(d.get("obs",{}).get("own",{}) or {}).get("units",[])
                army=sum(1 for u in units if u.get("type")!="worker")
                first_atk={"tick":t,"army":army,"tool":c.get("tool"),"x":c.get("x"),"y":c.get("y")}
                break
        if first_atk: break
    m["first_attack"]=first_atk
    m["attack_cmds"]=tools.get("attack",0)+tools.get("attack_move",0)
    # PLAN keyword fractions
    pk={}
    for k,words in PLAN_KEYS.items():
        pk[k]=round(sum(1 for p in plans if any(w in p.lower() for w in words))/len(plans),3) if plans else 0
    m["plan_kw_frac"]=pk
    m["plan_samples"]=[p for p in plans if p][:6]
    # outcome
    end=[e for e in ev if e.get("type") in ("match_end","result","match_result")]
    m["end"]=end[-1] if end else None
    m["last_tick"]=dec[-1].get("tick",0)
    return m

def main():
    out={"drills":drill_summary(),"matches":{}}
    for f in sorted(RT.glob("matches/rtprobe-*/*.jsonl")):
        prof=f.name.split("_vs_")[0]
        mm=match_metrics(str(f))
        if mm: out["matches"].setdefault(prof,[]).append(mm)
    (RT/"analysis.json").write_text(json.dumps(out,indent=1,default=str))
    print("profiles drills:",list(out["drills"].keys()))
    print("profiles matches:",{k:len(v) for k,v in out["matches"].items()})
if __name__=="__main__": main()
