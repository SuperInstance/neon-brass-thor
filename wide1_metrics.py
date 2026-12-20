#!/usr/bin/env python3
"""Wave 1 fleet-sweep metrics: per-seat table from wide1-* batch traces.

Reads results/batches/wide1-*/ (manifest + per-match trace JSONL +
<batch>-standings.json verify overlay written by wide1_runner.py).
Only replay-verified matches count toward W-D-L (unverified matches are
listed, never counted). Writes:
  results/wide1-standings.json   machine-readable per-seat metrics
  docs/wide/wide1-results.md     human table + falsifiable-question numbers

Metric definitions follow Wave 0 (mine_traces_wide0.py) so Wave 1 rows
are comparable with the census: rejection rate = rejected/commands from
trace results; valid-decision rate = decisions with >=1 accepted
command; workers@T = own worker count at last decision with tick <= T;
first-attack = first attack/attack_move command issued (any result).
Run on the Thor: python3 wide1_metrics.py
"""
import json, math, statistics, collections, sys
from pathlib import Path
from datetime import datetime, timezone

SYS = Path.home() / "neon-brass-thor/system"
BATCHES_DIR = SYS / "results/batches"
RESULTS = SYS / "results"
DOCS_WIDE = SYS / "docs/wide"


def pct(v, q):
    if not v:
        return None
    s = sorted(v)
    k = (len(s) - 1) * q
    f = math.floor(k)
    c = math.ceil(k)
    return s[int(k)] if f == c else s[f] * (c - k) + s[c] * (k - f)


def med(v):
    v = [x for x in v if x is not None]
    return round(statistics.median(v), 2) if v else None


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


def spearman(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None
    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx = ranks([p[0] for p in pairs])
    ry = ranks([p[1] for p in pairs])
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return round(num / den, 3) if den else None


def parse_match(trace_path):
    """Per-side metrics for one match trace. Returns (labels, winner, ticks, sides)."""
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
            p = r["player"]
            tick = r["tick"]
            s = sides.setdefault(p, {
                "lat": [], "decisions": 0, "valid_decisions": 0,
                "commands": 0, "rejected": 0, "timeouts": 0,
                "cost_ticks": 0, "worker_curve": [], "army_curve": [],
                "mix_curve": [], "first_attack_tick": None, "army_at_attack": None,
            })
            s["decisions"] += 1
            s["lat"].append(r.get("latency_ms", 0))
            s["cost_ticks"] += r.get("cost_ticks", 0) or 0
            if r.get("timed_out"):
                s["timeouts"] += 1
            obs = r.get("obs", {}) or {}
            uc = unit_counts(obs)
            army = sum(v for k, v in uc.items() if k != "worker")
            s["worker_curve"].append((tick, uc.get("worker", 0)))
            s["army_curve"].append((tick, army))
            tot = max(1, army)
            s["mix_curve"].append((tick, uc.get("tank", 0) / tot))
            any_ok = False
            for c, res in zip(r.get("commands", []), r.get("results", [])):
                s["commands"] += 1
                if res.get("ok", True):
                    any_ok = True
                else:
                    s["rejected"] += 1
                if c.get("tool") in ("attack", "attack_move") and s["first_attack_tick"] is None:
                    s["first_attack_tick"] = tick
                    s["army_at_attack"] = army
            if any_ok:
                s["valid_decisions"] += 1
    if not start or not end:
        return None
    labels = [side_label(c) for c in start.get("controllers", [])]
    winner = end.get("winner")
    ticks = end.get("ticks")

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
            "outcome": "D" if winner not in (0, 1) else ("W" if winner == p else "L"),
            "ticks": ticks,
            "decisions": s["decisions"],
            "valid_decisions": s["valid_decisions"],
            "commands": s["commands"],
            "rejected": s["rejected"],
            "timeouts": s["timeouts"],
            "cost_ticks": s["cost_ticks"],
            "lat": s["lat"],
            "workers_2000": at(s["worker_curve"], 2000),
            "workers_4000": at(s["worker_curve"], 4000),
            "workers_max": max([w for _, w in s["worker_curve"]], default=None),
            "army_max": max([a for _, a in s["army_curve"]], default=None),
            "first_attack_tick": s["first_attack_tick"],
            "army_at_attack": s["army_at_attack"],
            "tank_share_end": round(at(s["mix_curve"], 10 ** 9), 3) if at(s["mix_curve"], 10 ** 9) is not None else None,
        }
    return {"labels": labels, "winner": winner, "ticks": ticks, "sides": out,
            "final_hash_hex": end.get("final_hash_hex")}


def load_verify_map(batch_dir):
    """match_id -> verified bool, from the runner-written standings overlay."""
    sf = RESULTS / f"{batch_dir.name}-standings.json"
    vmap = {}
    verify = {"checked": 0, "passed": 0}
    if sf.exists():
        try:
            saved = json.loads(sf.read_text())
            verify = saved.get("verify") or verify
            for m in saved.get("recent_matches", []):
                if m.get("match_id") is not None:
                    vmap[m["match_id"]] = m.get("verified")
        except Exception:
            pass
    return vmap, verify


