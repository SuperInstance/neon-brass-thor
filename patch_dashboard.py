#!/usr/bin/env python3
"""Patch league.py do_dashboard to emit per-round tables with median latency.

Applied by the round-2 lane (2026-12-19). Idempotent: refuses to patch twice.
"""
import pathlib

p = pathlib.Path.home() / "neon-brass-thor/system/league.py"
src = p.read_text()
if "ROUND_DEFS" in src:
    print("already patched")
    raise SystemExit(0)

helper = '''
ROUND_DEFS = [
    {"name": "Round 1 — v1, 6,000-tick league (2026-12-18/19)",
     "batches": ["league-20261219-a", "playtest-20261219"]},
    {"name": "Round 2 — v2 Depth headline league, 12,000 ticks",
     "batches": ["league-20261219-b"]},
    {"name": "Round 2 — think-cap A/B on v2 (qwen, max_think_ms 2000 vs 20000)",
     "batches": ["league-20261219-b-ab2-qwen-hard", "league-20261219-b-ab2-qwen-gemma",
                 "league-20261219-b-ab2-cap-hard", "league-20261219-b-ab2-cap-gemma"]},
    {"name": "Round 2 — v1 long-budget league, 15,000 ticks",
     "batches": ["league-20261219-b-v1"]},
    {"name": "Round 2 — think-cap A/B on v1",
     "batches": ["league-20261219-b-ab1-qwen-hard", "league-20261219-b-ab1-qwen-gemma",
                 "league-20261219-b-ab1-cap-hard", "league-20261219-b-ab1-cap-gemma"]},
]


def _median_latencies(batch_dir):
    """Per-seat median decision latency (ms) from trace decision records."""
    import statistics as _st
    mf = batch_dir / "manifest.json"
    if not mf.exists():
        return {}
    try:
        manifest = json.loads(mf.read_text())
    except Exception:
        return {}
    per_seat = {}
    for m in manifest.get("matches", []):
        labels = m.get("labels") or []
        trace = (m.get("summary") or {}).get("trace")
        if not trace or not Path(trace).exists():
            continue
        try:
            with open(trace) as f:
                for line in f:
                    if '"decision"' not in line:
                        continue
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    if d.get("type") != "decision":
                        continue
                    pl = d.get("player")
                    if pl is None or pl >= len(labels):
                        continue
                    if d.get("latency_ms") is not None:
                        per_seat.setdefault(labels[pl], []).append(d["latency_ms"])
        except Exception:
            continue
    return {seat: round(_st.median(v), 1) for seat, v in per_seat.items() if v}


def _merge_rows(rows_list):
    merged = {}
    for rows in rows_list:
        for row in rows:
            cur = merged.setdefault(row["seat"], {
                "seat": row["seat"], "played": 0, "wins": 0, "losses": 0,
                "draws": 0, "timeouts": 0, "errors": 0, "commands": 0,
                "decisions": 0, "_lat": 0.0, "_lat_n": 0, "_ticks": 0})
            for k in ("played", "wins", "losses", "draws", "timeouts",
                      "errors", "commands", "decisions"):
                cur[k] += row.get(k, 0)
            if row.get("avg_latency_ms") is not None:
                cur["_lat"] += row["avg_latency_ms"] * row["played"]
                cur["_lat_n"] += row["played"]
            if row.get("avg_ticks"):
                cur["_ticks"] += row["avg_ticks"] * row["played"]
    table = []
    for cur in merged.values():
        cur["avg_latency_ms"] = round(cur.pop("_lat") / cur["_lat_n"], 1) if cur["_lat_n"] else None
        cur.pop("_lat_n")
        cur["avg_ticks"] = round(cur.pop("_ticks") / cur["played"]) if cur["played"] else None
        cur["win_rate"] = round(cur["wins"] / cur["played"], 3) if cur["played"] else None
        table.append(cur)
    table.sort(key=lambda r: (-(r["win_rate"] or 0), -r["wins"], r["seat"]))
    return table


def _rounds():
    rounds = []
    for rd in ROUND_DEFS:
        rows_list, medians, matches, draws = [], {}, 0, 0
        present = []
        for bname in rd["batches"]:
            bdir = RESULTS / "batches" / bname
            if not bdir.exists():
                continue
            present.append(bname)
            agg = parse_batch(bdir)
            rows_list.append(agg["standings"])
            medians.update(_median_latencies(bdir))
            for m in agg["recent_matches"]:
                if m.get("winner") is not None:
                    matches += 1
                    if m["winner"] == 2:
                        draws += 1
        if not present:
            continue
        table = _merge_rows(rows_list)
        for row in table:
            row["median_latency_ms"] = medians.get(row["seat"])
        rounds.append({"name": rd["name"], "batches": present,
                       "standings": table, "matches": matches,
                       "draws": draws,
                       "draw_rate": round(draws / matches, 3) if matches else None})
    return rounds

'''

anchor = "def do_dashboard():"
assert anchor in src
src = src.replace(anchor, helper + "\n" + anchor, 1)

old_tail = '''    data["drills"] = load_drills()'''
new_tail = '''    data["rounds"] = _rounds()
    data["drills"] = load_drills()'''
assert old_tail in src
src = src.replace(old_tail, new_tail, 1)

p.write_text(src)
print("patched league.py")
