#!/usr/bin/env python3
"""Wave 0 trace mining: per-match strategy parameters from Neon Brass traces.

Reads results/batches/*/*.jsonl (match_start, decision, match_end records).
Extracts per side: worker curve, first-attack tick + army size, unit mix over
time, rejection rate by phase, latency. Writes JSON summary + charts (PNG).
Run on the Thor: python3 mine_traces.py
"""
import json, math, statistics, collections
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
BATCHES = ["league-20261219-a", "league-20261219-b", "playtest-20261219", "pmar-ab-20261219"]
OUT = SYS / "docs/wide"
OUT.mkdir(parents=True, exist_ok=True)

def pct(v, q):
    if not v: return None
    s = sorted(v); k = (len(s)-1)*q; f = math.floor(k); c = math.ceil(k)
    return s[int(k)] if f == c else s[f]*(c-k)+s[c]*(k-f)

def med(v):
    v = [x for x in v if x is not None]
    return round(statistics.median(v), 2) if v else None

def unit_counts(obs):
    own = obs.get("own", {}) or {}
    units = own.get("units", {})
    if isinstance(units, dict): units = list(units.values())
    c = collections.Counter()
    for u in units:
        if isinstance(u, dict): c[u.get("type", "?")] += 1
    return c

def side_label(ctrl):
    if ctrl.get("type") == "scripted": return "scripted:" + ctrl.get("level", "?")
    return ctrl.get("profile") or ctrl.get("model", "?")

