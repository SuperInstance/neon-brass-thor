import json, glob, statistics, math, os
BASE=os.path.expanduser("~/neon-brass-thor/system/results/batches")
def pct(v,p):
    if not v: return float("nan")
    v=sorted(v); k=(len(v)-1)*p/100; f=math.floor(k); c=math.ceil(k)
    return v[int(k)] if f==c else v[f]*(c-k)+v[c]*(k-f)
def stats(v):
    if not v: return {}
    return dict(n=len(v), med=round(statistics.median(v),1), mean=round(statistics.mean(v),1), p90=round(pct(v,90),1), p99=round(pct(v,99),1), min=min(v), max=max(v))
def ols(xs,ys):
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    sxy=sum((x-mx)*(y-my) for x,y in zip(xs,ys)); sxx=sum((x-mx)**2 for x in xs); syy=sum((y-my)**2 for y in ys)
    b=sxy/sxx if sxx else 0; a=my-b*mx
    ss=sum((y-(a+b*x))**2 for x,y in zip(xs,ys)); st=syy
    return a,b,(1-ss/st if st else 0),(sxy/math.sqrt(sxx*syy) if sxx and syy else 0)
def ols2(X1,X2,Y):
    n=len(Y); s=sum
    A=[[n,s(X1),s(X2)],[s(X1),s([x*x for x in X1]),s([a*b for a,b in zip(X1,X2)])],[s(X2),s([a*b for a,b in zip(X1,X2)]),s([x*x for x in X2])]]
    B=[s(Y),s([a*b for a,b in zip(X1,Y)]),s([a*b for a,b in zip(X2,Y)])]
    M=[row[:]+[B[i]] for i,row in enumerate(A)]
    for i in range(3):
        piv=max(range(i,3),key=lambda r: abs(M[r][i])); M[i],M[piv]=M[piv],M[i]
        d=M[i][i]
        for j in range(i,4): M[i][j]/=d
        for r in range(3):
            if r!=i:
                f=M[r][i]
                for j in range(i,4): M[r][j]-=f*M[i][j]
    a,b,c=M[0][3],M[1][3],M[2][3]
    my=sum(Y)/n; ss=sum((y-(a+b*x1+c*x2))**2 for x1,x2,y in zip(X1,X2,Y)); st=sum((y-my)**2 for y in Y)
    return a,b,c,1-ss/st
rows=[]; matches=[]
for batchdir in sorted(glob.glob(BASE+"/*")):
    bid=os.path.basename(batchdir)
    for f in sorted(glob.glob(batchdir+"/*.jsonl")):
        mid=os.path.basename(f)[:-6]
        profiles={}; ruleset=None; end=None; decs=[]
        for line in open(f):
            try: d=json.loads(line)
            except: continue
            if d.get("type")=="match_start":
                ruleset=d.get("ruleset")
                for i,p in enumerate(d.get("config",{}).get("players",[])):
                    c=p.get("controller",{})
                    profiles[i]=(c.get("profile") or c.get("type"), c.get("model") or c.get("level"))
            elif d.get("type")=="decision" and d.get("controller")=="llm": decs.append(d)
            elif d.get("type")=="match_end": end=d
        opp={0:profiles.get(1,("?",))[0],1:profiles.get(0,("?",))[0]}
        for d in decs:
            pl=d["player"]; prof,model=profiles.get(pl,("?","?")); tok=d.get("tokens") or {}
            rows.append(dict(batch=bid,match=mid,ruleset=(d.get("prompt_meta") or {}).get("ruleset") or ruleset,profile=prof,model=model,opp=opp.get(pl),player=pl,tick=d.get("tick"),latency_ms=d.get("latency_ms"),cost_ticks=d.get("cost_ticks"),ptok=tok.get("prompt"),ctok=tok.get("completion"),rtok=tok.get("reasoning"),timed_out=d.get("timed_out"),ncmd=len(d.get("commands") or [])))
        if end:
            for i,p in enumerate(end.get("players",[])):
                matches.append(dict(batch=bid,match=mid,player=i,profile=profiles.get(i,("?",))[0],ticks=end.get("ticks"),decisions=p.get("decisions"),total_cost_ticks=p.get("total_cost_ticks"),avg_latency_ms=p.get("avg_latency_ms"),wall_ms=end.get("wall_ms"),winner=end.get("winner")))
