#!/usr/bin/env python3
"""Wave 1 gated serial runner: fleet model sweep (neon-brass-wide lane).

Waits for a real box window, then runs one 12-match league block per
seatable model (v2@12000, scripted:hard + scripted:normal, seeds 1-3),
replay-verifying every match before it counts. Resumable: completed
blocks are skipped; a partial batch is quarantined and rerun fresh.

Gates (never forced; stalls are flagged for the owning agent):
  A  results/round2.done exists (round-2 driver fully finished; the v1
     batch ending alone does not open a window because phase 4 follows).
  B  PM-AR E2 window closed: replays exist under
     batches/pmar-ab-20261219/replays AND the e2_series process is gone.
  C  Census verdicts settled (bounded 120 min wait): pending Wave 0
     seats verdicted; additions seats verdicted or download-failed.

Yield: portal courtesy check (:8100) before every block; PAUSE/STOP
files honoured between blocks. Heartbeat state in results/wide1-state.json.
Run on the Thor: setsid python3 wide1_runner.py
"""
import json, os, re, subprocess, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
ROOT = Path.home() / "neon-brass-thor"
NB = ROOT / "neon-brass"
RESULTS = SYS / "results"
BATCHES = RESULTS / "batches"
PROFILES = SYS / "profiles"
DOCS_WIDE = SYS / "docs/wide"
STATE = RESULTS / "wide1-state.json"
STALL = RESULTS / "wide1-stall.json"
LOGF = RESULTS / "wide1-runner.log"
PAUSE = RESULTS / "wide1-PAUSE"
STOP = RESULTS / "wide1-STOP"

sys.path.insert(0, str(SYS))
import league  # noqa: E402  parse_batch, verify_batch_replays

CONFIRMED = ["wide-llama32", "wide-gemma", "wide-nemotron30",
             "wide-qwen35", "wide-coder30b"]
CONDITIONAL = ["wide-qwen3-coder", "wide-nemotron-lightning", "wide-vl30b"]
# SFT checkpoints seated think-off (acquisition track direction).
NOTHINK_SEATS = {"wide-gemma-v2d", "wide-gemma-v2f"}
EXPECTED_MATCHES = 18  # 3 pairings (seat-vs-hard, seat-vs-normal, hard-vs-normal control) x 3 seeds x 2 orders
BLOCK_TIMEOUT_S = 4 * 3600
START = time.time()


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    line = f"{now()} {msg}"
    print(line, flush=True)
    with open(LOGF, "a") as f:
        f.write(line + "\n")


state = {"started_at": now(), "phase": "init", "current_block": None,
         "completed_blocks": [], "roster": {}, "gates": {}, "updated_at": now()}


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


def block_done(batch_id):
    if batch_match_count(batch_id) < EXPECTED_MATCHES:
        return False
    sf = RESULTS / f"{batch_id}-standings.json"
    if not sf.exists():
        return False
    try:
        v = json.loads(sf.read_text()).get("verify") or {}
        return (v.get("checked") or 0) >= EXPECTED_MATCHES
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
            log(f"courtesy: portal answered in {dt:.2f}s; proceeding")
            return
        log(f"courtesy: portal slow ({dt:.2f}s); waiting 120s (attempt {attempt + 1}/5)")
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


def profile_meta(seat):
    meta = {}
    p = PROFILES / f"{seat}.md"
    if not p.exists():
        return meta
    in_meta = False
    for line in p.read_text().splitlines():
        if line.strip() == "---":
            in_meta = not in_meta
            continue
        if in_meta and ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def warm_seat(seat):
    """Warm the seat's serving path. Returns True when the model is
    reachable. A dead specialist server must never produce a counted
    block (the harness substitutes local wait commands on connect
    failure, which reads as valid decisions)."""
    meta = profile_meta(seat)
    model = meta.get("model", "")
    backend = meta.get("backend", "")
    base = meta.get("base_url", "http://127.0.0.1:11434")
    try:
        if backend == "ollama" or base.rstrip("/").endswith("11434"):
            name = model.split(":", 1)[1] if model.startswith("ollama:") else model
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=json.dumps({"model": name, "prompt": "warm",
                                 "stream": False, "keep_alive": "30m"}).encode(),
                headers={"Content-Type": "application/json"})
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    r.read(256)
                log(f"warm {seat} ({name}) in {time.time() - t0:.1f}s")
                return True
            except Exception as e:
                # A load 500 is transient (model loads in-match); a dead
                # Ollama API is not. Proceed only if the API answers.
                try:
                    with urllib.request.urlopen(
                            "http://127.0.0.1:11434/api/ps", timeout=15) as r:
                        r.read(256)
                    log(f"warm {seat} generate failed ({e}); Ollama API up, "
                        "proceeding (first-match latency may include load)")
                    return True
                except Exception:
                    log(f"warm {seat}: Ollama API unreachable ({e})")
                    return False
        url = base.rstrip("/") + "/models"
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                r.read(256)
            log(f"warm {seat}: {url} answered")
            return True
        except Exception:
            pass
        # Specialist seat server down: start it (hammer llama-server).
        if seat == "wide-hammer3b":
            return start_hammer_server()
        log(f"warm {seat}: {url} unreachable and no starter known")
        return False
    except Exception as e:  # noqa: BLE001
        log(f"warm {seat} FAILED ({e})")
        return False


