#!/usr/bin/env python3
"""Wave 3 gated serial runner: think-cap Pareto (neon-brass-wide lane).

Stage A: caps {500,1000,2000,4000,20000=uncapped} x {qwen35, gemma v2g
think:true, llama32}, wide-balanced, vs scripted:normal, seeds 1-3, both
sides (15 cells x 6 = 90 matches, v2@12000). Model blocks in order
qwen35 (most informative: does capping buy decision frequency that
converts?), gemma, llama32; cap order randomised per model (seed
20261222). Stage B: best Stage-A cell per model vs scripted:easy (18).
Stage C: overall best vs scripted:hard (6). Selection rank: score,
survival_med, workers@4000, army_max (wide3_metrics).

Cap mechanism: max_think_ms is a decision wall-time abort (timeout = no
commands, latency = cap), not a thinking truncator. The profile parser
floors max_think_ms at 1000, so every cell is generated with
profiles.py league --dry-run, the cap is asserted/set in batch.json
(the config the controller reads; this is how cap 500 is expressed),
then run_batch.py executes it. Achieved latency/timeouts are measured
per cell by wide3_metrics.py.

One match at a time; foreign-match overlap quarantine (gemma-lane
scenario drills are match-gated and yield once a match is live;
Wave 2 rule); replay-verify every match before it counts;
metrics + dashboard regenerated per cell. Resumable: completed cells
skipped, partial batches quarantined + rerun. PAUSE/STOP files honoured
between cells. Portal courtesy between cells (yield to Casey
interactive use).
Run on the Thor: setsid python3 wide3_runner.py
"""
import json, os, random, subprocess, sys, threading, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
ROOT = Path.home() / "neon-brass-thor"
NB = ROOT / "neon-brass"
RESULTS = SYS / "results"
BATCHES = RESULTS / "batches"
PROFILES = SYS / "profiles"
STATE = RESULTS / "wide3-state.json"
STALL = RESULTS / "wide3-stall.json"
LOGF = RESULTS / "wide3-runner.log"
PAUSE = RESULTS / "wide3-PAUSE"
STOP = RESULTS / "wide3-STOP"
EXPECTED = 6  # 3 seeds x 2 faction orders, one pairing per cell batch
CELL_TIMEOUT_S = 2 * 3600
BASE_LAT = {"qwen35": 4737.0, "gemma": 990.0, "llama32": 711.0}  # Wave 1 median ms (gemma think-off; think-on uncapped will exceed it)
MODELS = ("qwen35", "gemma", "llama32")
CAPS = (500, 1000, 2000, 4000, 20000)
OLLAMA_NAME = {"qwen35": "qwen3.5:9b", "gemma": "neon-brass-gemma",
               "llama32": "llama3.2:3b"}

sys.path.insert(0, str(SYS))
import league  # noqa: E402

state = {"started_at": None, "phase": "init", "current_cell": None,
         "completed_cells": [], "order_stageA": [], "selection": None,
         "updated_at": None}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    line = f"{now()} {msg}"
    print(line, flush=True)
    with open(LOGF, "a") as f:
        f.write(line + "\n")


def save_state(**kw):
    state.update(kw)
    state["updated_at"] = now()
    STATE.write_text(json.dumps(state, indent=1))


def stall(reason, detail):
    rec = {"reason": reason, "detail": detail, "since": now(),
           "phase": state.get("phase")}
    existing = {}
    if STALL.exists():
        try:
            existing = json.loads(STALL.read_text())
        except Exception:
            existing = {}
    if existing.get("reason") != reason:
        STALL.write_text(json.dumps(rec, indent=1))
        log(f"STALL flagged: {reason} — {detail}")


def clear_stall():
    if STALL.exists():
        STALL.unlink()
        log("stall flag cleared")


def pgrep(pattern):
    r = subprocess.run(["pgrep", "-af", pattern], capture_output=True, text=True)
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def batch_match_count(batch_id):
    mf = BATCHES / batch_id / "manifest.json"
    if not mf.exists():
        return 0
    try:
        return len(json.loads(mf.read_text()).get("matches", []))
    except Exception:
        return 0