print("total LLM decisions:",len(rows)," matches:",len(set((r["batch"],r["match"]) for r in rows)))
def show(label,rs):
    lat=[r["latency_ms"] for r in rs if r["latency_ms"] is not None]
    print("\n==",label,"n=",len(rs))
    print(" latency_ms",stats(lat))
    print(" cost_ticks",stats([r["cost_ticks"] for r in rs if r["cost_ticks"] is not None]))
    print(" prompt_tok",stats([r["ptok"] for r in rs if r["ptok"]]))
    print(" compl_tok ",stats([r["ctok"] for r in rs if r["ctok"] is not None]))
    xs=[r for r in rs if r["ptok"] and r["ctok"] is not None and r["latency_ms"]]
    if len(xs)>30:
        a,b,r2,r=ols([x["ptok"] for x in xs],[x["latency_ms"] for x in xs])
        print(f" OLS lat~prompt: intercept={a:.1f}ms slope={b:.4f} ms/tok ({b*1000:.1f} ms/1k) R2={r2:.3f} r={r:.3f}")
        a,b,c,r2=ols2([x["ptok"] for x in xs],[x["ctok"] for x in xs],[x["latency_ms"] for x in xs])
        mp=statistics.median([x["ptok"] for x in xs]); mc=statistics.median([x["ctok"] for x in xs]); tot=a+b*mp+c*mc
        print(f" OLS lat~prompt+compl: a={a:.1f} b_prompt={b:.4f} ms/tok c_compl={c:.3f} ms/tok R2={r2:.3f}")
        print(f"  at median ptok={mp} ctok={mc}: prefill~{b*mp:.0f}ms decode~{c*mc:.0f}ms intercept {a:.0f}ms shares prefill {100*b*mp/tot:.1f}% decode {100*c*mc/tot:.1f}% fixed {100*a/tot:.1f}%")
        if c>0 and b>0: print(f"  implied decode {1000/c:.1f} tok/s prefill {1000/b:.0f} tok/s")
    return lat
for bid in sorted(set(r["batch"] for r in rows)):
    show("BATCH "+bid+" ALL",[r for r in rows if r["batch"]==bid])
    for prof in sorted(set(r["profile"] for r in rows if r["batch"]==bid)):
        show(bid+" :: "+str(prof),[r for r in rows if r["batch"]==bid and r["profile"]==prof])
print("\n\n### GEMMA by opponent")
g=[r for r in rows if "gemma" in (r["profile"] or "")]
for bid in sorted(set(r["batch"] for r in g)):
    for opp in sorted(set(str(r["opp"]) for r in g if r["batch"]==bid)):
        show(f"gemma {bid} vs {opp}",[r for r in g if r["batch"]==bid and str(r["opp"])==opp])
print("\n### GEMMA by ruleset")
for rs_ in sorted(set(str(r["ruleset"]) for r in g)): show("gemma ruleset="+rs_,[r for r in g if str(r["ruleset"])==rs_])
print("\n### GEMMA by prompt bucket")
for lo,hi in [(0,3000),(3000,5000),(5000,6000),(6000,7000),(7000,9000),(9000,999999)]: show(f"gemma ptok {lo}-{hi}",[r for r in g if r["ptok"] and lo<=r["ptok"]<hi])
print("\n### GEMMA by tick phase")
for lo,hi in [(0,1000),(1000,3000),(3000,6000),(6000,9000),(9000,999999)]: show(f"gemma tick {lo}-{hi}",[r for r in g if r["tick"] is not None and lo<=r["tick"]<hi])
print("\n### cost_ticks share")
for bid in sorted(set(m["batch"] for m in matches)):
    for prof in sorted(set(str(m["profile"]) for m in matches if m["batch"]==bid)):
        ms=[m for m in matches if m["batch"]==bid and str(m["profile"])==prof and m["ticks"] and m["total_cost_ticks"] is not None]
        if not ms: continue
        shares=[100*m["total_cost_ticks"]/m["ticks"] for m in ms]
        print(f"{bid} {prof}: matches={len(ms)} cost_share% med={statistics.median(shares):.1f} mean={statistics.mean(shares):.1f} range={min(shares):.1f}-{max(shares):.1f} decisions/match med={statistics.median([m['decisions'] for m in ms])} ticks med={statistics.median([m['ticks'] for m in ms])}")
print("\n### timeouts")
for prof in sorted(set(str(r["profile"]) for r in rows)):
    rs=[r for r in rows if str(r["profile"])==prof]; print(prof,"timeouts",sum(1 for r in rs if r["timed_out"]),"/",len(rs))
json.dump({"rows":rows,"matches":matches},open(os.path.expanduser("~/neon-brass-thor/system/gemma-eval/perf/trace-rows.json"),"w"))
print("wrote trace-rows.json")
