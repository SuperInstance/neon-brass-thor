#!/usr/bin/env python3
"""Wave 2 gated serial runner: strategy space (neon-brass-wide lane).

Stage A: workers {6,10,14} x attack army {6,10,15}, infantry-only,
  v2f (think:false) + qwen35, vs scripted:normal, seeds 1-3, both sides
  (18 cells x 6 = 108 matches, v2@12000). Cell order randomised per model
  (seed 20261222), models interleaved.
Stage B: tank-leaning rerun of best+worst Stage-A cell per model vs normal
  (24), best cell overall vs scripted:easy and scripted:hard (12).
Stage C: 3 define-bot doctrines (v2f) vs normal+easy (36).
Selection rank: score, survival_med, workers@4000, army_max (wide2_metrics).

One match at a time; foreign-match overlap quarantine; replay-verify every
match before it counts; metrics + dashboard regenerated per cell.
Resumable: completed cells skipped, partial batches quarantined + rerun.
PAUSE/STOP files honoured between cells. Portal courtesy between cells
(yield to Casey interactive use).
Run on the Thor: setsid python3 wide2_runner.py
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
STATE = RESULTS / "wide2-state.json"
STALL = RESULTS / "wide2-stall.json"
LOGF = RESULTS / "wide2-runner.log"
PAUSE = RESULTS / "wide2-PAUSE"
STOP = RESULTS / "wide2-STOP"
EXPECTED = 6  # 3 seeds x 2 faction orders, one pairing per cell batch
CELL_TIMEOUT_S = 2 * 3600
BASE_LAT = {"v2f": 969.0, "qwen35": 4737.0}  # Wave 1 median latency ms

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
            if "wide2_runner" in ln:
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
    name = {"v2f": "neon-brass-gemma-v2f", "qwen35": "qwen3.5:9b"}[model_token]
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
    cmd = [sys.executable, "harness/profiles.py", "league", cell["profile"],
           cell["opponent"], "--dir", str(PROFILES), "--seeds", "3",
           "--seed-start", "1", "--max-ticks", "12000", "--ruleset", "v2",
           "--parallel", "1", "--batch-id", batch_id, "--out", str(BATCHES)]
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
                 or (overlap["seconds"] > 60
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
    if seat_cmds == 0 and seat_errs > 0:
        ts = datetime.now(timezone.utc).strftime("%d%H%M%S")
        batch_dir.rename(BATCHES / f"invalid-server-down-{batch_id}-{ts}")
        stall("invalid-server-down", f"{batch_id}: 0 cmds / {seat_errs} errors")
        log(f"cell {batch_id}: INVALID dead server; quarantined")
        return "contended"
    checked, passed = league.verify_batch_replays(batch_dir, agg)
    agg["verify"] = {"checked": checked, "passed": passed}
    agg["batch_id"] = batch_id
    agg["wave"] = "wide2"
    agg["cell"] = {k: cell.get(k) for k in
                   ("stage", "model", "profile", "opponent", "workers",
                    "army", "tank", "doctrine")}
    agg["foreign_overlap_s"] = overlap["seconds"]
    agg["latency_ratio_vs_wave1"] = lat_ratio
    (RESULTS / f"{batch_id}-standings.json").write_text(json.dumps(agg, indent=1))
    log(f"cell {batch_id}: replay verify {passed}/{checked}")
    if checked == 0:
        stall("verify-zero", f"{batch_id}: verify checked 0")
        return False
    subprocess.run([sys.executable, str(SYS / "wide2_metrics.py")],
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


def stage_a_cells():
    rng = random.Random(20261222)
    per_model = {}
    for model in ("v2f", "qwen35"):
        cells = []
        for w in (6, 10, 14):
            for a in (6, 10, 15):
                profile = f"wide2-{model}-w{w}-a{a}"
                cells.append({"batch_id": f"wide2a-{profile}", "profile": profile,
                              "opponent": "scripted:normal", "stage": "A",
                              "model": model, "workers": w, "army": a,
                              "tank": False})
        rng.shuffle(cells)
        per_model[model] = cells
    order = []
    for i in range(9):
        order.append(per_model["v2f"][i])
        order.append(per_model["qwen35"][i])
    return order


def load_selection():
    subprocess.run([sys.executable, str(SYS / "wide2_metrics.py")],
                   capture_output=True, text=True)
    d = json.loads((RESULTS / "wide2-standings.json").read_text())
    return d.get("selection_stageA") or {}, d.get("cells") or {}


def main():
    import fcntl
    lock_fh = open(RESULTS / "wide2-runner.lock", "w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("another wide2 runner holds the lock; exiting")
        return
    log("wide2 runner start")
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
    for cell in order:
        if not run_cell_retry(cell):
            log(f"stage A cell {cell['batch_id']} failed; stopping for review")
            save_state(phase="cell-failed", current_cell=cell["batch_id"])
            return
    (RESULTS / "wide2-stageA.done").write_text(now() + "\n")
    log("STAGE A COMPLETE (108 matches)")
    sel, cells = load_selection()
    save_state(selection=sel, phase="stage-B")
    log(f"stage A selection: {json.dumps(sel)}")
    if not sel.get("overall"):
        stall("selection-missing", "Stage A selection incomplete; Stage B held")
        return
    # Stage B: tank-leaning best/worst per model vs normal
    for model in ("v2f", "qwen35"):
        for which in ("best", "worst"):
            batch_a = sel[model][which]
            key = cells[batch_a]["key"]
            profile = f"wide2-{model}-w{key['workers']}-a{key['army']}-tank"
            cell = {"batch_id": f"wide2b-{profile}-{which}", "profile": profile,
                    "opponent": "scripted:normal", "stage": "B", "model": model,
                    "workers": key["workers"], "army": key["army"],
                    "tank": True, "doctrine": f"tank-rerun-of-{which}"}
            if not run_cell_retry(cell):
                log(f"stage B cell {cell['batch_id']} failed; continuing")
    # Best cell overall vs easy + hard
    best_batch = sel["overall"]["best"]
    best = cells[best_batch]
    for opp in ("easy", "hard"):
        cell = {"batch_id": f"wide2b-best-vs-{opp}",
                "profile": best["profile"], "opponent": f"scripted:{opp}",
                "stage": "B", "model": best["key"]["model"],
                "workers": best["key"]["workers"], "army": best["key"]["army"],
                "tank": best["key"]["tank"], "doctrine": "best-cell-stretch"}
        if not run_cell_retry(cell):
            log(f"stage B cell {cell['batch_id']} failed; continuing")
    (RESULTS / "wide2-stageB.done").write_text(now() + "\n")
    log("STAGE B COMPLETE")
    save_state(phase="stage-C")
    for bot in ("wide2-bot-economy-max", "wide2-bot-timing-attack",
                "wide2-bot-harassment"):
        for opp in ("normal", "easy"):
            cell = {"batch_id": f"wide2c-{bot}-vs-{opp}", "profile": bot,
                    "opponent": f"scripted:{opp}", "stage": "C", "model": "v2f",
                    "workers": None, "army": None, "tank": None,
                    "doctrine": bot.replace("wide2-bot-", "")}
            if not run_cell_retry(cell):
                log(f"stage C cell {cell['batch_id']} failed; continuing")
    (RESULTS / "wide2-stageC.done").write_text(now() + "\n")
    subprocess.run([sys.executable, str(SYS / "wide2_metrics.py")],
                   capture_output=True, text=True)
    subprocess.run([sys.executable, str(SYS / "league.py"), "dashboard"],
                   capture_output=True, text=True)
    (RESULTS / "wide2.done").write_text(now() + "\n")
    save_state(phase="done", current_cell=None)
    log("WAVE 2 COMPLETE")


if __name__ == "__main__":
    main()