def cell_done(batch_id):
    if batch_match_count(batch_id) < EXPECTED:
        return False
    sf = RESULTS / f"{batch_id}-standings.json"
    if not sf.exists():
        return False
    try:
        v = json.loads(sf.read_text()).get("verify") or {}
        return (v.get("checked") or 0) >= EXPECTED
    except Exception:
        return False


def courtesy_wait():
    for attempt in range(5):
        t0 = time.time()
        try:
            with urllib.request.urlopen("http://127.0.0.1:8100/", timeout=10) as r:
                r.read(64)
            dt = time.time() - t0
        except Exception as e:  # noqa: BLE001
            log(f"courtesy: portal check failed ({e}); proceeding")
            return
        if dt < 1.5:
            return
        log(f"courtesy: portal slow ({dt:.2f}s); waiting 120s ({attempt+1}/5)")
        time.sleep(120)
    log("courtesy: portal still slow after waits; proceeding (serial, light)")


def wait_pause_stop():
    while PAUSE.exists():
        log("PAUSE file present; waiting 300s")
        save_state(phase="paused")
        time.sleep(300)
    if STOP.exists():
        log("STOP file present; exiting cleanly")
        save_state(phase="stopped")
        sys.exit(0)


def foreign_procs(own_batch_id=None):
    out = []
    for pat in (r"cli_main\.gd -- --match=", r"run_batch\.py",
                r"league_bracket", r"e2_series", r"profiles\.py league",
                r"census_gapfill", r"scenarios\.py"):
        for ln in pgrep(pat):
            if own_batch_id and own_batch_id in ln:
                continue
            if "wide3_runner" in ln:
                continue
            out.append(ln)
    return out


def wait_clean_window(own_batch_id, sustained_s=60):
    clean_since = None
    waited = 0
    while True:
        foreign = foreign_procs(own_batch_id)
        if not foreign:
            if clean_since is None:
                clean_since = time.time()
            elif time.time() - clean_since >= sustained_s:
                return
        else:
            clean_since = None
            if waited % 600 == 0:
                log(f"clean-window: {len(foreign)} foreign proc(s); waiting "
                    f"(sample: {foreign[0][:140]})")
                stall("foreign-match-window",
                      f"foreign match processes before {own_batch_id}: "
                      f"{foreign[0][:160]}")
            waited += 30
        save_state(phase="waiting-clean-window", current_cell=own_batch_id)
        time.sleep(30)


def warm_model(model_token):
    name = OLLAMA_NAME[model_token]
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps({"model": name, "prompt": "warm", "stream": False,
                         "keep_alive": "60m"}).encode(),
        headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            r.read(256)
        log(f"warm {name} in {time.time()-t0:.1f}s")
        return True
    except Exception as e:  # noqa: BLE001
        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/ps",
                                        timeout=15) as r:
                r.read(256)
            log(f"warm {name} generate failed ({e}); Ollama API up, proceeding")
            return True
        except Exception:
            log(f"warm {name}: Ollama API unreachable ({e})")
            return False


def ollama_ps():
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps",
                                    timeout=10) as r:
            return [m.get("name") for m in json.loads(r.read()).get("models", [])]
    except Exception:
        return []


