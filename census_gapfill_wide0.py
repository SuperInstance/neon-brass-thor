#!/usr/bin/env python3
"""Wave 0 census gap-fill v2 (guarded, priority-ordered, resumable).
Order: (1) probe60 unproven seats, (2) smoke400 unproven + VL re-check,
(3) cold-loads for league-proven seats, (4) probe60 proven seats,
(5) smoke400 proven seats. League-strict guard for probes/cold-loads
(redteam-drill overlaps counted, not blocking); smoke400 requires a
sustained all-clear window (one match at a time)."""
import json, math, os, re, statistics, subprocess, time, urllib.request
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
NB = SYS.parent / "neon-brass"
GODOT = SYS.parent / "tools/godot"
EVALDIR = SYS / "gemma-eval/halo-src/competition/neon_brass/halo_task"
ITEMS = SYS / "gemma-eval/eval_v2.jsonl"
OLLAMA = "http://127.0.0.1:11434"
OUT = SYS / "docs/wide"
LOG = SYS / "results/census-wide0-gapfill.log"

UNPROVEN = [("wide-nemotron-lightning", "nemotron-3.5-lightning"),
            ("wide-qwen3-coder", "qwen3-coder")]
PROVEN = [("wide-gemma", "neon-brass-gemma"),
          ("wide-llama32", "llama3.2:3b"),
          ("wide-nemotron30", "nemotron-3-nano:30b"),
          ("wide-qwen35", "qwen3.5:9b")]
MODELS = dict(UNPROVEN + PROVEN + [("wide-vl30b", "qwen3-vl-30b-a3b"),
                                   ("wide-coder30b", "Qwen3-Coder-30B-A3B-Instruct")])

def log(*a):
    msg = time.strftime("%FT%TZ", time.gmtime()) + " " + " ".join(str(x) for x in a)
    print(msg, flush=True)
    with open(LOG, "a") as f: f.write(msg + "\n")

def match_live():
    return subprocess.run(["pgrep", "-f", "cli_main.gd -- --match="],
                          capture_output=True).returncode == 0

def league_live():
    out = subprocess.run(["pgrep", "-af", "cli_main.gd -- --match="],
                         capture_output=True, text=True).stdout
    if "/results/batches/" not in out:
        return False
    # Scripted-only league matches have no LLM decisions to contaminate
    # (scripted latency/cost_ticks are 0): probes may run during them.
    for m in re.finditer(r"--match=(\S+)", out):
        if "/results/batches/" not in m.group(1):
            continue
        try:
            cfg = json.loads(Path(m.group(1)).read_text())
            if any(p.get("controller", {}).get("type") == "llm" for p in cfg.get("players", [])):
                return True
        except Exception:
            return True
    return False

def live_match_models():
    out = subprocess.run(["pgrep", "-af", "cli_main.gd -- --match="],
                         capture_output=True, text=True).stdout
    models = set()
    for m in re.finditer(r"--match=(\S+)", out):
        try:
            cfg = json.loads(Path(m.group(1)).read_text())
            for p in cfg.get("players", []):
                c = p.get("controller", {})
                if c.get("model"): models.add(c["model"])
        except Exception:
            pass
    return models

def wait_clear(tag, timeout=6*3600, sustained=0, league_only=False):
    t0 = time.time(); clear_since = None
    while True:
        live = league_live() if league_only else match_live()
        if live:
            clear_since = None
            if time.time() - t0 > timeout:
                log(tag, "no window in", timeout); return False
            time.sleep(0.15 if league_only else 0.7)
        else:
            if clear_since is None: clear_since = time.time()
            if time.time() - clear_since >= sustained: return True
            time.sleep(2)

def ollama_ps():
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/ps", timeout=10) as r:
            return json.loads(r.read())["models"]
    except Exception:
        return []

def ollama_gen(model, keep_alive):
    body = json.dumps({"model": model, "prompt": "OK", "stream": False,
                       "keep_alive": keep_alive}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read())
    return time.time() - t0, d.get("load_duration", 0) / 1e9

def pct(v, q):
    if not v: return None
    s = sorted(v); k = (len(s)-1)*q; f = math.floor(k); c = math.ceil(k)
    return round(s[int(k)] if f == c else s[f]*(c-k)+s[c]*(k-f), 1)

results = {}
if (OUT / "census.json").exists():
    results = json.loads((OUT / "census.json").read_text())

def save():
    (OUT / "census.json").write_text(json.dumps(results, indent=1))

for seat in ("wide-coder30b", "wide-vl30b"):
    e = results.get(seat, {})
    p = e.get("probe60", {})
    if p.get("parse_error"):
        m = re.search(r"agreement=([0-9.]+) valid_call_rate=([0-9.]+) clean_rate=([0-9.]+) parse_rate=([0-9.]+) plan_rate=([0-9.]+)",
                      " ".join(p.get("stderr_tail", [])))
        if m:
            e["probe60"] = {"agreement": float(m.group(1)), "valid_call_rate": float(m.group(2)),
                            "clean_rate": float(m.group(3)), "parse_rate": float(m.group(4)),
                            "plan_rate": float(m.group(5)), "items": 60, "seed": 0,
                            "note": "recovered from stored stderr line; original run flagged parse_error on stdout JSON"}
            results[seat] = e
