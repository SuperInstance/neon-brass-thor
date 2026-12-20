#!/usr/bin/env python3
"""Neon Brass league round 2 driver (batch league-20261219-b).

Round 1 (32 matches, v1 @ 6,000 ticks, every replay hash-verified) left
two questions: most LLM matches died at the tick cap, and qwen35-rusher
was tactically strongest in drills but slowest per decision. The
independent playtest then showed the Gemma specialist was trained on
ruleset v2 and suffers a ~23% command-rejection rate on v1, and that
v2 (Depth) at 12,000 ticks separates the generalists where v1@6000
mostly draws. Round 2 therefore runs, in order:

  Phase 1  v2 Depth headline league: gemma-sft-balanced, qwen35-rusher,
           llama32-turtle, nemotron30-balanced, scripted:normal,
           scripted:hard at 12,000 ticks, seeds 1-3 (90 matches).
  Phase 2  Think-cap A/B on v2: qwen35-rusher (max_think_ms 20000)
           vs qwen35-rusher-cap2s (2000), identical model and prompt;
           each plays scripted:hard and gemma-sft-balanced, seeds 1-3,
           12,000 ticks (24 matches).
  Phase 3  v1 long-budget league: the round-1 six seats at 15,000
           ticks, seeds 1-2 (60 matches). Do the draws resolve?
  Phase 4  Think-cap A/B on v1 at 15,000 ticks (24 matches), if the
           earlier phases leave time — it runs last by design.

Every match counts only after its replay re-runs to the same final
hash (league.py's verified path; phase 2/4 verify the same way here).
Per-seat median decision latency and command-rejection rates are
computed from trace decision records and written to
results/round2-medians.json.

Resumable: a phase whose batch manifest already holds the full match
count is skipped. Courtesy: between phases the Thor portal is timed;
if it answers slowly (Casey is using the box), the driver waits.
Matches run one at a time throughout.
"""
import json
import statistics
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NB = ROOT.parent / "neon-brass"
RESULTS = ROOT / "results"
BATCHES = RESULTS / "batches"
LOG = RESULTS / "round2.log"

sys.path.insert(0, str(ROOT))
import league  # noqa: E402  (parse_batch, verify_batch_replays, warm_models)

V2_SEATS = ["gemma-sft-balanced", "qwen35-rusher", "llama32-turtle",
            "nemotron30-balanced", "scripted:normal", "scripted:hard"]
V1_SEATS = ["gemma-sft-balanced", "qwen35-rusher", "llama32-turtle",
            "nemotron30-balanced", "scripted:easy", "scripted:hard"]


def ab_pairings(tag):
    return [
        (f"league-20261219-b-{tag}-qwen-hard", "qwen35-rusher", "scripted:hard"),
        (f"league-20261219-b-{tag}-qwen-gemma", "qwen35-rusher", "gemma-sft-balanced"),
        (f"league-20261219-b-{tag}-cap-hard", "qwen35-rusher-cap2s", "scripted:hard"),
        (f"league-20261219-b-{tag}-cap-gemma", "qwen35-rusher-cap2s", "gemma-sft-balanced"),
    ]


def log(msg):
    line = f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')} {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def batch_match_count(batch_id):
    mf = BATCHES / batch_id / "manifest.json"
    if not mf.exists():
        return 0
    try:
        return len(json.loads(mf.read_text()).get("matches", []))
    except Exception:
        return 0


def courtesy_wait():
    """Yield while Casey's portal answers slowly; ambient work waits."""
    for _ in range(10):
        t0 = time.time()
        try:
            with urllib.request.urlopen("http://127.0.0.1:8100/", timeout=10) as r:
                r.read(64)
            dt = time.time() - t0
        except Exception as e:
            log(f"courtesy: portal check failed ({e}); proceeding")
            return
        if dt < 2.0:
            log(f"courtesy: portal answered in {dt:.2f}s; proceeding")
            return
        log(f"courtesy: portal slow ({dt:.2f}s); waiting 120s")
        time.sleep(120)
    log("courtesy: portal still slow after waits; proceeding anyway (serial, light)")


