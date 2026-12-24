#!/usr/bin/env python3
"""Wave 5 metrics: coaching cells + drills scorecard. See docs/wide/wide5-design.md."""
import json, statistics, collections
from pathlib import Path
SYS=Path.home()/"neon-brass-thor/system"; RESULTS=SYS/"results"; BATCHES=RESULTS/"batches"
MIL={"infantry","antiarmor","tank","siege","raider","drone"}
COACH_TICKS=[2500,3500,4500]
def intent(script,idx,cmd):
    tool=cmd.get("tool"); unit=cmd.get("unit"); b=cmd.get("building_type") or cmd.get("type")
    # build command shape checked at runtime: keys may include building/type; accept any string value matching
    vals=[str(v) for v in cmd.values() if isinstance(v,str)]
    mil_train = tool=="train" and unit in MIL
    mil_build = tool=="build" and any(v in ("depot","barracks","factory") for v in vals)
    attack = tool in ("attack","attack_move")
    eco = (tool=="train" and unit=="worker") or tool=="gather" or (tool=="build" and "depot" in vals)
    if script=="mil": return (mil_train or mil_build) if idx<2 else (attack or mil_train or mil_build)
    if script=="eco": return eco or (idx==2 and mil_train)
    if script=="comb": return eco or mil_train or mil_build or (idx==2 and attack)
    return False
def med(v):
    v=[x for x in v if x is not None]
    return round(statistics.median(v),2) if v else None
def parse_batch(bdir):
    mf=json.loads((bdir/"manifest.json").read_text())
    sf=RESULTS/f"{bdir.name}-standings.json"
    vmap={}
    if sf.exists():
        saved=json.loads(sf.read_text())
        for m in saved.get("recent_matches",[]):
            if m.get("match_id") is not None: vmap[m["match_id"]]=m.get("verified")
    cell=json.loads((RESULTS/f"{bdir.name}-cell.json").read_text()) if (RESULTS/f"{bdir.name}-cell.json").exists() else {}
    rows=[]; unverified=[]
    for m in mf.get("matches",[]):
        summary=m.get("summary") or {}; trace=summary.get("trace")
        if vmap.get(m.get("match_id")) is not True:
            unverified.append(m.get("match_id")); continue
        if not trace: continue
        tp=Path(trace)
        if not tp.is_absolute(): tp=bdir/tp.name
        if not tp.exists(): tp=bdir/Path(trace).name
        rows.append(parse_match(tp,cell))
    return cell,[r for r in rows if r],unverified
def parse_match(tp,cell):
    start=end=None; decisions=[]
    for line in tp.read_text().splitlines():
        try: r=json.loads(line)
        except Exception: continue
        if r.get("type")=="match_start": start=r
        elif r.get("type")=="match_end": end=r
        elif r.get("type")=="decision": decisions.append(r)
    if not start or not end: return None
    ctrls=start.get("controllers",[])
    idx=[i for i,c in enumerate(ctrls) if c.get("profile")==cell.get("profile")]
    if not idx: return None
    p=idx[0]; winner=end.get("winner"); ticks=end.get("ticks")
    s=dict(outcome="D" if winner not in (0,1) else ("W" if winner==p else "L"),ticks=ticks,
           decisions=0,valid=0,commands=0,rejected=0,cant_afford=0,errors=collections.Counter(),
           mil_train_ok=0,mil_train_attempts=0,worker_curve=[],army_curve=[],
           first_attack=None,army_at_attack=None,lat=[],orders_seen=[])
    dec=[d for d in decisions if d.get("player")==p]
    for d in dec:
        tick=d["tick"]; s["decisions"]+=1; s["lat"].append(d.get("latency_ms",0))
        pm=d.get("prompt_meta") or {}
        if pm.get("order"): s["orders_seen"].append((tick,pm.get("order_tick"),pm.get("order")))
        obs=d.get("obs",{}) or {}; own=obs.get("own",{}) or {}; units=own.get("units",{})
        if isinstance(units,dict): units=list(units.values())
        uc=collections.Counter(u.get("type") for u in units if isinstance(u,dict))
        army=sum(v for k,v in uc.items() if k!="worker")
        s["worker_curve"].append((tick,uc.get("worker",0))); s["army_curve"].append((tick,army))
        any_ok=False
        for cmd,res in zip(d.get("commands",[]),d.get("results",[])):
            s["commands"]+=1
            ok=res.get("ok",True)
            if ok: any_ok=True
            else:
                s["rejected"]+=1; s["errors"][res.get("error","?")]+=1
                if res.get("error")=="cant_afford": s["cant_afford"]+=1
            if cmd.get("tool")=="train" and cmd.get("unit") in MIL:
                s["mil_train_attempts"]+=1
                if ok: s["mil_train_ok"]+=cmd.get("count",1) or 1
            if cmd.get("tool") in ("attack","attack_move") and s["first_attack"] is None:
                s["first_attack"]=tick; s["army_at_attack"]=army
        if any_ok: s["valid"]+=1
    def at(curve,t):
        v=[x for tk,x in curve if tk<=t]; return v[-1] if v else None
    s["workers_4000"]=at(s["worker_curve"],4000)
    s["army_max"]=max([a for _,a in s["army_curve"]],default=None)
    # compliance for each script (real for coached, pseudo for twin)
    s["compliance"]={}
    for script in ("mil","eco","comb"):
        hits=[]
        for i,ot in enumerate(COACH_TICKS):
            hit=0; att=0
            for d in dec:
                if ot < d["tick"] <= ot+600:
                    for cmd,res in zip(d.get("commands",[]),d.get("results",[])):
                        if intent(script,i,cmd):
                            att=1
                            if res.get("ok",True): hit=1
            hits.append({"order_tick":ot,"accepted_intent":hit,"attempted_intent":att})
        s["compliance"][script]=hits
    s["errors"]=dict(s["errors"]); s["trace"]=tp.name
    return s
