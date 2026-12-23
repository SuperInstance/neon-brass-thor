#!/usr/bin/env python3
"""Wave 3 think-cap Pareto metrics (neon-brass-wide lane).

Reads results/batches/wide3*/ (manifest + traces + <batch>-standings.json
verify overlay written by wide3_runner.py). Only replay-verified matches
count. Writes:
  results/wide3-standings.json   per-cell metrics, cap-binding, knee
                                 analysis, best-cell selection
  docs/wide/wide3-results.md     human tables (updated as cells land)

Cells: caps {500,1000,2000,4000,20000=uncapped} x {qwen35, gemma v2g
think:true, llama32}, wide-balanced, v2@12000, scripted:normal primary
(seeds 1-3, both sides = 6/cell); best cell per model vs scripted:easy;
overall best vs scripted:hard. max_think_ms is a decision wall-time
abort (timeout = no commands, latency = cap), not a thinking truncator;
achieved latency + timeout rate per cell are therefore headline metrics.
Knee (pre-registered): smallest cap keeping >=90% of uncapped score at
>=40% median-latency cut; survival variant reported alongside because
score may be identically zero (Wave 1/2 precedent).
Run on the Thor: python3 wide3_metrics.py
"""
import json, math, statistics, collections, re
from pathlib import Path
from datetime import datetime, timezone

SYS = Path.home() / "neon-brass-thor/system"
BATCHES_DIR = SYS / "results/batches"
RESULTS = SYS / "results"
DOCS_WIDE = SYS / "docs/wide"

CELL_RE = re.compile(r"wide3-(qwen35|gemma|llama32)-cap(\d+|uncapped)$")
MODELS = ("qwen35", "gemma", "llama32")
CAPS = (500, 1000, 2000, 4000, 20000)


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
                "cost_ticks": 0, "thinking_chars": [], "worker_curve": [], "army_curve": [],
                "mix_curve": [], "first_attack_tick": None,
                "army_at_attack": None})
            s["decisions"] += 1
            s["lat"].append(r.get("latency_ms", 0))
            s["cost_ticks"] += r.get("cost_ticks", 0) or 0
            s["thinking_chars"].append(len(r.get("thinking") or ""))
            raw = r.get("raw") or {}
            if r.get("timed_out") or raw.get("timed_out") \
                    or raw.get("error") == "timeout":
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
            "thinking_chars_med": med(s["thinking_chars"]),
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
    for bdir in sorted(BATCHES_DIR.glob("wide3*")):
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
                if not side["label"].startswith("wide3-"):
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
        "timeout_rate": round(sum(r["timeouts"] for r in rows) / dec, 4)
                        if dec else None,
        "cost_ticks_share": round(
            sum(r["cost_ticks"] for r in rows)
            / max(1, sum(r["ticks"] or 0 for r in rows)), 4),
        "thinking_chars_med": med([r.get("thinking_chars_med")
                                   for r in rows]),
    }


def cell_key(meta, label):
    m = CELL_RE.match(label or "")
    if m:
        cap = 20000 if m.group(2) == "uncapped" else int(m.group(2))
        return {"model": m.group(1), "cap_ms": cap}
    return {"model": meta.get("model"), "cap_ms": meta.get("cap_ms")}


def rank_key(v):
    a = v["agg"]
    return (a["score"] or 0, a["survival_med"] or 0,
            a["workers_4000"] or 0, a["army_max"] or 0)


def selection(cells):
    """Best Stage-A (vs normal) cell per model + overall best.
    Rank: score, survival_med, workers@4000, army_max (Wave 2 rule)."""
    sel = {}
    stage_a = {k: v for k, v in cells.items()
               if v["meta"].get("stage") == "A" and v["agg"]["played"] >= 6}
    for model in MODELS:
        sub = {k: v for k, v in stage_a.items()
               if v["key"]["model"] == model}
        if len(sub) == len(CAPS):
            ordered = sorted(sub.items(), key=lambda kv: rank_key(kv[1]))
            sel[model] = {"best": ordered[-1][0],
                          "ranking": [k for k, _ in ordered]}
    if len(stage_a) == len(MODELS) * len(CAPS):
        ordered = sorted(stage_a.items(), key=lambda kv: rank_key(kv[1]))
        sel["overall"] = {"best": ordered[-1][0]}
    return sel