def start_hammer_server():
    gguf = (Path.home() / "neon-brass-thor/downloads/wide-acquire"
            / "hammer2.1-3b-q4_k_m.gguf")
    binp = Path.home() / "llama.cpp/build/bin/llama-server"
    logf = open(RESULTS / "wide1-hammer-server.log", "ab")
    proc = subprocess.Popen(
        [str(binp), "-m", str(gguf), "--host", "127.0.0.1", "--port", "18082",
         "-ngl", "99", "-c", "8192", "--jinja", "--alias", "hammer2.1-3b"],
        stdout=logf, stderr=logf, start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < 600:
        if proc.poll() is not None:
            log(f"hammer llama-server exited early rc={proc.returncode}")
            return False
        try:
            with urllib.request.urlopen("http://127.0.0.1:18082/health", timeout=5) as r:
                if json.loads(r.read()).get("status") == "ok":
                    log(f"hammer llama-server up pid {proc.pid} in {time.time()-t0:.1f}s")
                    return True
        except Exception:
            time.sleep(2)
    log("hammer llama-server did not become healthy in 600s")
    return False


def census_latency(seat):
    """Census median decision latency (ms) for a seat, or None."""
    for fname in ("census.json", "census-additions.json"):
        p = DOCS_WIDE / fname
        if not p.exists():
            continue
        try:
            row = json.loads(p.read_text()).get(seat) or {}
        except Exception:
            continue
        if not row:
            continue
        # Prefer the smoke latency on the serving path the seat uses
        # (think:false SFT seats have a *_nothink smoke variant).
        basis = str(row.get("basis") or "") + str(row.get("seatable_basis") or "")
        serving = row.get("serving") or {}
        want_nothink = (seat in NOTHINK_SEATS or "think:false" in basis
                        or serving.get("think") is False)
        cands = []
        for key in ("smoke400_nothink", "smoke400", "smoke"):
            sm = row.get(key) or {}
            if sm.get("lat_med_ms") and (sm.get("valid_decisions") or 1) > 0:
                cands.append((key, float(sm["lat_med_ms"])))
        if cands:
            if want_nothink:
                for key, lat in cands:
                    if "nothink" in key:
                        return lat
                # No valid nothink smoke latency (e.g. v2d first nothink
                # smoke timed out): fall back to probe latency so the
                # ratio test stays meaningful for think-off serving.
                lat = row.get("probe_lat_med_ms")
                if lat:
                    return float(lat)
            return cands[0][1]
        lat = row.get("lat_med_ms") or row.get("probe_lat_med_ms")
        if lat:
            return float(lat)
    return None


def foreign_match_procs(own_batch_id=None):
    """Live match processes belonging to other lanes (contention source).

    Decision latency feeds cost_ticks, so a foreign match sharing the
    box silently changes Wave 1 outcomes (matrix section 1). Matches
    are identified by the godot cli_main --match= argument; our own
    batch's matches carry our batch id in the config path.
    """
    out = []
    for ln in pgrep(r"cli_main\.gd -- --match="):
        if own_batch_id and own_batch_id in ln:
            continue
        out.append(ln)
    return out


def foreign_series_procs(own_batch_id=None):
    """Live foreign match-series drivers (not just a live match).

    A series between matches shows no match process for seconds, so a
    momentary all-clear is not a window: series drivers (run_batch,
    league_bracket, other lanes' profiles league, census harvesters)
    must be absent too. Waiters (run_league_phase, guarded evals) do
    not drive matches and are excluded.
    """
    out = []
    for pat in (r"run_batch\.py", r"league_bracket", r"e2_series",
                r"profiles\.py league", r"census_gapfill", r"scenarios\.py"):
        for ln in pgrep(pat):
            if own_batch_id and own_batch_id in ln:
                continue
            if "wide1_runner" in ln:
                continue
            out.append(ln)
    return out


def wait_clean_window(own_batch_id=None, cap_s=3 * 3600):
    t0 = time.time()
    clean_since = None
    while True:
        foreign = foreign_match_procs(own_batch_id) + foreign_series_procs(own_batch_id)
        if not foreign:
            if clean_since is None:
                clean_since = time.time()
            elif time.time() - clean_since >= 300:
                return True
        else:
            clean_since = None
            if time.time() - t0 > cap_s:
                # Flag for the owner but keep waiting: a foreign lane's
                # window closing late must not kill the wave; forcing a
                # contended block is the only forbidden move.
                stall("foreign-match-window",
                      f"foreign match processes present for {cap_s}s before block; "
                      f"sample: {foreign[0][:160]}")
                t0 = time.time()
            log(f"clean-window: {len(foreign)} foreign proc(s); waiting 60s")
        save_state(phase="waiting-clean-window")
        time.sleep(60)


def ollama_ps_snapshot():
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as r:
            d = json.loads(r.read())
        return [m.get("name") for m in d.get("models", [])]
    except Exception:
        return []


def run_block(seat, profile=None):
    profile = profile or seat
    batch_id = f"wide1-{seat}"
    batch_dir = BATCHES / batch_id
    if block_done(batch_id):
        log(f"block {seat}: already complete+verified; skipping")
        return True
    n = batch_match_count(batch_id)
    if n > 0:
        quarantine = BATCHES / f"{batch_id}-partial-{datetime.now(timezone.utc).strftime('%H%M%S')}"
        (BATCHES / batch_id).rename(quarantine)
        log(f"block {seat}: partial batch ({n} matches) quarantined to {quarantine.name}; rerunning fresh")
    wait_pause_stop()
    if not wait_clean_window(batch_id):
        return False
    courtesy_wait()
    if not warm_seat(profile):
        stall("warm-failed",
              f"{seat}: serving path unreachable at warm; block not started")
        log(f"block {seat}: warm failed; not starting (dead server would "
            "fabricate valid wait decisions)")
        save_state(current_block=None)
        return False
    save_state(phase="blocks", current_block=seat)
    log(f"block {seat}: ollama resident at start: {ollama_ps_snapshot()}")
    env = dict(os.environ)
    env["GODOT"] = str(ROOT / "tools/godot")
    cmd = [sys.executable, "harness/profiles.py", "league", profile,
           "scripted:hard", "scripted:normal",
           "--dir", str(PROFILES), "--seeds", "3", "--seed-start", "1",
           "--max-ticks", "12000", "--ruleset", "v2", "--parallel", "1",
           "--batch-id", batch_id, "--out", str(BATCHES)]
    log(f"block {seat}: {' '.join(cmd)}")
    # Watch for foreign matches overlapping this block; overlap beyond
    # 60 s contaminates decision latency (cost_ticks) and invalidates
    # the cell — the batch is quarantined and rerun in a clean window.
    import threading
    overlap = {"seconds": 0, "stop": False}

    def watch():
        while not overlap["stop"]:
            if foreign_match_procs(batch_id):
                overlap["seconds"] += 20
            time.sleep(20)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(NB), env=env,
                           timeout=BLOCK_TIMEOUT_S,
                           capture_output=True, text=True)
        tail = "\n".join((r.stdout or "").splitlines()[-8:])
        log(f"block {seat}: league exit {r.returncode} in {time.time() - t0:.0f}s\n{tail}")
        if r.returncode != 0:
            log(f"block {seat}: stderr tail: {(r.stderr or '')[-500:]}")
    except subprocess.TimeoutExpired:
        overlap["stop"] = True
        stall("block-timeout", f"{seat} league exceeded {BLOCK_TIMEOUT_S}s; block aborted")
        log(f"block {seat}: TIMEOUT after {BLOCK_TIMEOUT_S}s")
        return False
    overlap["stop"] = True
    watcher.join(timeout=25)
    log(f"block {seat}: foreign-match overlap {overlap['seconds']}s; "
        f"ollama resident at end: {ollama_ps_snapshot()}")
    # Evidence-based contamination call: brief foreign overlap that did
    # not move seat latency is accepted (recorded); overlap that
    # inflated latency beyond 1.5x census, or >300s outright, is not.
    lat_ratio = None
    if overlap["seconds"] > 60:
        meds = league._median_latencies(batch_dir)
        vals = meds.get(f"profile:{profile}") or []
        census_lat = census_latency(seat)
        if vals and census_lat:
            import statistics as _st
            lat_ratio = round(_st.median(vals) / census_lat, 3)
        log(f"block {seat}: latency ratio vs census: {lat_ratio}")
    contended = (overlap["seconds"] > 300
                 or (overlap["seconds"] > 60 and lat_ratio is not None and lat_ratio > 1.5)
                 or (overlap["seconds"] > 60 and lat_ratio is None))
    if contended:
        ts = datetime.now(timezone.utc).strftime("%H%M%S")
        (BATCHES / batch_id).rename(BATCHES / f"contended-{batch_id}-{ts}")
        sf = RESULTS / f"{batch_id}-standings.json"
        if sf.exists():
            sf.rename(RESULTS / f"contended-{batch_id}-{ts}-standings.json")
        stall("block-contended",
              f"{seat}: foreign matches overlapped {overlap['seconds']}s "
              f"(latency ratio {lat_ratio}); batch quarantined as "
              f"contended-{batch_id}-{ts}, rerun queued")
        log(f"block {seat}: CONTENDED ({overlap['seconds']}s foreign overlap, "
            f"lat ratio {lat_ratio}); quarantined, will rerun")
        save_state(current_block=None)
        return "contended"
    # Replay-verify every finished match before it counts.
    batch_dir = BATCHES / batch_id
    agg = league.parse_batch(batch_dir)
    # Dead-server guard: a seat whose every decision errored (harness
    # substitutes local wait commands, which parse as valid) measured
    # a dead serving path, not the model. Never count it.
    seat_cmds = seat_errs = 0
    try:
        mf = json.loads((batch_dir / "manifest.json").read_text())
        for m in mf.get("matches", []):
            lab = m.get("labels") or []
            if f"profile:{profile}" in lab:
                p = ((m.get("summary") or {}).get("players") or [{}])[lab.index(f"profile:{profile}")]
                seat_cmds += p.get("commands") or 0
                seat_errs += p.get("errors") or 0
    except Exception:
        pass
    if seat_cmds == 0 and seat_errs > 0:
        ts = datetime.now(timezone.utc).strftime("%H%M%S")
        batch_dir.rename(BATCHES / f"invalid-server-down-{batch_id}-{ts}")
        stall("invalid-server-down",
              f"{seat}: 0 commands / {seat_errs} errors across the block; "
              "serving path was down; batch quarantined, rerun queued")
        log(f"block {seat}: INVALID (dead server: 0 cmds, {seat_errs} errors); quarantined")
        save_state(current_block=None)
        return "contended"
    checked, passed = league.verify_batch_replays(batch_dir, agg)
    agg["verify"] = {"checked": checked, "passed": passed}
    agg["batch_id"] = batch_id
    agg["wave"] = "wide1"
    agg["seat"] = seat
    agg["profile"] = profile
    agg["foreign_overlap_s"] = overlap["seconds"]
    agg["latency_ratio_vs_census"] = lat_ratio
    (RESULTS / f"{batch_id}-standings.json").write_text(json.dumps(agg, indent=1))
    log(f"block {seat}: replay verify {passed}/{checked}")
    if checked == 0:
        stall("verify-zero", f"{seat}: verify checked 0 matches — verify path broken, wave paused")
        save_state(phase="verify-failed", current_block=seat)
        return False
    if passed < checked:
        log(f"block {seat}: WARNING {checked - passed} replay(s) failed verification; "
            "those matches are listed but not counted")
    subprocess.run([sys.executable, str(SYS / "wide1_metrics.py")],
                   capture_output=True, text=True)
    subprocess.run([sys.executable, str(SYS / "league.py"), "dashboard"],
                   capture_output=True, text=True)
    (RESULTS / f"wide1-block-{seat}.done").write_text(now() + "\n")
    if seat not in state["completed_blocks"]:
        state["completed_blocks"].append(seat)
    save_state(current_block=None)
    log(f"block {seat}: DONE ({len(state['completed_blocks'])} blocks complete)")
    return True


