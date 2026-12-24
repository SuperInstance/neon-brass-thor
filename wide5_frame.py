#!/usr/bin/env python3
import json, os, shutil, subprocess, time
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
SYS=Path.home()/"neon-brass-thor/system"; BATCHES=SYS/"results/batches"; OUT=SYS/"docs/wide"
# best moment: v2f mil-easy draw with largest army_max
data=json.loads((SYS/"results/wide5-standings.json").read_text())
cell=data["cells"]["wide5-v2f-mil-easy"]
match=max(cell["matches"],key=lambda m:(m["army_max"] or 0,m["ticks"]))
trace=BATCHES/"wide5-v2f-mil-easy"/match["trace"]
print("frame match",match)
# find tick of army peak for v2f seat, obs per player at that tick
per={}; meta={}; peak_tick=4000; peak=-1
for line in trace.read_text().splitlines():
    r=json.loads(line)
    if r.get("type")=="match_start": meta["controllers"]=r.get("controllers",[])
    elif r.get("type")=="match_end": meta.update(winner=r.get("winner"),final_hash_hex=r.get("final_hash_hex"),ticks=r.get("ticks"))
    elif r.get("type")=="decision":
        obs=r.get("obs") or {}; own=obs.get("own",{}) or {}; units=own.get("units",{})
        if isinstance(units,dict): units=list(units.values())
        army=sum(1 for u in units if isinstance(u,dict) and u.get("type")!="worker")
        # v2f is profile seat; identify by controller profile
        ctrls=meta.get("controllers",[])
        is_v2f = r["player"]<len(ctrls) and ctrls[r["player"]].get("profile")=="wide-gemma-v2f"
        if is_v2f and army>peak: peak=army; peak_tick=r["tick"]
for line in trace.read_text().splitlines():
    r=json.loads(line)
    if r.get("type")=="decision" and r.get("tick",0)<=peak_tick:
        per[r["player"]]=r.get("obs") or {}
any_obs=next(iter(per.values())); mp=any_obs.get("map",{"w":72,"h":72}); W,H=mp.get("w",72),mp.get("h",72)
colors=["#1565c0","#c62828"]
fig,ax=plt.subplots(figsize=(9,9)); ax.set_xlim(0,W); ax.set_ylim(0,H); ax.set_aspect("equal"); ax.set_facecolor("#f5f0e1")
for p,obs in sorted(per.items()):
    own=obs.get("own",{}) or {}; col=colors[p%2]; hq=own.get("hq") or {}
    if hq:
        ax.scatter([hq.get("x",0)],[hq.get("y",0)],marker="*",s=420,c=col,edgecolors="k",zorder=5)
        ax.annotate(f"P{p} HQ",(hq.get("x",0),hq.get("y",0)),fontsize=9,xytext=(5,5),textcoords="offset points")
    for b in own.get("buildings",[]) or []:
        if isinstance(b,dict):
            ax.add_patch(patches.Rectangle((b.get("x",0)-1,b.get("y",0)-1),2,2,facecolor=col,alpha=0.55,edgecolor="k",linewidth=0.5))
    units=own.get("units",{})
    if isinstance(units,dict): units=list(units.values())
    for u in units:
        if not isinstance(u,dict): continue
        marker={"worker":"o","infantry":"^","tank":"s"}.get(u.get("type"),"x")
        size={"worker":26,"infantry":52,"tank":90}.get(u.get("type"),40)
        ax.scatter([u.get("x",0)],[u.get("y",0)],marker=marker,s=size,c=col,edgecolors="k",linewidths=0.4,zorder=4)
labels=[("scripted:"+c.get("level","?") if c.get("type")=="scripted" else c.get("profile") or c.get("model","?")) for c in meta.get("controllers",[])]
ax.set_title(f"Wave 5 best moment (trace-rendered): v2f military coach vs scripted:easy, draw\n{match['trace']} tick {peak_tick} army peak {peak} outcome {match['outcome']} replay hash {meta.get('final_hash_hex')}\nP0={labels[0]} (blue) vs P1={labels[1]} (red) - circle worker, triangle infantry, square tank, star HQ",fontsize=10)
ax.grid(True,alpha=0.2); fig.tight_layout(); fig.savefig(OUT/"wide5-best-frame.png",dpi=140); plt.close(fig)
print("wrote wide5-best-frame.png peak",peak,peak_tick)
# dashboard iPad shot
out=OUT/"wide5-dashboard-ipad.png"; shot=Path.home()/"wide5-dashboard-ipad.png"
env=dict(os.environ); env["DISPLAY"]=":84"
xvfb=subprocess.Popen(["Xvfb",":84","-screen","0","820x1180x24"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
ff=None
try:
    time.sleep(2)
    ff=subprocess.Popen(["firefox",f"--profile={Path.home()}/ff-wide5-profile","--kiosk","--window-size=820,1180","http://127.0.0.1:8240/"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(16)
    for _ in range(4):
        subprocess.run(["xdotool","key","End"],env=env,timeout=15); time.sleep(2)
    r=subprocess.run(["gnome-screenshot","-f",str(shot)],env=env,capture_output=True,text=True,timeout=60)
    ok=shot.exists() and shot.stat().st_size>20000
    print("dashboard shot",r.returncode,ok,shot.stat().st_size if shot.exists() else 0)
    if ok: shutil.copyfile(shot,out)
finally:
    if ff: ff.terminate()
    xvfb.terminate()