def run_cell(cell):
    """cell: dict(batch_id, profile, opponent, stage, model, workers, army, tank)"""
    batch_id = cell["batch_id"]
    if cell_done(batch_id):
        log(f"cell {batch_id}: already complete+verified; skipping")
        return True
    n = batch_match_count(batch_id)
    if n > 0 or (BATCHES / batch_id).exists():
        q = BATCHES / f"{batch_id}-partial-{datetime.now(timezone.utc).strftime('%d%H%M%S')}"
        if (BATCHES / batch_id).exists():
            (BATCHES / batch_id).rename(q)
            log(f"cell {batch_id}: partial batch ({n}) quarantined to {q.name}")
    wait_pause_stop()
    wait_clean_window(batch_id, sustained_s=60)
    clear_stall()
    courtesy_wait()
    if not warm_model(cell["model"]):
        stall("warm-failed", f"{batch_id}: serving unreachable; cell not started")
        return False
    save_state(phase=f"stage-{cell['stage']}", current_cell=batch_id)
    log(f"cell {batch_id}: profile={cell['profile']} vs {cell['opponent']} "
        f"ollama resident: {ollama_ps()}")
    env = dict(os.environ)
    env["GODOT"] = str(ROOT / "tools/godot")
    # Generate the batch, assert/set the cap in batch.json (parser floors
    # profile max_think_ms at 1000; cap 500 lives only here), then run it.
    dry = [sys.executable, "harness/profiles.py", "league", cell["profile"],
           cell["opponent"], "--dir", str(PROFILES), "--seeds", "3",
           "--seed-start", "1", "--max-ticks", "12000", "--ruleset", "v2",
           "--parallel", "1", "--batch-id", batch_id, "--out", str(BATCHES),
           "--dry-run"]
    r0 = subprocess.run(dry, cwd=str(NB), env=env, timeout=600,
                        capture_output=True, text=True)
    batch_json = BATCHES / batch_id / "batch.json"
    if r0.returncode != 0 or not batch_json.exists():
        stall("batch-gen-failed", f"{batch_id}: dry-run rc={r0.returncode} "
              f"{(r0.stderr or '')[-300:]}")
        log(f"cell {batch_id}: BATCH GEN FAILED rc={r0.returncode}")
        return False
    bj = json.loads(batch_json.read_text())
    caps_seen = []
    for pairing in bj.get("pairings", []):
        for side in ("p0", "p1"):
            cfg = pairing.get(side) or {}
            if cfg.get("profile") == cell["profile"]:
                caps_seen.append(cfg.get("max_think_ms"))
                cfg["max_think_ms"] = cell["cap_ms"]
    batch_json.write_text(json.dumps(bj, indent=1))
    log(f"cell {batch_id}: cap asserted {cell['cap_ms']} ms in batch.json "
        f"(profile-generated value was {caps_seen})")
    cmd = [sys.executable, "harness/run_batch.py", str(batch_json),
           "--parallel", "1", "--out", str(BATCHES)]
    overlap = {"seconds": 0, "stop": False}

    def watch():
        while not overlap["stop"]:
            if foreign_procs(batch_id):
                # only live foreign matches contaminate; series drivers
                # between matches are noted via match procs they spawn
                if [ln for ln in pgrep(r"cli_main\.gd -- --match=")
                        if batch_id not in ln]:
                    overlap["seconds"] += 20
            time.sleep(20)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(NB), env=env, timeout=CELL_TIMEOUT_S,
                           capture_output=True, text=True)
        tail = "\n".join((r.stdout or "").splitlines()[-6:])
        log(f"cell {batch_id}: league exit {r.returncode} in "
            f"{time.time()-t0:.0f}s\n{tail}")
        if r.returncode != 0:
            log(f"cell {batch_id}: stderr tail: {(r.stderr or '')[-500:]}")
    except subprocess.TimeoutExpired:
        overlap["stop"] = True
        stall("cell-timeout", f"{batch_id} exceeded {CELL_TIMEOUT_S}s")
        log(f"cell {batch_id}: TIMEOUT")
        return False
    overlap["stop"] = True
    watcher.join(timeout=25)
    log(f"cell {batch_id}: foreign-match overlap {overlap['seconds']}s")
    batch_dir = BATCHES / batch_id
    if batch_match_count(batch_id) < EXPECTED:
        stall("cell-incomplete",
              f"{batch_id}: {batch_match_count(batch_id)}/{EXPECTED} matches")
        log(f"cell {batch_id}: INCOMPLETE {batch_match_count(batch_id)}/{EXPECTED}")
        return False
    # contamination call (Wave 1 rule): >300s overlap, or >60s with latency
    # inflated >1.5x Wave 1 median, quarantines the cell for rerun.
    lat_ratio = None
    if overlap["seconds"] > 60:
        meds = league._median_latencies(batch_dir)
        vals = meds.get(f"profile:{cell['profile']}") or []
        if vals:
            import statistics as _st
            lat_ratio = round(_st.median(vals) / BASE_LAT[cell["model"]], 3)
        log(f"cell {batch_id}: latency ratio vs Wave1: {lat_ratio}")
    contended = (overlap["seconds"] > 300
                 or (overlap["seconds"] > 60 and cell["cap_ms"] >= 20000
                     and cell["model"] != "gemma"
                     and (lat_ratio is None or lat_ratio > 1.5)))
    if contended:
        ts = datetime.now(timezone.utc).strftime("%d%H%M%S")
        batch_dir.rename(BATCHES / f"contended-{batch_id}-{ts}")
        stall("cell-contended",
              f"{batch_id}: overlap {overlap['seconds']}s lat_ratio {lat_ratio}")
        log(f"cell {batch_id}: CONTENDED; quarantined, rerun queued")
        return "contended"
    agg = league.parse_batch(batch_dir)
    seat_cmds = seat_errs = 0
    try:
        mf = json.loads((batch_dir / "manifest.json").read_text())
        for m in mf.get("matches", []):
            lab = m.get("labels") or []
            if f"profile:{cell['profile']}" in lab:
                p = ((m.get("summary") or {}).get("players") or [{}])[
                    lab.index(f"profile:{cell['profile']}")]
                seat_cmds += p.get("commands") or 0
                seat_errs += p.get("errors") or 0
    except Exception:
        pass
    # Wave 3: a binding cap legitimately yields 0 commands (every
    # decision aborts at the cap). Only call it a dead server when the
    # seat's decisions are NOT mostly timeouts.
    seat_dec = seat_timeouts = 0
    if seat_cmds == 0 and seat_errs > 0:
        for tf in sorted(batch_dir.glob("*.jsonl")):
            llm = None
            for line in tf.read_text().splitlines():
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("type") == "match_start":
                    cs = r.get("controllers") or []
                    idx = [i for i, c in enumerate(cs)
                           if c.get("profile") == cell["profile"]]
                    llm = idx[0] if idx else None
                elif r.get("type") == "decision" and llm is not None \
                        and r.get("player") == llm:
                    seat_dec += 1
                    raw = r.get("raw") or {}
                    if r.get("timed_out") or raw.get("timed_out") \
                            or raw.get("error") == "timeout":
                        seat_timeouts += 1
        log(f"cell {batch_id}: 0 cmds / {seat_errs} errors; seat "
            f"decisions {seat_dec}, timeouts {seat_timeouts}")
    if seat_cmds == 0 and seat_errs > 0 and not (
            seat_dec and seat_timeouts >= 0.9 * seat_dec):
        ts = datetime.now(timezone.utc).strftime("%d%H%M%S")
        batch_dir.rename(BATCHES / f"invalid-server-down-{batch_id}-{ts}")
        stall("invalid-server-down", f"{batch_id}: 0 cmds / {seat_errs} errors")
        log(f"cell {batch_id}: INVALID dead server; quarantined")
        return "contended"
    checked, passed = league.verify_batch_replays(batch_dir, agg)
    agg["verify"] = {"checked": checked, "passed": passed}
    agg["batch_id"] = batch_id
    agg["wave"] = "wide3"
    agg["cell"] = {k: cell.get(k) for k in
                   ("stage", "model", "profile", "opponent", "cap_ms")}
    agg["foreign_overlap_s"] = overlap["seconds"]
    agg["latency_ratio_vs_wave1"] = lat_ratio
    (RESULTS / f"{batch_id}-standings.json").write_text(json.dumps(agg, indent=1))
    log(f"cell {batch_id}: replay verify {passed}/{checked}")
    if checked == 0:
        stall("verify-zero", f"{batch_id}: verify checked 0")
        return False
    subprocess.run([sys.executable, str(SYS / "wide3_metrics.py")],
                   capture_output=True, text=True)
    subprocess.run([sys.executable, str(SYS / "league.py"), "dashboard"],
                   capture_output=True, text=True)
    (RESULTS / f"{batch_id}.done").write_text(now() + "\n")
    if batch_id not in state["completed_cells"]:
        state["completed_cells"].append(batch_id)
    save_state(current_cell=None)
    log(f"cell {batch_id}: DONE ({len(state['completed_cells'])} cells complete)")
    return True


