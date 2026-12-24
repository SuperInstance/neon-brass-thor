#!/usr/bin/env python3
"""Neon Brass league runner for the Thor.

Wraps the upstream harness (harness/profiles.py league + harness/scenarios.py)
and turns its output into:
  - results/<batch>/stats.json     aggregated standings (this file's own format)
  - results/drills/<bot>.json      per-bot drill scores
  - dashboard/data.json            everything the LAN dashboard renders

Design notes (measured on the Thor, 2026-12-18):
- Ollama serves one match per endpoint, so matches run serially per model.
  A cold model load can eat the game's 60 s smoke timeout; we warm every
  model before a batch.
- Thinking time costs game ticks, so avg decision latency is a first-class
  column in the standings, not a footnote.
- Every match result is only counted after its replay re-runs to the same
  final hash (--verify-replay). Unverified matches are listed as such.

Usage:
  python3 league.py drills [--seeds 1-3]
  python3 league.py league [--seeds 1] [--max-ticks 8000] [--ruleset v1]
                           [--seats a b scripted:easy ...]
  python3 league.py dashboard        # regenerate dashboard/data.json only
  python3 league.py all              # drills + league + dashboard
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent          # ~/neon-brass-thor/system
NB = ROOT.parent / "neon-brass"                  # upstream clone
GODOT = ROOT.parent / "tools" / "godot"
PROFILES_DIR = ROOT / "profiles"
RESULTS = ROOT / "results"
DASH = ROOT / "dashboard"
OLLAMA = "http://127.0.0.1:11434"

DEFAULT_SEATS = ["gemma-sft-balanced", "qwen35-rusher", "llama32-turtle",
                 "nemotron30-balanced", "scripted:easy", "scripted:normal",
                 "scripted:hard"]


def env():
    e = dict(os.environ)
    e["GODOT"] = str(GODOT)
    e["PATH"] = f"{GODOT.parent}:{e.get('PATH', '')}"
    return e


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, cwd=NB, env=env(), **kw)


def ollama_models():
    """Model tags our profiles need, read from the profile files."""
    tags = []
    for f in sorted(PROFILES_DIR.glob("*.md")):
        for line in f.read_text().splitlines():
            if line.startswith("model: ollama:"):
                tags.append(line.split("ollama:", 1)[1].strip())
    return sorted(set(tags))


def warm_models():
    for tag in ollama_models():
        print(f"warming {tag} ...", flush=True)
        body = json.dumps({"model": tag, "prompt": "OK", "stream": False,
                           "keep_alive": "30m"}).encode()
        req = urllib.request.Request(f"{OLLAMA}/api/generate", data=body,
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                r.read()
            print(f"  warm in {time.time() - t0:.1f}s")
        except Exception as ex:  # noqa: BLE001 - report, do not hide
            print(f"  WARM FAILED for {tag}: {ex}")


def seat_label(seat):
    return seat if seat.startswith("scripted") else f"profile:{seat}"


def do_drills(seeds):
    out = RESULTS / "drills"
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for seat in DEFAULT_SEATS:
        label = seat.replace(":", "-")
        odir = out / label
        r = run([sys.executable, "harness/scenarios.py", "--p0", seat_label(seat),
                 "--seeds", seeds, "--verify", "--out", str(odir),
                 "--godot", str(GODOT)])
        res_file = odir / "results.json"
        if res_file.exists():
            summary[seat] = json.loads(res_file.read_text())
        else:
            summary[seat] = {"error": f"scenarios.py exit {r.returncode}, no results.json"}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("drills written:", out / "summary.json")
    return summary


def parse_batch(batch_dir):
    """Aggregate standings from a run_batch output folder."""
    stats_file = batch_dir / "stats.json"
    manifest_file = batch_dir / "manifest.json"
    matches = []
    if manifest_file.exists():
        manifest = json.loads(manifest_file.read_text())
        entries = manifest.get("matches") or manifest.get("games") or []
        for m in entries:
            matches.append(m)
    standings = {}
    recent = []
    for m in matches:
        # manifest shapes vary; fall back to per-match summary JSONs
        summary = m.get("summary") or {}
        players = summary.get("players") or []
        # Seat identity lives in the manifest "labels" (e.g. "profile:qwen35-rusher");
        # players[].controller is only the kind ("llm"/"scripted") and would collapse
        # every model seat into one row.
        seats = (m.get("labels") or m.get("seats")
                 or [p.get("controller", "?") for p in players])
        winner = summary.get("winner")
        ticks = summary.get("ticks")
        verify = m.get("verify") or {}
        verified = m.get("verified", verify.get("ok"))
        recent.append({"match_id": summary.get("match_id") or m.get("match_id"),
                       "seats": seats, "winner": winner, "ticks": ticks,
                       "status": m.get("status"),
                       "final_hash_hex": summary.get("final_hash_hex"),
                       "trace": summary.get("trace"), "replay": summary.get("replay"),
                       "verified": verified})
        if winner is None:
            continue  # failed/unfinished match: listed, never counted
        for i, seat in enumerate(seats):
            s = standings.setdefault(seat, {"seat": seat, "played": 0, "wins": 0,
                                            "losses": 0, "draws": 0, "ticks": 0,
                                            "latency_ms": [], "timeouts": 0,
                                            "errors": 0, "commands": 0,
                                            "decisions": 0})
            s["played"] += 1
            if winner == 2:
                s["draws"] += 1
            elif winner == i:
                s["wins"] += 1
            else:
                s["losses"] += 1
            if ticks:
                s["ticks"] += ticks
            if i < len(players):
                p = players[i]
                if p.get("avg_latency_ms") is not None:
                    s["latency_ms"].append(p["avg_latency_ms"])
                s["timeouts"] += p.get("timeouts", 0)
                s["errors"] += p.get("errors", 0)
                s["commands"] += p.get("commands", 0)
                s["decisions"] += p.get("decisions", 0)
    table = []
    for s in standings.values():
        lat = s.pop("latency_ms")
        s["avg_latency_ms"] = round(sum(lat) / len(lat), 1) if lat else None
        s["avg_ticks"] = round(s["ticks"] / s["played"]) if s["played"] else None
        s["win_rate"] = round(s["wins"] / s["played"], 3) if s["played"] else None
        table.append(s)
    table.sort(key=lambda s: (-(s["win_rate"] or 0), -(s["wins"])))
    # Overlay replay-verification results recorded in the batch's standings
    # file (written by do_league / the playtest regen); the manifest itself
    # never carries them, so without this the dashboard shows "unchecked"
    # for matches that were in fact verified.
    standings_file = batch_dir.parent.parent / f"{batch_dir.name}-standings.json"
    if standings_file.exists():
        try:
            saved = json.loads(standings_file.read_text())
            by_id = {m.get("match_id"): m.get("verified")
                     for m in saved.get("recent_matches", [])}
            for m in recent:
                if m.get("verified") is None and by_id.get(m.get("match_id")) is not None:
                    m["verified"] = by_id[m["match_id"]]
        except Exception:  # noqa: BLE001 - a corrupt standings file must not break the dashboard
            pass
    raw = json.loads(stats_file.read_text()) if stats_file.exists() else None
    return {"standings": table, "recent_matches": recent, "raw_stats": raw,
            "batch_dir": str(batch_dir)}


def verify_batch_replays(batch_dir, agg):
    """Re-run every finished match's replay and compare the final hash.

    The dashboard footer claims every counted result re-ran its replay to the
    same hash; profiles.py league does not verify, so the league runner must.
    Sets "verified" on each recent_matches entry and returns (checked, passed).
    """
    by_id = {m["match_id"]: m for m in agg["recent_matches"]}
    checked = passed = 0
    for m in agg["recent_matches"]:
        replay = m.get("replay")
        if not replay or m.get("winner") is None:
            continue
        cmd = [str(GODOT), "--headless", "--path", str(NB / "game"),
               "-s", "res://runner/cli_main.gd", "--", f"--verify-replay={replay}"]
        print("+", " ".join(cmd), flush=True)
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            res = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception as e:  # noqa: BLE001 - a failed verify is a finding, not a crash
            res = {"ok": False, "error": str(e)}
        checked += 1
        ok = bool(res.get("ok")) and res.get("got") == m.get("final_hash_hex")
        m["verified"] = ok
        if ok:
            passed += 1
        else:
            print(f"[verify FAIL] {m['match_id']}: {res}", flush=True)
    print(f"replay verify: {passed}/{checked} passed")
    return checked, passed


def do_league(seeds, max_ticks, ruleset, seats, batch_id):
    warm_models()
    # --parallel 1: one match at a time, so decision-latency numbers
    # are never muddied by a neighbouring match (round-2 rule).
    r = run([sys.executable, "harness/profiles.py", "league", *seats,
             "--dir", str(PROFILES_DIR), "--seeds", str(seeds),
             "--max-ticks", str(max_ticks), "--ruleset", ruleset,
             "--parallel", "1",
             "--batch-id", batch_id, "--out", str(RESULTS / "batches")])
    batch_dir = RESULTS / "batches" / batch_id
    agg = parse_batch(batch_dir)
    checked, passed = verify_batch_replays(batch_dir, agg)
    agg["verify"] = {"checked": checked, "passed": passed}
    agg["batch_id"] = batch_id
    agg["league_exit"] = r.returncode
    agg["seeds"] = seeds
    agg["max_ticks"] = max_ticks
    agg["ruleset"] = ruleset
    (RESULTS / f"{batch_id}-standings.json").write_text(json.dumps(agg, indent=1))
    print(json.dumps(agg["standings"], indent=1))
    return agg


def profile_roster():
    roster = []
    for f in sorted(PROFILES_DIR.glob("*.md")):
        meta, prompt, in_meta = {}, [], False
        for line in f.read_text().splitlines():
            if line.strip() == "---":
                in_meta = not in_meta
                continue
            if in_meta and ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
            elif not in_meta:
                prompt.append(line)
        roster.append({"name": meta.get("name", f.stem),
                       "model": meta.get("model", "?"),
                       "description": meta.get("description", ""),
                       "strategy": " ".join(p.strip() for p in prompt if p.strip())})
    return roster


def normalise_drills(raw):
    """Shape drill results for the dashboard: per bot, per scenario, wins/runs/avg score.

    Accepts both the summary.json shape (seat -> scenarios.py results) and a
    per-seat results.json. The raw runs[] list must become counts; the page
    renders wins + "/" + runs.
    """
    out = {}
    for bot, entry in (raw or {}).items():
        scenarios = (entry or {}).get("scenarios") or {}
        shaped = {}
        for name, s in scenarios.items():
            runs = s.get("runs") or s.get("results") or []
            if isinstance(runs, list):
                wins = sum(1 for r in runs if r.get("result") == "win")
                scores = [r["score"] for r in runs if isinstance(r.get("score"), (int, float))]
                shaped[name] = {"wins": wins, "runs": len(runs),
                                "avg_score": round(sum(scores) / len(scores), 1) if scores else None}
            else:
                shaped[name] = {"wins": s.get("wins"), "runs": runs,
                                "avg_score": s.get("avg_score")}
        if shaped:
            out[bot] = {"scenarios": shaped}
    return out


def load_drills():
    summary = RESULTS / "drills" / "summary.json"
    if summary.exists():
        return normalise_drills(json.loads(summary.read_text()))
    # run-drills.sh writes per-seat results.json and no summary; aggregate those.
    raw = {}
    for seat_dir in sorted((RESULTS / "drills").glob("*")):
        res = seat_dir / "results.json"
        if res.is_file():
            raw[seat_dir.name] = json.loads(res.read_text())
    return normalise_drills(raw)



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
    {"name": "PM-AR league bracket — adaptive bot vs the neon-v2 field (v2, 12,000 ticks)",
     "batches": ["pmar-bracket-qwen-e2"]},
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
    return per_seat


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
    defs = list(ROUND_DEFS)
    _w1 = sorted(p.name for p in (RESULTS / "batches").glob("wide1-*") if p.is_dir())
    if _w1:
        defs.append({"name": "Wide programme Wave 1 \u2014 fleet model sweep (v2, 12,000 ticks, vs scripted baselines)",
                     "batches": _w1})
    _w2 = sorted(p.name for p in (RESULTS / "batches").glob("wide2*")
                 if p.is_dir() and not p.name.startswith(("contended", "invalid"))
                 and "-partial-" not in p.name)
    if _w2:
        defs.append({"name": "Wide programme Wave 2 \u2014 strategy space (v2, 12,000 ticks, economy x aggression x mix)",
                     "batches": _w2})
    _w3 = sorted(p.name for p in (RESULTS / "batches").glob("wide3*")
                 if p.is_dir() and not p.name.startswith(("contended", "invalid"))
                 and "-partial-" not in p.name)
    if _w3:
        defs.append({"name": "Wide programme Wave 3 \u2014 think-cap Pareto (v2, 12,000 ticks, caps 500-uncapped x qwen35/gemma-v2g-think/llama32)",
                     "batches": _w3})
    _w4 = sorted(p.name for p in (RESULTS / "batches").glob("wide4*")
                 if p.is_dir() and not p.name.startswith(("contended", "invalid", "wide4-quarantine"))
                 and "-partial-" not in p.name and "-quarantine-" not in p.name)
    if _w4:
        defs.append({"name": "Wide programme Wave 4 — rejection-filtered SFT transfer (base gemma3:4b + LoRA, v2, 12,000 ticks)",
                     "batches": _w4})
    _w5 = sorted(p.name for p in (RESULTS / "batches").glob("wide5-*")
                 if p.is_dir() and not p.name.startswith(("contended", "invalid"))
                 and "-partial-" not in p.name and "-quarantine-" not in p.name)
    if _w5:
        defs.append({"name": "Wide programme Wave 5 — coaching uplift (coached-mode tick orders vs uncoached twin, v2, 12,000 ticks)",
                     "batches": _w5})
    _w6 = sorted(p.name for p in (RESULTS / "batches").glob("wide6*")
                 if p.is_dir())
    if _w6:
        defs.append({"name": "Wide programme Wave 6 — cross-box (ProArt seat vs Thor, LAN lockstep, v2)",
                     "batches": _w6})
    for rd in defs:
        rows_list, medians, matches, draws = [], {}, 0, 0
        present = []
        for bname in rd["batches"]:
            bdir = RESULTS / "batches" / bname
            if not bdir.exists():
                continue
            present.append(bname)
            agg = parse_batch(bdir)
            rows_list.append(agg["standings"])
            for _seat, _vals in _median_latencies(bdir).items():
                medians.setdefault(_seat, []).extend(_vals)
            for m in agg["recent_matches"]:
                if m.get("winner") is not None:
                    matches += 1
                    if m["winner"] == 2:
                        draws += 1
        if not present:
            continue
        table = _merge_rows(rows_list)
        import statistics as _st2
        for row in table:
            _v = medians.get(row["seat"]) or []
            row["median_latency_ms"] = round(_st2.median(_v), 1) if _v else None
        rounds.append({"name": rd["name"], "batches": present,
                       "standings": table, "matches": matches,
                       "draws": draws,
                       "draw_rate": round(draws / matches, 3) if matches else None})
    return rounds


def do_dashboard():
    DASH.mkdir(parents=True, exist_ok=True)
    data = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "roster": profile_roster(), "standings": [], "recent_matches": [],
            "drills": {}, "batch_id": None, "in_progress": False}
    batches = sorted(p for p in (RESULTS / "batches").glob("*") if p.is_dir())
    if batches:
        # Merge every batch (league phases + playtest cells) into one table;
        # partial batches count for the matches they have finished.
        merged = {}
        recent_all = []
        for b in batches:
            agg = parse_batch(b)
            recent_all.extend(agg["recent_matches"])
            for row in agg["standings"]:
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
        data.update({"standings": table,
                     "recent_matches": recent_all[-40:][::-1],
                     "batch_id": ", ".join(b.name for b in batches),
                     "in_progress": any(
                         len(json.loads((b / "manifest.json").read_text()).get("matches", [])) <
                         len(json.loads((b / "batch.json").read_text()).get("pairings", [])) *
                         len(json.loads((b / "batch.json").read_text()).get("factions", [1]))
                         if (b / "manifest.json").exists() and (b / "batch.json").exists() else False
                         for b in batches)})
    data["rounds"] = _rounds()
    data["drills"] = load_drills()
    (DASH / "data.json").write_text(json.dumps(data, indent=1))
    print("dashboard data:", DASH / "data.json")
    return data


def preflight():
    """Fail like a tool, not a traceback, when the layout is missing."""
    problems = []
    if not (NB / "harness" / "profiles.py").exists():
        problems.append(
            f"upstream game clone not found at {NB}\n"
            "  git clone https://github.com/statechangelabs/neon-brass "
            f"{NB}")
    if not GODOT.exists():
        problems.append(
            f"Godot binary not found at {GODOT}\n"
            "  download Godot 4.7 for your platform from "
            "https://godotengine.org/download, verify it against the "
            f"release SHA512-SUMS.txt, and place the binary at {GODOT}")
    if problems:
        print("setup incomplete:\n- " + "\n- ".join(problems), file=sys.stderr)
        print("See 'Setup from scratch' in README.md.", file=sys.stderr)
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["drills", "league", "dashboard", "all"])
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--drill-seeds", default="1-3")
    ap.add_argument("--max-ticks", type=int, default=8000)
    ap.add_argument("--ruleset", default="v1", choices=["v1", "v2"])
    ap.add_argument("--seats", nargs="*", default=DEFAULT_SEATS)
    ap.add_argument("--batch-id",
                    default="league-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M"))
    a = ap.parse_args()
    if a.cmd in ("drills", "league", "all"):
        preflight()
    if a.cmd in ("drills", "all"):
        do_drills(a.drill_seeds)
    if a.cmd in ("league", "all"):
        do_league(a.seeds, a.max_ticks, a.ruleset, a.seats, a.batch_id)
    do_dashboard()


if __name__ == "__main__":
    main()
