#!/usr/bin/env python3
"""Wave 2 strategy-space metrics (neon-brass-wide lane).

Reads results/batches/wide2*/ (manifest + traces + <batch>-standings.json
verify overlay written by wide2_runner.py). Only replay-verified matches
count. Writes:
  results/wide2-standings.json   per-cell metrics, fidelity, main effects,
                                 Stage A best/worst selection per model
  docs/wide/wide2-results.md     human tables (updated as cells land)

Metric definitions follow Wave 0/1 (wide1_metrics.py): workers@T = own
worker count at last decision with tick <= T; first-attack = first
attack/attack_move command issued; survival = match ticks.
Fidelity: achieved workers@2000/4000 vs worker target, army at first
attack vs attack threshold, tank share vs mix clause.
Run on the Thor: python3 wide2_metrics.py
"""
import json, math, statistics, collections, re
from pathlib import Path
from datetime import datetime, timezone

SYS = Path.home() / "neon-brass-thor/system"
BATCHES_DIR = SYS / "results/batches"
RESULTS = SYS / "results"
DOCS_WIDE = SYS / "docs/wide"

CELL_RE = re.compile(r"wide2-(v2f|qwen35)-w(\d+)-a(\d+)(-tank)?$")


def pct(v, q):
    v = [x for x in v if x is not None]
    if not v:
        return None
    s = sorted(v)
    k = (len(s) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return s[int(k)] if f == c else s[f] * (c - k) + s[c] * (k - f)


def med(v):
    v = [x for x in v if x is not None]
    return round(statistics.median(v), 2) if v else None


def mean(v):
    v = [x for x in v if x is not None]
    return round(statistics.mean(v), 3) if v else None


def unit_counts(obs):
    own = obs.get("own", {}) or {}
    units = own.get("units", {})
    if isinstance(units, dict):
        units = list(units.values())
    c = collections.Counter()
    for u in units:
        if isinstance(u, dict):
            c[u.get("type", "?")] += 1
    return c


def side_label(ctrl):
    if ctrl.get("type") == "scripted":
        return "scripted:" + ctrl.get("level", "?")
    return ctrl.get("profile") or ctrl.get("model", "?")


def parse_match(trace_path):
    start = end = None
    sides = {}
    for line in Path(trace_path).read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("type")
        if t == "match_start":
            start = r
        elif t == "match_end":
            end = r
        elif t == "decision":
            p, tick = r["player"], r["tick"]
            s = sides.setdefault(p, {
                "lat": [], "decisions": 0, "valid_decisions": 0,
                "commands": 0, "rejected": 0, "timeouts": 0,
                "cost_ticks": 0, "worker_curve": [], "army_curve": [],
                "mix_curve": [], "first_attack_tick": None,
                "army_at_attack": None})
            s["decisions"] += 1
            s["lat"].append(r.get("latency_ms", 0))
            s["cost_ticks"] += r.get("cost_ticks", 0) or 0
            if r.get("timed_out"):
                s["timeouts"] += 1
            uc = unit_counts(r.get("obs", {}) or {})
            army = sum(v for k, v in uc.items() if k != "worker")
            s["worker_curve"].append((tick, uc.get("worker", 0)))
            s["army_curve"].append((tick, army))
            s["mix_curve"].append((tick, uc.get("tank", 0) / max(1, army)))
            any_ok = False
            for c, res in zip(r.get("commands", []), r.get("results", [])):
                s["commands"] += 1
                if res.get("ok", True):
                    any_ok = True
                else:
                    s["rejected"] += 1
                if c.get("tool") in ("attack", "attack_move") \
                        and s["first_attack_tick"] is None:
                    s["first_attack_tick"] = tick
                    s["army_at_attack"] = army
            if any_ok:
                s["valid_decisions"] += 1
    if not start or not end:
        return None
    labels = [side_label(c) for c in start.get("controllers", [])]
    winner, ticks = end.get("winner"), end.get("ticks")

    def at(curve, t):
        v = [x for tk, x in curve if tk <= t]
        return v[-1] if v else None

    out = {}
    for p, s in sides.items():
        if p >= len(labels):
            continue
        out[p] = {
            "label": labels[p],
            "opponent": labels[1 - p] if len(labels) > 1 else "?",
            "outcome": "D" if winner not in (0, 1)
                       else ("W" if winner == p else "L"),
            "ticks": ticks, "decisions": s["decisions"],
            "valid_decisions": s["valid_decisions"],
            "commands": s["commands"], "rejected": s["rejected"],
            "timeouts": s["timeouts"], "cost_ticks": s["cost_ticks"],
            "lat": s["lat"],
            "workers_2000": at(s["worker_curve"], 2000),
            "workers_4000": at(s["worker_curve"], 4000),
            "workers_max": max([w for _, w in s["worker_curve"]], default=None),
            "army_max": max([a for _, a in s["army_curve"]], default=None),
            "first_attack_tick": s["first_attack_tick"],
            "army_at_attack": s["army_at_attack"],
            "tank_share_end": round(at(s["mix_curve"], 10 ** 9), 3)
                              if at(s["mix_curve"], 10 ** 9) is not None else None,
            "tank_share_max": round(max([x for _, x in s["mix_curve"]],
                                        default=0), 3),
            "worker_curve": s["worker_curve"],
        }
    return {"labels": labels, "winner": winner, "ticks": ticks, "sides": out,
            "final_hash_hex": end.get("final_hash_hex")}


def load_overlay(batch_dir):
    sf = RESULTS / f"{batch_dir.name}-standings.json"
    vmap, verify, meta = {}, {"checked": 0, "passed": 0}, {}
    if sf.exists():
        try:
            saved = json.loads(sf.read_text())
            verify = saved.get("verify") or verify
            meta = saved.get("cell") or {}
            for m in saved.get("recent_matches", []):
                if m.get("match_id") is not None:
                    vmap[m["match_id"]] = m.get("verified")
        except Exception:
            pass
    return vmap, verify, meta


def collect():
    """Per-batch LLM-side rows (verified only) + unverified list."""
    batches = {}
    unverified = []
    for bdir in sorted(BATCHES_DIR.glob("wide2*")):
        if not bdir.is_dir() or bdir.name.startswith(("contended", "invalid")):
            continue
        mf = bdir / "manifest.json"
        if not mf.exists():
            continue
        manifest = json.loads(mf.read_text())
        vmap, verify, meta = load_overlay(bdir)
        rows = []
        for m in manifest.get("matches", []):
            summary = m.get("summary") or {}
            trace = summary.get("trace")
            if not trace:
                continue
            tpath = Path(trace)
            if not tpath.is_absolute():
                tpath = bdir / tpath.name
            if not tpath.exists():
                tpath = bdir / Path(trace).name
            if not tpath.exists():
                continue
            parsed = parse_match(tpath)
            if not parsed:
                continue
            mid = m.get("match_id") or summary.get("match_id")
            verified = vmap.get(mid)
            for p, side in parsed["sides"].items():
                if not side["label"].startswith("wide2-"):
                    continue
                row = dict(side)
                row.update({"batch": bdir.name, "match_id": mid,
                            "verified": verified,
                            "final_hash_hex": parsed["final_hash_hex"]})
                if verified:
                    rows.append(row)
                else:
                    unverified.append({"batch": bdir.name, "match_id": mid,
                                       "label": side["label"],
                                       "outcome": side["outcome"]})
        batches[bdir.name] = {"meta": meta, "verify": verify, "rows": rows}
    return batches, unverified


def agg_cell(rows):
    n = len(rows)
    w = sum(1 for r in rows if r["outcome"] == "W")
    d = sum(1 for r in rows if r["outcome"] == "D")
    l = sum(1 for r in rows if r["outcome"] == "L")
    cmds = sum(r["commands"] for r in rows)
    rej = sum(r["rejected"] for r in rows)
    dec = sum(r["decisions"] for r in rows)
    vdec = sum(r["valid_decisions"] for r in rows)
    lat = [x for r in rows for x in r["lat"]]
    return {
        "played": n, "w": w, "d": d, "l": l,
        "score": round((w + 0.5 * d) / n, 3) if n else None,
        "survival_med": med([r["ticks"] for r in rows]),
        "survival_mean": mean([r["ticks"] for r in rows]),
        "workers_2000": med([r["workers_2000"] for r in rows]),
        "workers_4000": med([r["workers_4000"] for r in rows]),
        "workers_max": med([r["workers_max"] for r in rows]),
        "army_max": med([r["army_max"] for r in rows]),
        "first_attack_tick": med([r["first_attack_tick"] for r in rows]),
        "army_at_attack": med([r["army_at_attack"] for r in rows]),
        "attacked_frac": round(
            sum(1 for r in rows if r["first_attack_tick"] is not None) / n, 3)
            if n else None,
        "tank_share_end": med([r["tank_share_end"] for r in rows]),
        "tank_share_max": med([r["tank_share_max"] for r in rows]),
        "rejection_rate": round(rej / cmds, 4) if cmds else None,
        "valid_decision_rate": round(vdec / dec, 4) if dec else None,
        "lat_med_ms": med(lat), "lat_p90_ms": round(pct(lat, 0.9), 1)
                      if lat else None,
        "decisions_per_match": round(dec / n, 1) if n else None,
        "timeouts": sum(r["timeouts"] for r in rows),
    }


def cell_key(meta, label):
    m = CELL_RE.match(label or "")
    if m:
        return {"model": m.group(1), "workers": int(m.group(2)),
                "army": int(m.group(3)), "tank": bool(m.group(4))}
    return {"model": meta.get("model"), "workers": meta.get("workers"),
            "army": meta.get("army"), "tank": meta.get("tank")}


def main_effects(cells, stage="A"):
    """Main effects from Stage A factorial: mean of cell means per level."""
    sel = {k: v for k, v in cells.items()
           if v["meta"].get("stage") == stage and v["agg"]["played"]}
    out = {}
    for model in ("v2f", "qwen35", "pooled"):
        rows = [v for v in sel.values()
                if model == "pooled" or v["key"]["model"] == model]
        if not rows:
            continue
        eff = {}
        for axis in ("workers", "army"):
            levels = sorted({v["key"][axis] for v in rows})
            eff[axis] = {}
            for lv in levels:
                sub = [v["agg"] for v in rows if v["key"][axis] == lv]
                eff[axis][str(lv)] = {
                    "cells": len(sub),
                    "score": mean([a["score"] for a in sub]),
                    "survival_med": mean([a["survival_med"] for a in sub]),
                    "workers_4000": mean([a["workers_4000"] for a in sub]),
                    "army_max": mean([a["army_max"] for a in sub]),
                    "first_attack_tick": mean(
                        [a["first_attack_tick"] for a in sub]),
                }
            lo, hi = str(levels[0]), str(levels[-1])
            eff[axis]["hi_minus_lo"] = {
                k: (round(eff[axis][hi][k] - eff[axis][lo][k], 3)
                    if eff[axis][hi].get(k) is not None
                    and eff[axis][lo].get(k) is not None else None)
                for k in ("score", "survival_med", "workers_4000", "army_max",
                          "first_attack_tick")}
        out[model] = eff
    return out


def selection(cells):
    """Best/worst Stage A cell per model + best overall.
    Rank: score, survival_med, workers_4000, army_max (all desc)."""
    def rank(v):
        a = v["agg"]
        return (a["score"] or 0, a["survival_med"] or 0,
                a["workers_4000"] or 0, a["army_max"] or 0)
    sel = {}
    stage_a = {k: v for k, v in cells.items()
               if v["meta"].get("stage") == "A" and v["agg"]["played"] >= 6}
    for model in ("v2f", "qwen35"):
        sub = {k: v for k, v in stage_a.items() if v["key"]["model"] == model}
        if len(sub) == 9:
            ordered = sorted(sub.items(), key=lambda kv: rank(kv[1]))
            sel[model] = {"worst": ordered[0][0], "best": ordered[-1][0],
                          "ranking": [k for k, _ in ordered]}
    if len(stage_a) == 18:
        ordered = sorted(stage_a.items(), key=lambda kv: rank(kv[1]))
        sel["overall"] = {"worst": ordered[0][0], "best": ordered[-1][0]}
    return sel


def main():
    batches, unverified = collect()
    cells = {}
    for bname, b in batches.items():
        if not b["rows"]:
            continue
        label = b["rows"][0]["label"]
        key = cell_key(b["meta"], label)
        agg = agg_cell(b["rows"])
        fid = {}
        if key.get("workers"):
            fid["workers_2000_minus_target"] = (
                round(agg["workers_2000"] - key["workers"], 2)
                if agg["workers_2000"] is not None else None)
            fid["workers_4000_minus_target"] = (
                round(agg["workers_4000"] - key["workers"], 2)
                if agg["workers_4000"] is not None else None)
        if key.get("army"):
            fid["army_at_attack_minus_threshold"] = (
                round(agg["army_at_attack"] - key["army"], 2)
                if agg["army_at_attack"] is not None else None)
        cells[bname] = {"profile": label, "meta": b["meta"], "key": key,
                        "verify": b["verify"], "agg": agg, "fidelity": fid,
                        "matches": [{k: r[k] for k in
                                     ("match_id", "outcome", "ticks",
                                      "workers_2000", "workers_4000",
                                      "army_max", "first_attack_tick",
                                      "army_at_attack", "tank_share_end",
                                      "decisions", "final_hash_hex")}
                                    for r in b["rows"]]}
    out = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "cells": cells, "main_effects_stageA": main_effects(cells),
           "selection_stageA": selection(cells),
           "unverified": unverified}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "wide2-standings.json").write_text(json.dumps(out, indent=1))
    write_md(out)
    print(f"cells={len(cells)} unverified={len(unverified)} "
          f"selection={out['selection_stageA']}")