def gate_a():
    save_state(phase="gate-a")
    while not (RESULTS / "round2.done").exists():
        v1 = batch_match_count("league-20261219-b-v1")
        state["gates"]["v1_matches"] = v1
        save_state()
        if time.time() - START > 12 * 3600:
            stall("gate-a-12h", f"round2.done absent 12h after runner start; v1 at {v1}/60")
        time.sleep(120)
    state["gates"]["round2_done_at"] = now()
    save_state()
    clear_stall()
    log("gate A open: round2.done exists")


def pmar_replays():
    d = BATCHES / "pmar-ab-20261219" / "replays"
    return sorted(d.glob("*.replay.json")) if d.exists() else []


def pmar_step():
    p = BATCHES / "pmar-ab-20261219" / "pmar_state.json"
    try:
        return json.loads(p.read_text()).get("step", 0)
    except Exception:
        return 0


PMAR_BUSY = r"league\.py|round2\.py|harness/profiles\.py|harness/scenarios\.py|tools/godot|census"
PMAR_WAITERS = ("run-post-round2", "run_league_phase", "round2-finisher",
                "e2_series", "pmar")


def gate_b():
    save_state(phase="gate-b")
    gate_a_at = time.time()
    e2_absent_since = None
    last_replays = -1
    last_progress_at = time.time()
    while True:
        replays = pmar_replays()
        e2 = pgrep("e2_series")
        step = pmar_step()
        if len(replays) != last_replays:
            last_replays = len(replays)
            last_progress_at = time.time()
        state["gates"].update({"pmar_replays": len(replays),
                               "pmar_step": step, "e2_alive": bool(e2)})
        save_state()
        if replays and not e2:
            log(f"gate B open: {len(replays)} PM-AR replays, e2_series finished (step {step})")
            break
        if not e2:
            if e2_absent_since is None:
                e2_absent_since = time.time()
            absent_for = time.time() - e2_absent_since
            if step > 0 and absent_for > 1800:
                log(f"gate B open (window closed): e2 absent {absent_for:.0f}s, step {step}, replays {len(replays)}")
                break
            if step == 0 and not replays and absent_for > 3600:
                stall("gate-b-e2-absent",
                      "e2_series absent 1h after gate A with step 0 and no replays; "
                      "PM-AR window state unknown — owner decision needed")
        else:
            e2_absent_since = None
            busy = [ln for ln in pgrep(PMAR_BUSY)
                    if not any(m in ln for m in PMAR_WAITERS)]
            # Progress-based: E2 and the guarded census waiters interleave
            # legitimately (census probes run in E2's between-match gaps),
            # so census-only busy procs alone are not a stall. Flag only
            # when E2 has made no replay progress for 2h.
            if (busy and all("census" in ln for ln in busy)
                    and time.time() - last_progress_at > 2 * 3600):
                stall("gate-b-blocked-by-census-waiters",
                      "PM-AR e2 made no replay progress for 2h and waits only on "
                      "census-pattern processes (guarded census waiters yield to "
                      "matches internally); e2 busy-pattern fix is the PM-AR "
                      "lane's call — Wave 1 will not force contention")
            if time.time() - gate_a_at > 6 * 3600 and time.time() - last_progress_at > 2 * 3600:
                stall("gate-b-6h", f"gate B closed 6h after gate A with no E2 progress for 2h; replays={len(replays)} step={step}")
        time.sleep(120)
    state["gates"]["gate_b_open_at"] = now()
    save_state()
    clear_stall()