save()

items = [l for l in ITEMS.read_text().splitlines() if l.strip()][:60]
itemdir = SYS / "results/census-items60"; itemdir.mkdir(exist_ok=True)
for i, l in enumerate(items):
    (itemdir / f"item{i:02d}.jsonl").write_text(l + "\n")

initial_loaded = {m["name"].split(":")[0] for m in ollama_ps()}
log("gapfill v2 start; initially loaded:", sorted(initial_loaded))

def coldload(seat, model):
    e = results.get(seat, {"backend": "ollama", "model": model})
    if e.get("cold_load_s") is not None:
        # still capture footprint if the model happens to be loaded
        for m in ollama_ps():
            if model.split(":")[0] in m["name"]:
                e["footprint_vram_gb"] = round(m.get("size_vram", 0)/1e9, 2)
                e["ctx"] = m.get("context_length")
                results[seat] = e; save()
        log("skip coldload", seat); return
    if model in live_match_models():
        log(seat, "coldload deferred: model in live match"); return
    if not wait_clear(seat + "/coldload", 3600, sustained=15, league_only=True):
        return
    loaded = [m["name"] for m in ollama_ps()]
    if any(model.split(":")[0] in n for n in loaded):
        try: ollama_gen(model, 0)
        except Exception as ex: log("unload failed", ex)
        time.sleep(3)
    try:
        wall, load_s = ollama_gen(model, "30m")
        e["cold_load_s"] = round(load_s, 2)
        e["cold_load_wall_s"] = round(wall, 1)
        log(seat, "cold_load_s", e["cold_load_s"], "wall", e["cold_load_wall_s"])
    except Exception as ex:
        e["cold_load_error"] = str(ex)[:200]; log(seat, "warm failed", ex)
    for m in ollama_ps():
        if model.split(":")[0] in m["name"]:
            e["footprint_vram_gb"] = round(m.get("size_vram", 0)/1e9, 2)
            e["ctx"] = m.get("context_length")
    results[seat] = e; save()

def probe(seat, model, chunk=None):
    e = results.get(seat, {"backend": "ollama", "model": model})
    if e.get("probe60") and not e["probe60"].get("parse_error") and e["probe60"].get("items", 0) >= 60:
        log("skip probe", seat); return True
    log("=== probe", seat, model, "chunk", chunk)
    coldload(seat, model)
    e = results.get(seat, e)
    out_jsonl = OUT / f"census-{seat}-eval60.jsonl"
    done_ids = set()
    if out_jsonl.exists():
        for line in out_jsonl.read_text().splitlines():
            try: done_ids.add(json.loads(line)["id"])
            except Exception: pass
    lats = e.get("probe_item_wall_ms", [])
    overlaps = e.get("probe_drill_overlaps", 0)
    gaps_waited = 0
    t_start = time.time()
    done_now = 0
    for i in range(60):
        if chunk is not None and done_now >= chunk: break
        item_id = json.loads(items[i]).get("id", f"item{i}")
        if item_id in done_ids: continue
        t0 = time.time()
        if not wait_clear(f"{seat}/item{i}", league_only=True):
            break
        gaps_waited += time.time() - t0
        tmp_out = itemdir / f"{seat}-item{i:02d}.out.jsonl"
        t1 = time.time()
        r = subprocess.run(["python3", "eval.py", "--backend", "openai", "--base-url", OLLAMA,
                            "--model", model, "--items", str(itemdir / f"item{i:02d}.jsonl"),
                            "--seeds", "0", "--parallel", "1", "--out", str(tmp_out)],
                           cwd=EVALDIR, capture_output=True, text=True, timeout=1200)
        lats.append(round((time.time() - t1) * 1000, 1))
        if match_live(): overlaps += 1
        if tmp_out.exists():
            with open(out_jsonl, "a") as f: f.write(tmp_out.read_text())
            done_now += 1
        if i % 10 == 0: log(seat, "item", i, "wall_ms", lats[-1])
    e["probe_item_wall_ms"] = lats
    e["probe_drill_overlaps"] = overlaps
    e["probe_gap_wait_s"] = round(e.get("probe_gap_wait_s", 0) + gaps_waited, 1)
    e["probe_wall_s"] = round(e.get("probe_wall_s", 0) + (time.time() - t_start), 1)
    rows = []
    if out_jsonl.exists():
        for line in out_jsonl.read_text().splitlines():
            try: rows.append(json.loads(line))
            except Exception: pass
    if rows:
        n = len(rows)
        e["probe60"] = {
            "items": n, "seed": 0,
            "agreement": round(sum(r.get("agreement", 0) for r in rows)/n, 4),
            "valid_call_rate": round(sum(r.get("n_valid", 0) for r in rows)/max(1, sum(r.get("n_calls", 0) for r in rows)), 4),
            "clean_rate": round(sum(1 for r in rows if not r.get("errors"))/n, 4),
            "parse_rate": round(sum(1 for r in rows if r.get("parsed"))/n, 4),
            "plan_rate": round(sum(1 for r in rows if r.get("plan"))/n, 4),
            "guarded": True,
            "note": "per-item league-guarded run; item wall includes eval.py startup (~0.3-0.5 s); drill overlaps counted in probe_drill_overlaps",
        }
        e["lat_med_ms_probe"] = round(statistics.median(lats), 1) if lats else None
        e["lat_p90_ms_probe"] = pct(lats, 0.9)
    log(seat, json.dumps(e.get("probe60")))
    for m in ollama_ps():
        if model.split(":")[0] in m["name"]:
            e["footprint_vram_gb"] = round(m.get("size_vram", 0)/1e9, 2)
            e["ctx"] = m.get("context_length")
    results[seat] = e; save()
    if model.split(":")[0] not in initial_loaded and model not in live_match_models():
        try: ollama_gen(model, 0); log(seat, "unloaded (restore)")
        except Exception: pass
    return bool(e.get("probe60") and e["probe60"].get("items", 0) >= 60)

