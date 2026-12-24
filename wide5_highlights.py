#!/usr/bin/env python3
"""Wave 5 highlights: coached-vs-twin curves, drill scorecard, best frame (trace-rendered)."""
import json, statistics
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
SYS=Path.home()/"neon-brass-thor/system"; RESULTS=SYS/"results"; DOCS=SYS/"docs/wide"
data=json.loads((RESULTS/"wide5-standings.json").read_text())
cells=data["cells"]; drills=data.get("drills",{})
# curves
fig,axes=plt.subplots(2,2,figsize=(12,8),sharex=True)
for row,subj in enumerate(("sft1","v2f")):
    for script in ("twin","mil","eco","comb"):
        c=cells.get(f"wide5-{subj}-{script}-normal")
        if not c: continue
        xs=[t for t in range(0,12500,500)]
        axes[row][0].plot(xs,c["curves"]["workers"],label=script,marker="o",ms=2)
        axes[row][1].plot(xs,c["curves"]["army"],label=script,marker="o",ms=2)
    axes[row][0].set_title(f"{subj} median workers"); axes[row][1].set_title(f"{subj} median army")
    for ax in axes[row]: ax.grid(alpha=.3); ax.legend(); ax.set_xlabel("tick")
fig.suptitle("Wave 5 coaching: coached vs uncoached twin (vs scripted:normal, n=6/cell)")
fig.tight_layout(); fig.savefig(DOCS/"wide5-economy-army-curves.png",dpi=140); plt.close(fig)
# drill scorecard
if drills:
    seats=list(drills)
    fig,ax=plt.subplots(figsize=(11,6))
    x=range(len(seats)); w=0.38
    for i,name in enumerate(("defend_the_expansion","counter_harassment")):
        vals=[(drills[s].get(name) or {}).get("mean_score") or 0 for s in seats]
        ax.bar([j+(i-0.5)*w for j in x],vals,width=w,label=name)
    ax.set_xticks(list(x)); ax.set_xticklabels(seats,rotation=30,ha="right")
    ax.set_ylabel("mean score (5 seeds)"); ax.set_title("Wave 5 new drills scorecard")
    ax.grid(axis="y",alpha=.3); ax.legend(); fig.tight_layout()
    fig.savefig(DOCS/"wide5-drill-scorecard.png",dpi=140); plt.close(fig)
print("highlights done", list(cells), list(drills))