matches = []
for b in BATCHES:
    d = SYS / "results/batches" / b
    if not d.exists(): continue
    for f in sorted(d.glob("*.jsonl")):
        sides = {}
        end = None; start = None
        try:
            lines = f.read_text().splitlines()
        except Exception:
            continue
        for line in lines:
            try: r = json.loads(line)
            except Exception: continue
            t = r.get("type")
            if t == "match_start": start = r
            elif t == "match_end": end = r
            elif t == "decision":
                p = r["player"]; tick = r["tick"]
                s = sides.setdefault(p, {"decisions": [], "worker_curve": [], "army_curve": [],
                    "mix_curve": [], "first_attack_tick": None, "army_at_attack": None,
                    "rej": collections.Counter(), "cmd": collections.Counter(),
                    "lat": [], "build_ticks": {}})
                s["lat"].append(r.get("latency_ms", 0))
                obs = r.get("obs", {}) or {}
                uc = unit_counts(obs)
                army = sum(v for k, v in uc.items() if k != "worker")
                s["worker_curve"].append((tick, uc.get("worker", 0)))
                s["army_curve"].append((tick, army))
                tot = max(1, army)
                s["mix_curve"].append((tick, uc.get("infantry", 0)/tot, uc.get("tank", 0)/tot))
                for c, res in zip(r.get("commands", []), r.get("results", [])):
                    phase = "early" if tick < 2000 else ("mid" if tick < 6000 else "late")
                    s["cmd"][phase] += 1
                    if not res.get("ok", True): s["rej"][phase] += 1
                    tool = c.get("tool")
                    if tool == "build" and res.get("ok", True):
                        bt = c.get("building_type") or c.get("building") or "?"
                        s["build_ticks"].setdefault(str(bt), tick)
                    if tool in ("attack", "attack_move") and s["first_attack_tick"] is None:
                        s["first_attack_tick"] = tick; s["army_at_attack"] = army
        if not start or not end: continue
        labels = [side_label(c) for c in start.get("controllers", [])]
        winner = end.get("winner")
        for p, s in sides.items():
            if p >= len(labels): continue
            wc = dict(s["worker_curve"])
            def workers_at(t):
                v = [w for tk, w in s["worker_curve"] if tk <= t]
                return v[-1] if v else None
            def mix_at(t):
                v = [m for m in s["mix_curve"] if m[0] <= t]
                return (round(v[-1][1], 3), round(v[-1][2], 3)) if v else (None, None)
            rej_rate = {ph: (round(s["rej"][ph]/s["cmd"][ph], 3) if s["cmd"][ph] else None)
                        for ph in ("early", "mid", "late")}
            tot_cmd = sum(s["cmd"].values()); tot_rej = sum(s["rej"].values())
            matches.append({
                "batch": b, "match": f.name, "side": labels[p],
                "opponent": labels[1-p] if len(labels) > 1 else "?",
                "won": winner == p, "draw": winner not in (0, 1),
                "ticks": end.get("ticks"),
                "workers_1000": workers_at(1000), "workers_2000": workers_at(2000),
                "workers_4000": workers_at(4000), "workers_6000": workers_at(6000),
                "workers_max": max([w for _, w in s["worker_curve"]], default=None),
                "first_attack_tick": s["first_attack_tick"],
                "army_at_attack": s["army_at_attack"],
                "army_max": max([a for _, a in s["army_curve"]], default=None),
                "inf_share_4000": mix_at(4000)[0], "tank_share_4000": mix_at(4000)[1],
                "inf_share_end": mix_at(10**9)[0], "tank_share_end": mix_at(10**9)[1],
                "rej_rate": round(tot_rej/tot_cmd, 3) if tot_cmd else None,
                "rej_by_phase": rej_rate,
                "lat_med": med(s["lat"]), "lat_p90": round(pct(s["lat"], 0.9), 1) if s["lat"] else None,
                "build_ticks": s["build_ticks"],
                "worker_curve": s["worker_curve"][::max(1, len(s["worker_curve"])//40)],
            })

print(f"sides mined: {len(matches)}")
bots = sorted(set(m["side"] for m in matches))
summary = {}
for bot in bots:
    ms = [m for m in matches if m["side"] == bot]
    w = [m for m in ms if m["won"]]; l = [m for m in ms if not m["won"] and not m["draw"]]
    def agg(group, key): return med([m[key] for m in group])
    summary[bot] = {
        "n": len(ms), "wins": len(w), "losses": len(l), "draws": len(ms)-len(w)-len(l),
        "workers_2000": agg(ms, "workers_2000"), "workers_max": agg(ms, "workers_max"),
        "first_attack_tick": agg(ms, "first_attack_tick"), "army_at_attack": agg(ms, "army_at_attack"),
        "army_max": agg(ms, "army_max"), "tank_share_end": agg(ms, "tank_share_end"),
        "rej_rate": agg(ms, "rej_rate"), "lat_med": agg(ms, "lat_med"),
        "attacked_frac": round(len([m for m in ms if m["first_attack_tick"] is not None])/len(ms), 3) if ms else None,
        "first_barracks": med([m["build_ticks"].get("barracks") for m in ms]),
        "first_factory": med([m["build_ticks"].get("factory") for m in ms]),
        "first_depot": med([m["build_ticks"].get("depot") for m in ms]),
        "win_vs_loss": {k: {"win": agg(w, k), "loss": agg(l, k)} for k in
            ("workers_2000", "workers_4000", "workers_max", "first_attack_tick",
             "army_at_attack", "army_max", "tank_share_4000", "tank_share_end", "rej_rate", "lat_med")},
    }
    print(bot, summary[bot]["n"], f"W{len(w)} L{len(l)}",
          "w2k", summary[bot]["workers_2000"], "atk", summary[bot]["first_attack_tick"],
          "army@atk", summary[bot]["army_at_attack"], "rej", summary[bot]["rej_rate"],
          "lat", summary[bot]["lat_med"])

# Winner-vs-loser separation across all LLM sides (scripted excluded: it is the yardstick)
llm = [m for m in matches if not m["side"].startswith("scripted")]
W = [m for m in llm if m["won"]]; L = [m for m in llm if not m["won"] and not m["draw"]]
sep = {}
for k in ("workers_1000", "workers_2000", "workers_4000", "workers_max", "first_attack_tick",
          "army_at_attack", "army_max", "inf_share_4000", "tank_share_4000", "tank_share_end",
          "rej_rate", "lat_med"):
    sep[k] = {"winner_med": med([m[k] for m in W]), "loser_med": med([m[k] for m in L]),
              "n_win": len([m for m in W if m[k] is not None]), "n_loss": len([m for m in L if m[k] is not None])}
    print("SEP", k, sep[k])

# Rejection by phase per bot
rej_phase = {}
for bot in bots:
    ms = [m for m in matches if m["side"] == bot]
    rej_phase[bot] = {ph: med([m["rej_by_phase"][ph] for m in ms]) for ph in ("early", "mid", "late")}
print("REJPHASE", json.dumps(rej_phase))

out = {"summary": summary, "separation_llm": sep, "rej_by_phase": rej_phase,
       "matches": [{k: v for k, v in m.items() if k != "worker_curve"} for m in matches]}
(OUT / "trace-mining.json").write_text(json.dumps(out, indent=1))
print("wrote", OUT / "trace-mining.json")

# ---- charts ----
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    # 1. economy curves: median workers over ticks, winners vs losers (LLM sides)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for grp, lab, col in ((W, "LLM winners", "#2a7"), (L, "LLM losers", "#c33")):
        xs = list(range(0, 12001, 500)); ys = []
        for x in xs:
            vals = []
            for m in grp:
                v = [w for tk, w in m["worker_curve"] if tk <= x]
                if v: vals.append(v[-1])
            ys.append(statistics.median(vals) if vals else None)
        ax.plot(xs, ys, label=f"{lab} (n={len(grp)})", color=col, lw=2)
    ax.set_xlabel("tick"); ax.set_ylabel("workers (median)"); ax.legend()
    ax.set_title("Economy curves: LLM winners vs losers (rounds 1-2 traces)")
    fig.tight_layout(); fig.savefig(OUT / "economy-winner-loser.png", dpi=130); plt.close(fig)
    # 2. aggression: first-attack tick vs outcome, jittered strip per bot
    fig, ax = plt.subplots(figsize=(8, 4.5))
    import random; random.seed(7)
    for i, bot in enumerate(bots):
        for m in [x for x in matches if x["side"] == bot]:
            if m["first_attack_tick"] is None: continue
            col = "#2a7" if m["won"] else ("#999" if m["draw"] else "#c33")
            ax.scatter(m["first_attack_tick"], i + random.uniform(-.25, .25), c=col, s=28, alpha=.8)
    ax.set_yticks(range(len(bots))); ax.set_yticklabels(bots, fontsize=8)
    ax.set_xlabel("first attack tick"); ax.set_title("Aggression timing vs outcome (green win, red loss, grey draw)")
    fig.tight_layout(); fig.savefig(OUT / "aggression-vs-outcome.png", dpi=130); plt.close(fig)
    # 3. latency vs win rate (rounds 1+2, per LLM bot)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for bot in bots:
        if bot.startswith("scripted"): continue
        s = summary[bot]
        wr = s["wins"] / s["n"] if s["n"] else 0
        ax.scatter(s["lat_med"], wr, s=90)
        ax.annotate(bot, (s["lat_med"], wr), fontsize=8, xytext=(5, 5), textcoords="offset points")
    ax.set_xlabel("median decision latency (ms)"); ax.set_ylabel("win rate (all opponents)")
    ax.set_title("Latency vs win rate, rounds 1-2 (confounded: opponents differ)")
    fig.tight_layout(); fig.savefig(OUT / "latency-vs-winrate.png", dpi=130); plt.close(fig)
    print("charts written")
except Exception as e:
    print("CHARTS FAILED:", e)