def smoke(seat, timeout=6*3600):
    e = results.get(seat, {})
    if e.get("smoke400"):
        log("skip smoke", seat); return True
    if not wait_clear(seat + "/smoke400", timeout=timeout, sustained=30):
        return False
    model = MODELS[seat]
    if e.get("backend") == "ollama":
        coldload(seat, model)
        e = results.get(seat, e)
    env = dict(os.environ); env["GODOT"] = str(GODOT)
    env["PATH"] = f"{GODOT.parent}:{env.get('PATH','')}"
    batch = f"wide0-smoke400-{seat}"
    t0 = time.time()
    r = subprocess.run(["python3", "harness/profiles.py", "league", seat, "scripted:easy",
                        "--dir", str(SYS / "profiles"), "--seeds", "1", "--max-ticks", "400",
                        "--ruleset", "v2", "--parallel", "1", "--batch-id", batch,
                        "--out", str(SYS / "results/batches")],
                       cwd=NB, env=env, capture_output=True, text=True, timeout=3600)
    bdir = SYS / "results/batches" / batch
    lats, cmds, rej, timeouts, decisions, valid_dec = [], 0, 0, 0, 0, 0
    errs = []
    for f in sorted(bdir.glob("*.jsonl")) if bdir.exists() else []:
        for line in f.read_text().splitlines():
            try: d = json.loads(line)
            except Exception: continue
            if d.get("type") != "decision" or d.get("controller") != "llm": continue
            decisions += 1; lats.append(d.get("latency_ms", 0))
            if d.get("timed_out"): timeouts += 1
            ok_any = False
            for res in d.get("results", []):
                cmds += 1
                if res.get("ok"): ok_any = True
                else: rej += 1
            if ok_any: valid_dec += 1
            raw = d.get("raw") or {}
            if raw.get("error"): errs.append(str(raw["error"])[:120])
    e["smoke400"] = {
        "wall_s": round(time.time() - t0, 1), "exit": r.returncode,
        "decisions": decisions, "commands": cmds,
        "lat_med_ms": round(statistics.median(lats), 1) if lats else None,
        "lat_p90_ms": pct(lats, 0.9),
        "rej_rate": round(rej/cmds, 3) if cmds else None,
        "valid_decision_rate": round(valid_dec/decisions, 3) if decisions else None,
        "timeouts": timeouts, "sample_errors": errs[:3],
        "overlap_match_started": match_live(),
        "stderr_tail": r.stderr.strip().splitlines()[-3:],
    }
    e["seatable"] = bool(decisions and valid_dec > 0)
    log(seat, json.dumps(e["smoke400"]), "seatable", e["seatable"])
    results[seat] = e; save()
    return True

# Interleave: smoke attempts (bounded wait) alternate with probe chunks,
# so roster-critical smoke verdicts are not starved by probe completion.
CRITICAL_SMOKES = ["wide-nemotron-lightning", "wide-qwen3-coder", "wide-vl30b"]
for _round in range(24):
    smokes_done = all(results.get(s, {}).get("smoke400") for s in CRITICAL_SMOKES)
    probes_done = all(results.get(s, {}).get("probe60", {}).get("items", 0) >= 60 for s, _ in UNPROVEN)
    if smokes_done and probes_done: break
    for seat in CRITICAL_SMOKES:
        if not results.get(seat, {}).get("smoke400"):
            smoke(seat, timeout=300)
            break
    for seat, model in UNPROVEN:
        if results.get(seat, {}).get("probe60", {}).get("items", 0) < 60:
            probe(seat, model, chunk=10)
            break
    log("interleave round", _round, "done")
log("PHASE 1-2 DONE (unproven probes + critical smokes)")
for seat, model in PROVEN: coldload(seat, model)
log("PHASE 3 DONE (proven cold-loads)")
for seat, model in PROVEN: probe(seat, model)
log("PHASE 4 DONE (proven probes)")
for seat, model in PROVEN: smoke(seat)
log("GAPFILL V2 DONE")