def run_cell_retry(cell, attempts=3):
    for attempt in range(1, attempts + 1):
        res = run_cell(cell)
        if res is True:
            return True
        if res == "contended":
            log(f"cell {cell['batch_id']}: contended attempt {attempt}; rerun")
            continue
        return False
    stall("cell-contended-exhausted", f"{cell['batch_id']}: {attempts} attempts")
    return False


def cap_tag(cap):
    return "uncapped" if cap == 20000 else str(cap)


def stage_a_cells():
    rng = random.Random(20261222)
    order = []
    for model in MODELS:
        caps = list(CAPS)
        rng.shuffle(caps)
        for cap in caps:
            profile = f"wide3-{model}-cap{cap_tag(cap)}"
            order.append({"batch_id": f"wide3-{profile}",
                          "profile": profile,
                          "opponent": "scripted:normal", "stage": "A",
                          "model": model, "cap_ms": cap})
    return order


def load_selection():
    subprocess.run([sys.executable, str(SYS / "wide3_metrics.py")],
                   capture_output=True, text=True)
    d = json.loads((RESULTS / "wide3-standings.json").read_text())
    return d.get("selection_stageA") or {}, d.get("cells") or {}


def main():
    import fcntl
    lock_fh = open(RESULTS / "wide3-runner.lock", "w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("another wide3 runner holds the lock; exiting")
        return
    log("wide3 runner start")
    if STATE.exists():
        try:
            prev = json.loads(STATE.read_text())
            state["completed_cells"] = prev.get("completed_cells", [])
            log(f"resuming; completed: {state['completed_cells']}")
        except Exception:
            pass
    state["started_at"] = state.get("started_at") or now()
    order = stage_a_cells()
    state["order_stageA"] = [c["batch_id"] for c in order]
    save_state(phase="stage-A")
    log(f"stage A order: {state['order_stageA']}")
    for model in MODELS:
        for cell in [c for c in order if c["model"] == model]:
            if not run_cell_retry(cell):
                log(f"stage A cell {cell['batch_id']} failed; stopping")
                save_state(phase="cell-failed",
                           current_cell=cell["batch_id"])
                return
        (RESULTS / f"wide3-{model}-block.done").write_text(now() + "\n")
        log(f"MODEL BLOCK COMPLETE: {model} (5 cells, 30 matches)")
    (RESULTS / "wide3-stageA.done").write_text(now() + "\n")
    log("STAGE A COMPLETE (90 matches)")
    sel, cells = load_selection()
    save_state(selection=sel, phase="stage-B")
    log(f"stage A selection: {json.dumps(sel)}")
    if not sel.get("overall"):
        stall("selection-missing", "Stage A selection incomplete; held")
        return
    for model in MODELS:
        best = cells[sel[model]["best"]]
        cell = {"batch_id": f"wide3b-{model}-best-vs-easy",
                "profile": best["profile"],
                "opponent": "scripted:easy", "stage": "B",
                "model": model, "cap_ms": best["key"]["cap_ms"]}
        if not run_cell_retry(cell):
            log(f"stage B cell {cell['batch_id']} failed; continuing")
    (RESULTS / "wide3-stageB.done").write_text(now() + "\n")
    log("STAGE B COMPLETE (18 matches)")
    best = cells[sel["overall"]["best"]]
    save_state(phase="stage-C")
    cell = {"batch_id": "wide3c-overall-best-vs-hard",
            "profile": best["profile"], "opponent": "scripted:hard",
            "stage": "C", "model": best["key"]["model"],
            "cap_ms": best["key"]["cap_ms"]}
    if not run_cell_retry(cell):
        log(f"stage C cell {cell['batch_id']} failed; continuing")
    (RESULTS / "wide3-stageC.done").write_text(now() + "\n")
    subprocess.run([sys.executable, str(SYS / "wide3_metrics.py")],
                   capture_output=True, text=True)
    subprocess.run([sys.executable, str(SYS / "league.py"), "dashboard"],
                   capture_output=True, text=True)
    (RESULTS / "wide3.done").write_text(now() + "\n")
    save_state(phase="done", current_cell=None)
    log("WAVE 3 COMPLETE")


if __name__ == "__main__":
    main()