def knee_analysis(cells):
    """Pre-registered knee per model: smallest cap with score >= 90% of
    uncapped score AND median latency <= 60% of uncapped median.
    Degenerate when uncapped score is 0 (any cap trivially keeps 90%);
    survival variant (>=90% uncapped survival) reported alongside."""
    out = {}
    stage_a = [v for v in cells.values()
               if v["meta"].get("stage") == "A" and v["agg"]["played"] >= 6]
    for model in MODELS:
        sub = {v["key"]["cap_ms"]: v for v in stage_a
               if v["key"]["model"] == model}
        if 20000 not in sub:
            continue
        unc = sub[20000]["agg"]
        rows = {}
        for cap in CAPS:
            if cap not in sub:
                continue
            a = sub[cap]["agg"]
            rows[str(cap)] = {
                "score": a["score"], "survival_med": a["survival_med"],
                "lat_med_ms": a["lat_med_ms"],
                "lat_cut_frac": (round(1 - a["lat_med_ms"] / unc["lat_med_ms"], 3)
                                 if a["lat_med_ms"] and unc["lat_med_ms"]
                                 else None),
                "score_frac_of_uncapped": (
                    round(a["score"] / unc["score"], 3)
                    if unc["score"] else None),
                "survival_frac_of_uncapped": (
                    round(a["survival_med"] / unc["survival_med"], 3)
                    if a["survival_med"] and unc["survival_med"] else None),
                "timeout_rate": a["timeout_rate"],
            }
        def find(metric_frac):
            for cap in CAPS[:-1]:
                r = rows.get(str(cap))
                if not r:
                    continue
                frac = r[metric_frac]
                if frac is None:
                    frac = 1.0  # uncapped score 0: degenerate, flagged
                if frac >= 0.9 and (r["lat_cut_frac"] or 0) >= 0.4:
                    return cap
            return None
        out[model] = {
            "uncapped_score": unc["score"],
            "uncapped_survival_med": unc["survival_med"],
            "uncapped_lat_med_ms": unc["lat_med_ms"],
            "score_degenerate": not unc["score"],
            "knee_cap_score": find("score_frac_of_uncapped"),
            "knee_cap_survival": find("survival_frac_of_uncapped"),
            "by_cap": rows,
        }
    return out


def main():
    batches, unverified = collect()
    cells = {}
    for bname, b in batches.items():
        if not b["rows"]:
            continue
        label = b["rows"][0]["label"]
        key = cell_key(b["meta"], label)
        agg = agg_cell(b["rows"])
        cells[bname] = {"profile": label, "meta": b["meta"], "key": key,
                        "verify": b["verify"], "agg": agg,
                        "matches": [{k: r[k] for k in
                                     ("match_id", "outcome", "ticks",
                                      "workers_2000", "workers_4000",
                                      "army_max", "first_attack_tick",
                                      "army_at_attack", "tank_share_end",
                                      "decisions", "timeouts",
                                      "final_hash_hex")}
                                    for r in b["rows"]]}
    out = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "cells": cells, "selection_stageA": selection(cells),
           "knee": knee_analysis(cells), "unverified": unverified}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "wide3-standings.json").write_text(json.dumps(out, indent=1))
    write_md(out)
    print(f"cells={len(cells)} unverified={len(unverified)} "
          f"selection={out['selection_stageA']} knee="
          f"{ {m: (k['knee_cap_score'], k['knee_cap_survival']) for m, k in out['knee'].items()} }")