def agg_cell(cell,rows,unverified):
    n=len(rows); w=sum(r["outcome"]=="W" for r in rows); d=sum(r["outcome"]=="D" for r in rows); l=n-w-d
    cmds=sum(r["commands"] for r in rows); rej=sum(r["rejected"] for r in rows)
    dec=sum(r["decisions"] for r in rows); valid=sum(r["valid"] for r in rows)
    ca=sum(r["cant_afford"] for r in rows)
    curves={}
    for name,key in (("workers","worker_curve"),("army","army_curve")):
        bins=[]
        for t in range(0,12500,500):
            vals=[]
            for r in rows:
                v=[x for tk,x in r[key] if tk<=t]
                if v: vals.append(v[-1])
            bins.append(med(vals))
        curves[name]=bins
    comp={}
    for script in ("mil","eco","comb"):
        hits=[h for r in rows for h in r["compliance"][script]]
        comp[script]={"accepted_rate":round(sum(h["accepted_intent"] for h in hits)/len(hits),3) if hits else None,
                      "attempted_rate":round(sum(h["attempted_intent"] for h in hits)/len(hits),3) if hits else None,
                      "by_order":[round(statistics.mean([r["compliance"][script][i]["accepted_intent"] for r in rows]),3) if rows else None for i in range(3)]}
    lat=[x for r in rows for x in r["lat"]]
    return {"cell":cell,"n":n,"W":w,"D":d,"L":l,"score":round((w+0.5*d)/n,3) if n else None,
      "survival_med":med([r["ticks"] for r in rows]),"workers_4000_med":med([r["workers_4000"] for r in rows]),
      "mil_train_ok_total":sum(r["mil_train_ok"] for r in rows),
      "mil_train_matches_gt0":sum(1 for r in rows if r["mil_train_ok"]>0),
      "mil_train_attempts":sum(r["mil_train_attempts"] for r in rows),
      "army_max_med":med([r["army_max"] for r in rows]),"army_max_list":[r["army_max"] for r in rows],
      "first_attack_med":med([r["first_attack"] for r in rows]),"army_at_attack_med":med([r["army_at_attack"] for r in rows]),
      "rejection_rate":round(rej/cmds,4) if cmds else None,"cant_afford_share_rej":round(ca/rej,4) if rej else None,
      "cant_afford_per_cmd":round(ca/cmds,4) if cmds else None,
      "valid_rate":round(valid/dec,4) if dec else None,"lat_med_ms":med(lat),
      "compliance":comp,"curves":curves,"unverified":unverified,
      "errors":dict(sum((collections.Counter(r["errors"]) for r in rows),collections.Counter())),
      "matches":[{k:r[k] for k in ("outcome","ticks","workers_4000","army_max","mil_train_ok","mil_train_attempts","first_attack","army_at_attack","trace")} for r in rows]}