def census_settled():
    try:
        census = json.loads((DOCS_WIDE / "census.json").read_text())
    except Exception:
        census = {}
    pending = [s for s in CONDITIONAL
               if (census.get(s) or {}).get("seatable") is None]
    additions = {}
    try:
        additions = json.loads((DOCS_WIDE / "census-additions.json").read_text())
    except Exception:
        pass
    downloads = {}
    try:
        downloads = json.loads((RESULTS / "wide-acquire/downloads.json").read_text())
    except Exception:
        pass
    add_pending = []
    for seat, row in additions.items():
        if isinstance(row, dict) and row.get("seatable") is None:
            dl = downloads.get(seat) or {}
            if not (dl.get("verified") is False and dl.get("error")):
                add_pending.append(seat)
    return pending, add_pending, census, additions


def gate_c():
    save_state(phase="census-settle")
    deadline = time.time() + 120 * 60
    while time.time() < deadline:
        pending, add_pending, _, _ = census_settled()
        state["gates"].update({"census_pending": pending,
                               "additions_pending": add_pending})
        save_state()
        if not pending and not add_pending:
            log("gate C: census verdicts settled")
            return
        time.sleep(300)
    pending, add_pending, _, _ = census_settled()
    log(f"gate C: settle bound reached; pending={pending} additions_pending={add_pending}; "
        "proceeding with verdicted seats (additions re-checked before their phase)")


