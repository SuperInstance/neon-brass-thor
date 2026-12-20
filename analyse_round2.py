#!/usr/bin/env python3
"""Round-2 analysis: standings, draw rates, A/B verdict, rejection rates.

Reads the batch manifests + traces on the Thor and prints every number
the round-2 report needs, computed from primary records (no league.py
standings code). Run on the Thor after round2.py finishes:

    python3 analyse_round2.py
"""
import json
import statistics
from pathlib import Path

BATCHES = Path.home() / "neon-brass-thor/system/results/batches"
RESULTS = Path.home() / "neon-brass-thor/system/results"

BRACKETS = {
    "round1-v1-6000": ["league-20261219-a", "playtest-20261219"],
    "round2-v2-league": ["league-20261219-b"],
    "round2-ab-v2": ["league-20261219-b-ab2-qwen-hard", "league-20261219-b-ab2-qwen-gemma",
                     "league-20261219-b-ab2-cap-hard", "league-20261219-b-ab2-cap-gemma"],
    "round2-v1-league": ["league-20261219-b-v1"],
    "round2-ab-v1": ["league-20261219-b-ab1-qwen-hard", "league-20261219-b-ab1-qwen-gemma",
                     "league-20261219-b-ab1-cap-hard", "league-20261219-b-ab1-cap-gemma"],
}


def load_batch(bname):
    mf = BATCHES / bname / "manifest.json"
    if not mf.exists():
        return []
    return json.loads(mf.read_text()).get("matches", [])


def trace_stats(matches):
    per = {}
    for m in matches:
        labels = m.get("labels") or []
        trace = (m.get("summary") or {}).get("trace")
        if not trace or not Path(trace).exists():
            continue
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
                p = d.get("player")
                if p is None or p >= len(labels):
                    continue
                r = per.setdefault(labels[p], {"lat": [], "to": 0, "dec": 0,
                                                "cmds": 0, "rej": 0, "kinds": {}})
                r["dec"] += 1
                if d.get("latency_ms") is not None:
                    r["lat"].append(d["latency_ms"])
                if d.get("timed_out"):
                    r["to"] += 1
                for res in d.get("results") or []:
                    r["cmds"] += 1
                    if isinstance(res, dict) and res.get("ok") is False:
                        r["rej"] += 1
                        k = res.get("error", "?")
                        r["kinds"][k] = r["kinds"].get(k, 0) + 1
    return per


def standings(matches):
    table = {}
    draws = played = 0
    decisive_ticks = []
    for m in matches:
        s = m.get("summary") or {}
        w = s.get("winner")
        if w is None:
            continue
        played += 1
        labels = m.get("labels") or []
        if w == 2:
            draws += 1
        else:
            decisive_ticks.append(s.get("ticks") or 0)
        for i, seat in enumerate(labels):
            r = table.setdefault(seat, {"played": 0, "wins": 0, "draws": 0, "losses": 0})
            r["played"] += 1
            if w == 2:
                r["draws"] += 1
            elif w == i:
                r["wins"] += 1
            else:
                r["losses"] += 1
    return table, played, draws, decisive_ticks


def main():
    report = {}
    for bracket, bnames in BRACKETS.items():
        matches = []
        for b in bnames:
            matches.extend(load_batch(b))
        if not matches:
            print(f"== {bracket}: no matches yet")
            continue
        table, played, draws, dticks = standings(matches)
        ts = trace_stats(matches)
        print(f"\n== {bracket}: {played} counted matches, draws {draws} "
              f"({draws/played:.1%}), median decisive ticks "
              f"{statistics.median(dticks) if dticks else None}")
        rows = []
        for seat, r in sorted(table.items(),
                              key=lambda kv: (-kv[1]["wins"], kv[1]["losses"], kv[0])):
            t = ts.get(seat, {})
            med = round(statistics.median(t["lat"]), 1) if t.get("lat") else None
            rr = round(t["rej"] / t["cmds"], 4) if t.get("cmds") else None
            rows.append({"seat": seat, **r, "median_latency_ms": med,
                         "timeouts": t.get("to"), "decisions": t.get("dec"),
                         "rejection_rate": rr, "reject_kinds": t.get("kinds")})
            print(f"  {seat:32s} {r['wins']}W-{r['draws']}D-{r['losses']}L "
                  f"median {med} ms timeouts {t.get('to')} "
                  f"rej {rr} kinds {t.get('kinds')}")
        report[bracket] = {"matches": played, "draws": draws,
                           "draw_rate": round(draws / played, 4) if played else None,
                           "standings": rows}
    # A/B head-to-head detail
    for tag in ["ab2", "ab1"]:
        print(f"\n== A/B {tag} head-to-head")
        for suffix in ["qwen-hard", "qwen-gemma", "cap-hard", "cap-gemma"]:
            bname = f"league-20261219-b-{tag}-{suffix}"
            ms = load_batch(bname)
            if not ms:
                continue
            for m in ms:
                s = m.get("summary") or {}
                labels = m.get("labels") or []
                w = s.get("winner")
                wname = "draw" if w == 2 else (labels[w] if w is not None and w < len(labels) else "?")
                print(f"  {m['match_id']:60s} winner {wname} ticks {s.get('ticks')}")
    (RESULTS / "round2-analysis.json").write_text(json.dumps(report, indent=1))
    print("\nwrote", RESULTS / "round2-analysis.json")


if __name__ == "__main__":
    main()
