import json,glob,statistics,sys,collections
def seat_metrics(batch):
    dec=valid=cmds=rej=0; w4000=[]; army=[]; firstatk=[]; lat=[]; ticks=[]
    reasons=collections.Counter(); tools=collections.Counter()
    for f in sorted(glob.glob(f"/home/caseydigennaro/neon-brass-thor/system/results/batches/{batch}/*.jsonl")):
        if "scripted-hard_vs_scripted" in f: continue
        w=None; amax=0; fa=None
        for line in open(f):
            try: r=json.loads(line)
            except Exception: continue
            if r.get("type")=="end": ticks.append(r.get("ticks"))
            if r.get("controller")!="llm" or r.get("type")!="decision": continue
            dec+=1
            if any(x.get("ok") for x in r["results"]): valid+=1
            cmds+=len(r["commands"])
            for c,x in zip(r["commands"],r["results"]):
                tools[c.get("tool")]+=1
                if not x.get("ok"): rej+=1; reasons[x.get("error")]+=1
            if r.get("latency_ms"): lat.append(r["latency_ms"])
            units=(r["obs"].get("own") or {}).get("units") or {}
            if isinstance(units,dict): units=list(units.values())
            wk=sum(1 for u in units if isinstance(u,dict) and u.get("type")=="worker")
            ar=sum(1 for u in units if isinstance(u,dict) and u.get("type") not in ("worker",None))
            amax=max(amax,ar)
            if r["tick"]<=4000: w=wk
            if fa is None and any(c.get("tool") in ("attack","attack_move") for c in r["commands"]): fa=r["tick"]
        if w is not None: w4000.append(w)
        army.append(amax)
        if fa: firstatk.append(fa)
    lat.sort()
    return dict(batch=batch,dec=dec,valid=round(valid/dec,4),rej=round(rej/cmds,4) if cmds else None,
      w4000=statistics.median(w4000),w4000_all=w4000,army_max_med=statistics.median(army),
      first_atk_med=statistics.median(firstatk) if firstatk else None,
      lat_med=round(lat[len(lat)//2]) if lat else None,
      lat_p90=round(lat[int(len(lat)*0.9)]) if lat else None,
      reasons=dict(reasons.most_common()),tools=dict(tools.most_common()))
for b in sys.argv[1:]:
    print(json.dumps(seat_metrics(b),indent=1))