def spearman(xs,ys):
    pairs=[(x,y) for x,y in zip(xs,ys) if x is not None and y is not None]
    if len(pairs)<3: return None
    def ranks(vals):
        order=sorted(range(len(vals)),key=lambda i:vals[i]); r=[0.0]*len(vals); i=0
        while i<len(order):
            j=i
            while j+1<len(order) and vals[order[j+1]]==vals[order[i]]: j+=1
            for k in range(i,j+1): r[order[k]]=(i+j)/2+1
            i=j+1
        return r
    rx,ry=ranks([p[0] for p in pairs]),ranks([p[1] for p in pairs])
    mx,my=statistics.mean(rx),statistics.mean(ry)
    den=(sum((a-mx)**2 for a in rx)*sum((b-my)**2 for b in ry))**0.5
    return round(sum((a-mx)*(b-my) for a,b in zip(rx,ry))/den,3) if den else None
def drills():
    out={}
    base=RESULTS/"wide5-drills"
    if base.exists():
        for d in sorted(base.iterdir()):
            f=d/"results.json"
            if not f.exists(): continue
            data=json.loads(f.read_text()); seat=d.name; out[seat]={}
            for name,sc in data.get("scenarios",{}).items():
                runs=sc.get("runs",[])
                out[seat][name]={"n":len(runs),"win":sc.get("win"),"lose":sc.get("lose"),"timeout":sc.get("timeout"),
                                 "mean_score":sc.get("mean_score"),"scores":[r.get("score") for r in runs],
                                 "replay_ok":all(r.get("replay_ok") for r in runs) if runs else None}
    return out
def main():
    cells={}
    for bdir in sorted(BATCHES.glob("wide5-*")):
        if not bdir.is_dir() or "partial" in bdir.name or "contended" in bdir.name or "invalid" in bdir.name: continue
        if not (bdir/"manifest.json").exists(): continue
        cell,rows,unv=parse_batch(bdir)
        if rows: cells[bdir.name]=agg_cell(cell,rows,unv)
    dr=drills()
    payload={"cells":cells,"drills":dr}
    (RESULTS/"wide5-standings.json").write_text(json.dumps(payload,indent=1))
    lines=["# Wave 5 results (auto, wide5_metrics.py)","","## Coaching cells","",
      "| cell | n | W-D-L | score | surv med | workers@4000 | mil train ok (matches>0) | army_max med | first atk | rej | cant_aff share | valid | compliance |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name,c in cells.items():
        script=c["cell"].get("script","?")
        comp=c["compliance"].get(script,{}).get("accepted_rate") if script in c["compliance"] else None
        lines.append("| %s | %s | %s-%s-%s | %s | %s | %s | %s (%s/%s) | %s | %s@%s | %s | %s | %s | %s |" % (name,c[chr(110)],c[chr(87)],c[chr(68)],c[chr(76)],c["score"],c["survival_med"],c["workers_4000_med"],c["mil_train_ok_total"],c["mil_train_matches_gt0"],c[chr(110)],c["army_max_med"],c["first_attack_med"],c["army_at_attack_med"],c["rejection_rate"],c["cant_afford_share_rej"],c["valid_rate"],comp))
    if dr:
        lines+=["","## New drills scorecard (mean score, wins/n)","","| seat | defend_the_expansion | counter_harassment | mean |","|---|---|---|---|"]
        for seat,sc in dr.items():
            vals=[]
            cells_md=[]
            for name in ("defend_the_expansion","counter_harassment"):
                s=sc.get(name)
                if s: vals.append(s["mean_score"]); cells_md.append("%s (%s/%s)" % (s["mean_score"],s["win"],s["n"]))
                else: cells_md.append("-")
            lines.append(f"| {seat} | {cells_md[0]} | {cells_md[1]} | {round(statistics.mean(vals),1) if vals else None} |")
    (SYS/"docs/wide/wide5-results.md").write_text("\n".join(lines)+"\n")
    print(json.dumps({k:{x:v[x] for x in ("n","W","D","L","score","survival_med","workers_4000_med","mil_train_ok_total","mil_train_matches_gt0","army_max_med","rejection_rate","valid_rate")} for k,v in cells.items()},indent=1))
    if dr: print("drills seats",list(dr))
if __name__=="__main__": main()