def fmt(v):
    return "—" if v is None else str(v)


def write_md(out):
    cells = out["cells"]
    lines = [
        "# Wave 3 — think-cap Pareto results",
        "",
        "Design: caps 500/1000/2000/4000/uncapped (20000 ms) × "
        "wide-qwen35, wide-gemma v2g think:true, wide-llama32; "
        "wide-balanced text, v2@12000, scripted:normal primary "
        "(seeds 1–3, both sides, 6 matches/cell, 90 matches); best cell "
        "per model vs scripted:easy (18); overall best vs scripted:hard "
        "(6). Only replay-verified matches count. Updated per cell by "
        "wide3_metrics.py; deviations from the matrix are recorded in "
        "docs/wide-experiments.md §5.1. max_think_ms aborts the whole "
        "decision call (timeout = no commands, latency = cap); it does "
        "not truncate thinking. Achieved latency and timeout rate are "
        "therefore reported per cell, not just the requested cap.",
        "",
    ]
    for stage, title in (("A", "Stage A — cap grid vs scripted:normal"),
                         ("B", "Stage B — best cell per model vs scripted:easy"),
                         ("C", "Stage C — overall best vs scripted:hard")):
        sub = {k: v for k, v in cells.items()
               if v["meta"].get("stage") == stage}
        if not sub:
            continue
        lines += [f"## {title}", ""]
        for model in MODELS:
            msub = sorted((v for v in sub.values()
                           if v["key"]["model"] == model),
                          key=lambda v: v["key"]["cap_ms"] or 0)
            if not msub:
                continue
            lines += [f"### {model}", "",
                      "| Cap ms | Opp | W-D-L | Score | Survival med | "
                      "Lat med/p90 ms | Timeout rate | Dec/m | "
                      "Workers@4000 | Army max | Rej | Valid-dec | "
                      "cost_ticks share | Think chars med | Verify |",
                      "| --- | --- | --- | --- | --- | --- | --- | --- | "
                      "--- | --- | --- | --- | --- | --- | --- |"]
            for v in msub:
                a = v["agg"]
                lines.append(
                    f"| {fmt(v['key']['cap_ms'])} | "
                    f"{v['meta'].get('opponent','?')} | "
                    f"{a['w']}-{a['d']}-{a['l']} | {fmt(a['score'])} | "
                    f"{fmt(a['survival_med'])} | "
                    f"{fmt(a['lat_med_ms'])}/{fmt(a['lat_p90_ms'])} | "
                    f"{fmt(a['timeout_rate'])} ({a['timeouts']}) | "
                    f"{fmt(a['decisions_per_match'])} | "
                    f"{fmt(a['workers_4000'])} | {fmt(a['army_max'])} | "
                    f"{fmt(a['rejection_rate'])} | "
                    f"{fmt(a['valid_decision_rate'])} | "
                    f"{fmt(a['cost_ticks_share'])} | "
                    f"{fmt(a['thinking_chars_med'])} | "
                    f"{v['verify'].get('passed')}/{v['verify'].get('checked')} |")
            lines.append("")
    if out["knee"]:
        lines += ["## Knee analysis (pre-registered: ≥90% of uncapped "
                  "score at ≥40% median-latency cut)", "",
                  "```json", json.dumps(out["knee"], indent=1), "```", ""]
    if out["selection_stageA"]:
        lines += ["## Stage A selection (score, then survival, "
                  "workers@4000, army_max)", "", "```json",
                  json.dumps(out["selection_stageA"], indent=1), "```", ""]
    lines += ["## Unverified matches (listed, never counted)", ""]
    if out["unverified"]:
        for u in out["unverified"]:
            lines.append(f"- {u['batch']} {u['match_id']} {u['label']} {u['outcome']}")
    else:
        lines.append("- none")
    lines.append("")
    DOCS_WIDE.mkdir(parents=True, exist_ok=True)
    (DOCS_WIDE / "wide3-results.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