def aggregate(batch_dirs):
    seats = {}
    unverified = []
    for bdir in batch_dirs:
        mf = bdir / "manifest.json"
        if not mf.exists():
            continue
        manifest = json.loads(mf.read_text())
        vmap, verify = load_verify_map(bdir)
        for m in manifest.get("matches", []):
            summary = m.get("summary") or {}
            trace = summary.get("trace")
            match_id = summary.get("match_id") or m.get("match_id")
            if not trace or not Path(trace).exists():
                continue
            parsed = parse_match(trace)
            if not parsed:
                continue
            verified = vmap.get(match_id)
            # Identify the LLM seat side (the wide-* profile).
            seat_side = None
            for p, s in parsed["sides"].items():
                if s["label"].startswith("wide-"):
                    seat_side = s
                    break
            if seat_side is None:
                continue
            profile_label = seat_side["label"]
            # A seat seated via its think:false census retry runs its
            # -nothink profile; the seat identity is the base seat.
            seat = profile_label[:-len("-nothink")] if profile_label.endswith("-nothink") else profile_label
            rec = seats.setdefault(seat, {
                "seat": seat, "batch": bdir.name, "matches": [],
                "verify": verify, "lat_all": [], "profile": profile_label,
            })
            rec["verify"] = verify
            entry = {
                "match_id": match_id, "opponent": seat_side["opponent"],
                "outcome": seat_side["outcome"], "ticks": seat_side["ticks"],
                "verified": verified,
                "final_hash_hex": parsed["final_hash_hex"],
                "decisions": seat_side["decisions"],
                "workers_4000": seat_side["workers_4000"],
                "army_max": seat_side["army_max"],
                "first_attack_tick": seat_side["first_attack_tick"],
            }
            rec["matches"].append(entry)
            if verified is not True:
                unverified.append({"match_id": match_id, "seat": seat,
                                   "verified": verified, "batch": bdir.name})
                continue  # unverified matches never count
            rec["lat_all"].extend(seat_side["lat"])
            for k in ("decisions", "valid_decisions", "commands", "rejected",
                      "timeouts", "cost_ticks"):
                rec[k] = rec.get(k, 0) + seat_side[k]
            rec.setdefault("workers_4000_list", []).append(seat_side["workers_4000"])
            rec.setdefault("workers_2000_list", []).append(seat_side["workers_2000"])
            rec.setdefault("army_max_list", []).append(seat_side["army_max"])
            rec.setdefault("first_attack_list", []).append(seat_side["first_attack_tick"])
            rec.setdefault("tank_share_end_list", []).append(seat_side["tank_share_end"])
            rec["ticks_total"] = rec.get("ticks_total", 0) + (seat_side["ticks"] or 0)
            opp = seat_side["opponent"]
            bucket = rec.setdefault("vs", {}).setdefault(opp, {"W": 0, "D": 0, "L": 0})
            bucket[seat_side["outcome"]] += 1

    table = {}
    for seat, rec in seats.items():
        vs = rec.get("vs", {})
        played = sum(sum(b.values()) for b in vs.values())
        wins = sum(b["W"] for b in vs.values())
        draws = sum(b["D"] for b in vs.values())
        losses = sum(b["L"] for b in vs.values())
        score = round((wins + 0.5 * draws) / played, 4) if played else None
        lat = rec.get("lat_all", [])
        atk = [x for x in rec.get("first_attack_list", []) if x is not None]
        table[seat] = {
            "seat": seat, "batch": rec["batch"], "profile": rec.get("profile", seat),
            "played": played, "wins": wins, "draws": draws, "losses": losses,
            "score": score,
            "vs": {k: {"W": v["W"], "D": v["D"], "L": v["L"],
                       "score": round((v["W"] + 0.5 * v["D"]) / sum(v.values()), 4) if sum(v.values()) else None}
                   for k, v in sorted(vs.items())},
            "lat_med_ms": med(lat),
            "lat_p90_ms": round(pct(lat, 0.9), 1) if lat else None,
            "rej_rate": round(rec["rejected"] / rec["commands"], 4) if rec.get("commands") else None,
            "valid_decision_rate": round(rec["valid_decisions"] / rec["decisions"], 4) if rec.get("decisions") else None,
            "decisions_per_match": round(rec["decisions"] / played, 1) if played else None,
            "timeouts": rec.get("timeouts", 0),
            "cost_ticks_share": round(rec["cost_ticks"] / rec["ticks_total"], 4) if rec.get("ticks_total") else None,
            "workers_2000_med": med(rec.get("workers_2000_list", [])),
            "workers_4000_med": med(rec.get("workers_4000_list", [])),
            "army_max_med": med(rec.get("army_max_list", [])),
            "first_attack_tick_med": med(atk),
            "attacked_frac": round(len(atk) / played, 3) if played else None,
            "tank_share_end_med": med(rec.get("tank_share_end_list", [])),
            "verify": rec["verify"],
            "matches": rec["matches"],
        }
    return table, unverified