def additions_roster():
    """(seat, profile) pairs for seatable additions, fastest first.

    Serving is pinned to the census serving: a seat the census seated
    only via its think:false retry (basis records it) runs its
    -nothink profile; every other seat runs its plain profile.
    """
    _, _, _, additions = census_settled()
    seatable = []
    for seat, row in additions.items():
        if isinstance(row, dict) and row.get("seatable") is True:
            lat = row.get("lat_med_ms") or row.get("probe_lat_med_ms") or 999999
            smoke = row.get("smoke") or {}
            if smoke.get("lat_med_ms"):
                lat = smoke["lat_med_ms"]
            basis = str(row.get("seatable_basis") or "")
            profile = seat
            nothink = f"{seat}-nothink"
            # SFT checkpoints (v2d/v2f) seat think-off per acquisition
            # track direction; v2f think-on timed out 2/2.
            if (seat in NOTHINK_SEATS or "think:false" in basis) \
                    and (PROFILES / f"{nothink}.md").exists():
                profile = nothink
            seatable.append((lat, seat, profile))
    return [(s, p) for _, s, p in sorted(seatable)]


def run_block_retry(seat, profile=None, attempts=3):
    for attempt in range(1, attempts + 1):
        res = run_block(seat, profile)
        if res is True:
            return True
        if res == "contended":
            log(f"block {seat}: contended attempt {attempt}/{attempts}; "
                "waiting for a clean window to rerun")
            continue
        return False
    stall("block-contended-exhausted",
          f"{seat}: {attempts} contended attempts; seat deferred")
    return False


