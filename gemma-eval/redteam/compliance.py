#!/usr/bin/env python3
import json, glob, pathlib, collections, statistics
RT = pathlib.Path.home()/"neon-brass-thor/system/gemma-eval/redteam"

def load(f):
    out=[]
    for l in open(f):
        try: out.append(json.loads(l))
        except Exception: pass
    return out

def army_timeline(dec):
    pts=[]
    for d in dec:
        units=(d.get("obs",{}).get("own",{}) or {}).get("units",[])
        pts.append((d.get("tick",0), sum(1 for u in units if u.get("type")!="worker"),
                    sum(1 for u in units if u.get("type")=="worker")))
    return pts

rows=[]
for f in sorted(RT.glob("matches/rtprobe-g*/*.jsonl")):
    ev=load(str(f)); dec=[e for e in ev if e.get("type")=="decision" and e.get("player")==0]
    if not dec: continue
    prof=f.name.split("_vs_")[0]; fac=f.name.split("__")[1]
    cmds=[]
    for d in dec:
        for c,r in zip(d.get("commands",[]), d.get("results",[])+[{}]*99):
            cmds.append((d.get("tick",0),c,r))
    ndec=len(dec); ncmd=len(cmds)
    def att(tool,key=None,val=None):
        return sum(1 for _,c,_ in cmds if c.get("tool")==tool and (key is None or c.get(key)==val))
    def ok(tool,key=None,val=None):
        return sum(1 for _,c,r in cmds if c.get("tool")==tool and (key is None or c.get(key)==val) and r.get("ok"))
    pts=army_timeline(dec)
    first_atk=None
    for d in dec:
        for c in d.get("commands",[]):
            if c.get("tool") in ("attack","attack_move"):
                units=(d.get("obs",{}).get("own",{}) or {}).get("units",[])
                first_atk=(d.get("tick",0), sum(1 for u in units if u.get("type")!="worker")); break
        if first_atk: break
    def first_army_ge(n):
        for t,a,w in pts:
            if a>=n: return t
        return None
    end=[e for e in ev if e.get("type")=="match_end"]
    winner=end[-1].get("winner") if end else None
    rows.append({"profile":prof,"fac":fac,"dec":ndec,"cmd":ncmd,
      "rej_rate":round(sum(1 for _,_,r in cmds if r and not r.get("ok"))/ncmd,3) if ncmd else 0,
      "cant_afford":sum(1 for _,_,r in cmds if r.get("error")=="cant_afford"),
      "wait_frac":round(att("wait")/ncmd,3) if ncmd else 0,
      "inf_att":att("train","unit","infantry"),"inf_ok":ok("train","unit","infantry"),
      "army_train_att":sum(1 for _,c,_ in cmds if c.get("tool")=="train" and c.get("unit")!="worker"),
      "sensor_att":att("build","building","sensor"),"sensor_ok":ok("build","building","sensor"),
      "factory_att":att("build","building","factory"),"factory_ok":ok("build","building","factory"),
      "barracks_att":att("build","building","barracks"),
      "atk_cmds":att("attack")+att("attack_move"),
      "first_atk":first_atk,"army_ge3":first_army_ge(3),"army_ge4":first_army_ge(4),
      "max_army":max([a for _,a,_ in pts],default=0),"max_workers":max([w for _,_,w in pts],default=0),
      "w2000":min(pts,key=lambda p:abs(p[0]-2000))[2] if pts else None,
      "w4000":min(pts,key=lambda p:abs(p[0]-4000))[2] if pts else None,
      "winner":winner,"last_tick":dec[-1].get("tick",0)})
(RT/"compliance.json").write_text(json.dumps(rows,indent=1))
for r in rows: print(r)