def census_exclusions():
    """Seats excluded from Wave 1 and why, from the census records."""
    excluded = {}
    for fname in ("census.json", "census-additions.json"):
        p = DOCS_WIDE / fname
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text())
        except Exception:
            continue
        for seat, row in data.items():
            if isinstance(row, dict) and row.get("seatable") is not True:
                excluded[seat] = {
                    "seatable": row.get("seatable"),
                    "basis": row.get("seatable_basis") or row.get("verdict") or "no verdict recorded",
                    "source": fname,
                }
    return excluded


def render_md(table, unverified, excluded, corr):
    lines = []
    lines.append("# Wave 1 — fleet model sweep results")
    lines.append("")
    lines.append("Design: every seatable model vs `scripted:hard` + `scripted:normal`, "
                 "v2@12000, seeds 1–3, both faction orders (12 matches/seat), "
                 "wide-balanced strategy text, serving pinned per census. "
                 "Only replay-verified matches count. Updated per seat block by "
                 "`wide1_metrics.py`.")
    lines.append("")
    lines.append("| Seat | vs hard W-D-L | vs normal W-D-L | Score | Lat med/p90 ms | Rej | Valid-dec | Dec/match | Workers@4000 | Army max | First atk | Verify |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    def wdl(row, opp):
        b = row["vs"].get(opp)
        return f"{b['W']}-{b['D']}-{b['L']}" if b else "—"
    for seat in sorted(table, key=lambda s: (-(table[s]["score"] or 0), s)):
        r = table[seat]
        lines.append(
            f"| {seat} | {wdl(r, 'scripted:hard')} | {wdl(r, 'scripted:normal')} | "
            f"{r['score']} | {r['lat_med_ms']} / {r['lat_p90_ms']} | {r['rej_rate']} | "
            f"{r['valid_decision_rate']} | {r['decisions_per_match']} | {r['workers_4000_med']} | "
            f"{r['army_max_med']} | {r['first_attack_tick_med']} | "
            f"{r['verify'].get('passed')}/{r['verify'].get('checked')} |")
    lines.append("")
    lines.append("## Falsifiable-question numbers")
    lines.append("")
    lines.append(f"- Spearman(latency median, score) across seats: **{corr['lat_vs_score']}**")
    lines.append(f"- Spearman(valid-decision rate, score): **{corr['valid_vs_score']}**")
    lines.append(f"- Spearman(rejection rate, score): **{corr['rej_vs_score']}**")
    lines.append(f"- Spearman(workers@4000, score): **{corr['workers_vs_score']}**")
    lines.append("")
    lines.append("## Excluded / pending seats")
    lines.append("")
    if excluded:
        for seat, e in sorted(excluded.items()):
            lines.append(f"- **{seat}**: seatable={e['seatable']} — {e['basis']} ({e['source']})")
    else:
        lines.append("- none recorded")
    lines.append("")
    lines.append("## Unverified matches (listed, never counted)")
    lines.append("")
    if unverified:
        for u in unverified:
            lines.append(f"- {u['match_id']} ({u['seat']}, {u['batch']}): verified={u['verified']}")
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def main():
    wanted = sys.argv[1:]
    if wanted:
        batch_dirs = [BATCHES_DIR / w for w in wanted]
    else:
        batch_dirs = sorted(p for p in BATCHES_DIR.glob("wide1-*") if p.is_dir())
    table, unverified = aggregate(batch_dirs)
    excluded = census_exclusions()
    seats_sorted = sorted(table)
    corr = {
        "lat_vs_score": spearman([table[s]["lat_med_ms"] for s in seats_sorted],
                                 [table[s]["score"] for s in seats_sorted]),
        "valid_vs_score": spearman([table[s]["valid_decision_rate"] for s in seats_sorted],
                                   [table[s]["score"] for s in seats_sorted]),
        "rej_vs_score": spearman([table[s]["rej_rate"] for s in seats_sorted],
                                 [table[s]["score"] for s in seats_sorted]),
        "workers_vs_score": spearman([table[s]["workers_4000_med"] for s in seats_sorted],
                                     [table[s]["score"] for s in seats_sorted]),
        "n_seats": len(seats_sorted),
    }
    out = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "batches": [b.name for b in batch_dirs],
        "seats": table,
        "correlations": corr,
        "unverified_matches": unverified,
        "excluded_seats": excluded,
    }
    (RESULTS / "wide1-standings.json").write_text(json.dumps(out, indent=1))
    DOCS_WIDE.mkdir(parents=True, exist_ok=True)
    (DOCS_WIDE / "wide1-results.md").write_text(render_md(table, unverified, excluded, corr))
    print(f"wide1 metrics: {len(table)} seats, {len(unverified)} unverified, "
          f"corr lat={corr['lat_vs_score']} valid={corr['valid_vs_score']}")
    for s in seats_sorted:
        r = table[s]
        print(f"  {s}: score={r['score']} W{r['wins']}-D{r['draws']}-L{r['losses']} "
              f"lat={r['lat_med_ms']} rej={r['rej_rate']} valid={r['valid_decision_rate']}")


if __name__ == "__main__":
    main()