def run(cmd, cwd):
    log("+ " + " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, cwd=cwd, env=league.env())
    log(f"exit {r.returncode}")
    return r.returncode


def league_phase(name, batch_id, seats, seeds, max_ticks, ruleset):
    n = len(seats)
    expected = n * (n - 1) // 2 * 2 * seeds
    if batch_match_count(batch_id) >= expected:
        log(f"{name}: batch already complete ({expected}); skipping")
        return
    courtesy_wait()
    run([sys.executable, str(ROOT / "league.py"), "league",
         "--seeds", str(seeds), "--max-ticks", str(max_ticks),
         "--ruleset", ruleset, "--batch-id", batch_id,
         "--seats", *seats], cwd=ROOT)
    sf = RESULTS / f"{batch_id}-standings.json"
    if sf.exists():
        v = json.loads(sf.read_text()).get("verify", {})
        log(f"{name}: replay verify {v.get('passed')}/{v.get('checked')}")


def ab_phase(name, tag, seeds, max_ticks, ruleset):
    expected = 2 * seeds
    for batch_id, a, b in ab_pairings(tag):
        if batch_match_count(batch_id) >= expected:
            log(f"{name}: {batch_id} already complete; skipping")
            continue
        courtesy_wait()
        league.warm_models()
        run([sys.executable, "harness/profiles.py", "match", a, b,
             "--dir", str(ROOT / "profiles"), "--seeds", str(seeds),
             "--max-ticks", str(max_ticks), "--ruleset", ruleset,
             "--parallel", "1",
             "--batch-id", batch_id, "--out", str(BATCHES)], cwd=NB)
        batch_dir = BATCHES / batch_id
        agg = league.parse_batch(batch_dir)
        checked, passed = league.verify_batch_replays(batch_dir, agg)
        agg["verify"] = {"checked": checked, "passed": passed}
        agg["batch_id"] = batch_id
        agg["seeds"] = seeds
        agg["max_ticks"] = max_ticks
        agg["ruleset"] = ruleset
        (RESULTS / f"{batch_id}-standings.json").write_text(json.dumps(agg, indent=1))
        log(f"{name}: {batch_id} replay verify {passed}/{checked}")


def trace_stats():
    """Per-seat median latency, timeouts and command-rejection rates."""
    batch_ids = (["league-20261219-b", "league-20261219-b-v1"]
                 + [b for b, _, _ in ab_pairings("ab2")]
                 + [b for b, _, _ in ab_pairings("ab1")])
    out = {}
    for batch_id in batch_ids:
        mf = BATCHES / batch_id / "manifest.json"
        if not mf.exists():
            continue
        manifest = json.loads(mf.read_text())
        per_seat = {}
        for m in manifest.get("matches", []):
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
                    rec = per_seat.setdefault(labels[p], {
                        "lat": [], "timeouts": 0, "decisions": 0,
                        "commands": 0, "rejected": 0, "reject_kinds": {}})
                    rec["decisions"] += 1
                    if d.get("latency_ms") is not None:
                        rec["lat"].append(d["latency_ms"])
                    if d.get("timed_out"):
                        rec["timeouts"] += 1
                    for r in d.get("results") or []:
                        rec["commands"] += 1
                        if isinstance(r, dict) and r.get("ok") is False:
                            rec["rejected"] += 1
                            k = r.get("error", "?")
                            rec["reject_kinds"][k] = rec["reject_kinds"].get(k, 0) + 1
        out[batch_id] = {
            seat: {
                "median_latency_ms": round(statistics.median(r["lat"]), 1) if r["lat"] else None,
                "mean_latency_ms": round(statistics.mean(r["lat"]), 1) if r["lat"] else None,
                "decisions": r["decisions"],
                "timeouts": r["timeouts"],
                "commands": r["commands"],
                "rejected": r["rejected"],
                "rejection_rate": round(r["rejected"] / r["commands"], 4) if r["commands"] else None,
                "reject_kinds": r["reject_kinds"],
            } for seat, r in per_seat.items()
        }
        log(f"trace stats: {batch_id} done")
    (RESULTS / "round2-medians.json").write_text(json.dumps(out, indent=1))


def main():
    log("round2 driver start (amended design: v2 headline)")
    league_phase("phase1-v2-league", "league-20261219-b", V2_SEATS, 3, 12000, "v2")
    ab_phase("phase2-ab-v2", "ab2", 3, 12000, "v2")
    league_phase("phase3-v1-league", "league-20261219-b-v1", V1_SEATS, 2, 15000, "v1")
    ab_phase("phase4-ab-v1", "ab1", 3, 15000, "v1")
    trace_stats()
    run([sys.executable, str(ROOT / "league.py"), "dashboard"], cwd=ROOT)
    (RESULTS / "round2.done").write_text(
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ") + "\n")
    log("round2 driver done")


if __name__ == "__main__":
    main()