def main():
    # Single-instance guard: duplicate runners race blocks and state.
    import fcntl
    lock_fh = open(RESULTS / "wide1-runner.lock", "w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("another wide1 runner holds the lock; exiting")
        return
    log("wide1 runner start")
    if STATE.exists():
        try:
            prev = json.loads(STATE.read_text())
            state["completed_blocks"] = prev.get("completed_blocks", [])
            log(f"resuming; completed blocks: {state['completed_blocks']}")
        except Exception:
            pass
    save_state()
    gate_a()
    gate_b()
    gate_c()
    _, _, census, _ = census_settled()
    conditional = [s for s in CONDITIONAL
                   if (census.get(s) or {}).get("seatable") is True]
    excluded = {s: (census.get(s) or {}).get("seatable_basis")
                for s in CONDITIONAL if s not in conditional}
    state["roster"] = {"confirmed": CONFIRMED, "conditional": conditional,
                       "conditional_excluded": excluded}
    save_state()
    log(f"roster: confirmed={CONFIRMED} conditional={conditional} excluded={excluded}")

    for seat in CONFIRMED:
        if not run_block_retry(seat):
            log(f"confirmed block {seat} failed; stopping wave for owner review")
            save_state(phase="block-failed", current_block=seat)
            return
    (RESULTS / "wide1-confirmed5.done").write_text(now() + "\n")
    log("CONFIRMED-5 COMPLETE")

    for seat in conditional:
        if not run_block_retry(seat):
            log(f"conditional block {seat} failed; continuing to next seat")
            stall("conditional-block-failed", f"{seat} block failed; wave continues")

    adds = additions_roster()
    state["roster"]["additions"] = [{"seat": s, "profile": p} for s, p in adds]
    save_state()
    log(f"additions roster (seatable): {adds}")
    for seat, profile in adds:
        if not run_block_retry(seat, profile):
            log(f"additions block {seat} failed; continuing")
            stall("additions-block-failed", f"{seat} block failed; wave continues")

    save_state(phase="highlights")
    r = subprocess.run([sys.executable, str(SYS / "wide1_highlights.py")],
                       capture_output=True, text=True)
    log(f"highlights exit {r.returncode}: {(r.stdout or '')[-800:]} {(r.stderr or '')[-400:]}")
    subprocess.run([sys.executable, str(SYS / "wide1_metrics.py")],
                   capture_output=True, text=True)
    subprocess.run([sys.executable, str(SYS / "league.py"), "dashboard"],
                   capture_output=True, text=True)
    (RESULTS / "wide1.done").write_text(now() + "\n")
    save_state(phase="done", current_block=None)
    log("WAVE 1 COMPLETE")


if __name__ == "__main__":
    main()