def fmt(v):
    return "—" if v is None else str(v)


def write_md(out):
    cells = out["cells"]
    lines = [
        "# Wave 2 — strategy space results",
        "",
        "Design: Stage A economy floor (workers 6/10/14) × aggression timing "
        "(attack at army 6/10/15), infantry-only, wide-gemma-v2f think:false "
        "+ wide-qwen35, vs scripted:normal, v2@12000, seeds 1–3, both sides "
        "(108 matches). Stage B tank-leaning rerun of best/worst Stage-A cell "
        "per model (24) + best cell overall vs scripted:easy/hard (12). "
        "Stage C three define-bot doctrines (v2f) vs normal+easy (36). Only "
        "replay-verified matches count. Updated per cell by wide2_metrics.py; "
        "deviations from the matrix are recorded in docs/wide-experiments.md §4.1.",
        "",
    ]
    for stage, title in (("A", "Stage A — factorial vs scripted:normal"),
                         ("B", "Stage B — unit mix + best-cell stretch"),
                         ("C", "Stage C — define-bot doctrines")):
        sub = {k: v for k, v in sorted(cells.items())
               if v["meta"].get("stage") == stage}
        if not sub:
            continue
        lines += [f"## {title}", "",
                  "| Cell (batch) | Opp | W-D-L | Score | Survival med | "
                  "Workers@2000/4000 (target) | Army max | First atk tick/army "
                  "(thr) | Tank share end/max | Rej | Lat med/p90 ms | Dec/m | Verify |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for bname, v in sub.items():
            a, k = v["agg"], v["key"]
            lines.append(
                f"| {v['profile']} | {v['meta'].get('opponent','?')} | "
                f"{a['w']}-{a['d']}-{a['l']} | {fmt(a['score'])} | "
                f"{fmt(a['survival_med'])} | {fmt(a['workers_2000'])}/"
                f"{fmt(a['workers_4000'])} ({fmt(k.get('workers'))}) | "
                f"{fmt(a['army_max'])} | {fmt(a['first_attack_tick'])}/"
                f"{fmt(a['army_at_attack'])} ({fmt(k.get('army'))}) | "
                f"{fmt(a['tank_share_end'])}/{fmt(a['tank_share_max'])} | "
                f"{fmt(a['rejection_rate'])} | {fmt(a['lat_med_ms'])}/"
                f"{fmt(a['lat_p90_ms'])} | {fmt(a['decisions_per_match'])} | "
                f"{v['verify'].get('passed')}/{v['verify'].get('checked')} |")
        lines.append("")
    eff = out["main_effects_stageA"]
    if eff:
        lines += ["## Stage A main effects (mean of cell means)", ""]
        for model, e in eff.items():
            lines.append(f"### {model}")
            for axis in ("workers", "army"):
                if axis not in e:
                    continue
                lines.append(f"- {axis}: " + "; ".join(
                    f"{lv}: score {fmt(v['score'])}, survival "
                    f"{fmt(v['survival_med'])}, workers@4000 "
                    f"{fmt(v['workers_4000'])}, army_max {fmt(v['army_max'])}"
                    for lv, v in e[axis].items() if lv != "hi_minus_lo")
                    + f" | hi−lo: {e[axis]['hi_minus_lo']}")
            lines.append("")
    if out["selection_stageA"]:
        lines += ["## Stage A selection (score, then survival, workers@4000, army_max)",
                  "", "```json",
                  json.dumps(out["selection_stageA"], indent=1), "```", ""]
    lines += ["## Unverified matches (listed, never counted)", ""]
    if out["unverified"]:
        for u in out["unverified"]:
            lines.append(f"- {u['batch']} {u['match_id']} {u['label']} {u['outcome']}")
    else:
        lines.append("- none")
    lines.append("")
    DOCS_WIDE.mkdir(parents=True, exist_ok=True)
    (DOCS_WIDE / "wide2-results.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
