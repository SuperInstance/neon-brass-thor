#!/usr/bin/env python3
"""Failure analysis for the Gemma SFT checkpoint from league traces.
Classifies every Gemma match: rejection classes, latency cost, economy,
combat exchange, build timings. Offline; reads manifests + traces only."""
import json, collections, statistics, sys
from pathlib import Path

BATCHES = Path.home()/"neon-brass-thor/system/results/batches"

def analyse_match(x):
    labels=x["labels"]; gi=[i for i,c in enumerate(labels) if "gemma" in c][0]
    s=x["summary"]; trace=Path(s["trace"])
    rows=[json.loads(l) for l in open(trace)]
    dec=[r for r in rows if r["type"]=="decision" and r["player"]==gi]
    end=[r for r in rows if r["type"]=="match_end"][0]
    st=end["stats"][str(gi)]; so=end["stats"][str(1-gi)]
    rej=collections.Counter(); rej_tool=collections.Counter(); ok_tool=collections.Counter()
    lat=[]; cost=0; first_build={}
    brass_curve=[]; pop_curve=[]
    val_lost_when_behind=0.0; val_lost_total=0.0
    for r in dec:
        lat.append(r["latency_ms"]); cost+=r["cost_ticks"]
        for c,res in zip(r["commands"], r["results"]):
            t=c.get("tool","?")
            if res.get("ok"):
                ok_tool[t]+=1
                if t=="build" and c.get("building") not in first_build:
                    first_build[c.get("building")]=r["tick"]
            else:
                rej[res.get("error","?")]+=1; rej_tool[t]+=1
        brass_curve.append((r["tick"], r["obs"]["resources"]["brass"]))
        pop_curve.append((r["tick"], r["obs"]["resources"]["pop"]))
        sh=r["reward"]["shaping"]
        val_lost_total+=sh["d_own_value_lost"]
        # behind proxy: own visible army value vs visible enemy count present
        ve=r["obs"].get("visible_enemies") or []
        if ve and sh["d_own_value_lost"]>0:
            val_lost_when_behind+=sh["d_own_value_lost"]
    outcome = "D" if s["winner"]==2 else ("W" if s["winner"]==gi else "L")
    return dict(
        match=x["match_id"], opp=labels[1-gi], outcome=outcome, ticks=s["ticks"],
        end_reason=("hq" if st["hq_hp"]<=0 or so["hq_hp"]<=0 else "cap"),
        rej=dict(rej), rej_tool=dict(rej_tool), ok_tool=dict(ok_tool),
        n_cmd=sum(rej.values())+sum(ok_tool.values()), n_rej=sum(rej.values()),
        med_lat=statistics.median(lat) if lat else 0, cost_ticks=cost,
        cost_share=cost/max(s["ticks"],1),
        gathered=st["resources_gathered"], gathered_opp=so["resources_gathered"],
        spent=st["brass_spent"], banked_end=st["brass"],
        units_built=st["units_built"], units_lost=st["units_lost"], kills=st["kills"],
        val_dest=st["value_destroyed"], val_lost=st["value_lost"],
        val_lost_contact=val_lost_when_behind,
        first_build=first_build, techs=st.get("techs",[]), mast_income=st.get("mast_income",0),
        ret=s["returns"][gi], hq_hp=st["hq_hp"], opp_hq_hp=so["hq_hp"],
        max_pop=max(p for _,p in pop_curve) if pop_curve else 0,
        mean_banked=statistics.mean(b for _,b in brass_curve) if brass_curve else 0,
    )

def main():
    out=[]
    for batch in ["league-20261219-b","playtest-20261219"]:
        m=json.load(open(BATCHES/batch/"manifest.json"))
        for x in m["matches"]:
            if any("gemma" in c for c in x["labels"]):
                r=analyse_match(x); r["batch"]=batch; out.append(r)
    Path("~/neon-brass-thor/system/gemma-eval/gemma-failure-analysis.json").expanduser().write_text(json.dumps(out,indent=1))
    # aggregate by outcome+opp class
    for r in out:
        print(f"{r[chr(98)+chr(97)+chr(116)+chr(99)+chr(104)][:14]:14} {r[chr(111)+chr(117)+chr(116)+chr(99)+chr(111)+chr(109)+chr(101)]} vs {r[chr(111)+chr(112)+chr(112)]:28} ticks={r[chr(116)+chr(105)+chr(99)+chr(107)+chr(115)]:5} rej={r[chr(110)+chr(95)+chr(114)+chr(101)+chr(106)]}/{r[chr(110)+chr(95)+chr(99)+chr(109)+chr(100)]} medlat={r[chr(109)+chr(101)+chr(100)+chr(95)+chr(108)+chr(97)+chr(116)]:5.0f} costshare={r[chr(99)+chr(111)+chr(115)+chr(116)+chr(95)+chr(115)+chr(104)+chr(97)+chr(114)+chr(101)]:.2f} gath={r[chr(103)+chr(97)+chr(116)+chr(104)+chr(101)+chr(114)+chr(101)+chr(100)]}/{r[chr(103)+chr(97)+chr(116)+chr(104)+chr(101)+chr(114)+chr(101)+chr(100)+chr(95)+chr(111)+chr(112)+chr(112)]} vd/vl={r[chr(118)+chr(97)+chr(108)+chr(95)+chr(100)+chr(101)+chr(115)+chr(116)]}/{r[chr(118)+chr(97)+chr(108)+chr(95)+chr(108)+chr(111)+chr(115)+chr(116)]} ret={r[chr(114)+chr(101)+chr(116)]:.2f}")
    print()
    print("=== rejection classes, all Gemma matches ===")
    tot=collections.Counter(); tott=collections.Counter()
    for r in out:
        tot.update(r["rej"]); tott.update(r["rej_tool"])
    print("by error:", dict(tot.most_common()))
    print("by tool:", dict(tott.most_common()))
    print()
    print("=== losses only ===")
    losses=[r for r in out if r["outcome"]=="L"]
    tot=collections.Counter()
    for r in losses: tot.update(r["rej"])
    print("n losses:",len(losses),"rejections:",dict(tot.most_common()))
    print("mean cost_share losses:", round(statistics.mean(r["cost_share"] for r in losses),3))
    print("mean gathered ratio losses:", round(statistics.mean(r["gathered"]/max(r["gathered_opp"],1) for r in losses),3))
    print("mean val_dest/val_lost losses:", round(statistics.mean(r["val_dest"]/max(r["val_lost"],1) for r in losses),3))
    print("mean banked_end losses:", round(statistics.mean(r["banked_end"] for r in losses),1))
    print("first barracks tick (losses):", [r["first_build"].get("barracks") for r in losses])
    print("first factory tick (losses):", [r["first_build"].get("factory") for r in losses])
    print("techs in losses:", [r["techs"] for r in losses])
if __name__=="__main__": main()
