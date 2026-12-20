#!/usr/bin/env python3
"""Wave 0 census v3: probe-first, smoke in windows.

Phase A (immediate, serial): fixed-state probe60 for the six Ollama seats.
Contention with a live round-2 match is recorded per seat; latency is
interpreted with that flag. Cold load measured by unload+warm only when the
model is not serving a live match (checked via the match config); otherwise
deferred to Phase B.
Phase B (windows only, no live match godot): 400-tick smoke matches,
priority: unproven seats first (nemotron-lightning, qwen3-coder), then a
VL re-check at 400 ticks, then the round-2-proven seats.
"""
import json, math, os, re, statistics, subprocess, time, urllib.request
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
NB = SYS.parent / "neon-brass"
GODOT = SYS.parent / "tools/godot"
EVALDIR = SYS / "gemma-eval/halo-src/competition/neon_brass/halo_task"
ITEMS = SYS / "gemma-eval/eval_v2.jsonl"
OLLAMA = "http://127.0.0.1:11434"
OUT = SYS / "docs/wide"

OLLAMA_SEATS = [
    ("wide-gemma", "neon-brass-gemma"),
    ("wide-llama32", "llama3.2:3b"),
    ("wide-nemotron30", "nemotron-3-nano:30b"),
    ("wide-nemotron-lightning", "nemotron-3.5-lightning"),
    ("wide-qwen3-coder", "qwen3-coder"),
    ("wide-qwen35", "qwen3.5:9b"),
]
SMOKE_ORDER = ["wide-nemotron-lightning", "wide-qwen3-coder", "wide-vl30b",
               "wide-gemma", "wide-llama32", "wide-nemotron30", "wide-qwen35"]
MODELS = dict(OLLAMA_SEATS + [("wide-vl30b", "qwen3-vl-30b-a3b")])

def match_live():
    return subprocess.run(["pgrep", "-f", "cli_main.gd -- --match="],
                          capture_output=True).returncode == 0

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

def save(results):
    (OUT / "census.json").write_text(json.dumps(results, indent=1))

results = {}
if (OUT / "census.json").exists():
    results = json.loads((OUT / "census.json").read_text())

# ---- Phase A: probe60 for Ollama seats ----
for seat, model in OLLAMA_SEATS:
    e = results.get(seat, {"backend": "ollama", "model": model})
    if "probe60" in e and not e["probe60"].get("parse_error"):
        print(f"skip probe {seat}", flush=True); continue
    print(f"=== probe {seat} ({model}) ===", flush=True)
    live = live_match_models()
    e["match_live_at_probe_start"] = match_live()
    e["live_match_models"] = sorted(live)
    if model not in live:
        loaded = [m["name"] for m in ollama_ps()]
        if any(model.split(":")[0] in n for n in loaded):
            try: ollama_gen(model, 0)
            except Exception as ex: print("unload failed", ex, flush=True)
            time.sleep(3)
        try:
            wall, load_s = ollama_gen(model, "30m")
            e["cold_load_s"] = round(load_s, 2)
        except Exception as ex:
            e["error"] = f"warm failed: {ex}"; results[seat] = e; save(results); continue
    else:
        e["cold_load_s"] = e.get("cold_load_s")
        e["cold_load_note"] = "deferred: model serving a live match during probe"
    for m in ollama_ps():
        if model.split(":")[0] in m["name"]:
            e["footprint_vram_gb"] = round(m.get("size_vram", 0)/1e9, 2)
            e["ctx"] = m.get("context_length")
    out_jsonl = OUT / f"census-{seat}-eval60.jsonl"
    t0 = time.time()
    r = subprocess.run(["python3", "eval.py", "--backend", "openai", "--base-url", OLLAMA,
                        "--model", model, "--items", str(ITEMS), "--seeds", "0",
                        "--limit", "60", "--parallel", "1", "--out", str(out_jsonl)],
                       cwd=EVALDIR, capture_output=True, text=True, timeout=3600)
    wall = time.time() - t0
    e["probe_wall_s"] = round(wall, 1); e["probe_exit"] = r.returncode
    e["lat_mean_ms_wall"] = round(wall * 1000 / 60, 1)
    e["match_live_at_probe_end"] = match_live()
    m = re.search(r"agreement=([0-9.]+) valid_call_rate=([0-9.]+) clean_rate=([0-9.]+) parse_rate=([0-9.]+) plan_rate=([0-9.]+)", r.stderr)
    if m:
        e["probe60"] = {"agreement": float(m.group(1)), "valid_call_rate": float(m.group(2)),
                        "clean_rate": float(m.group(3)), "parse_rate": float(m.group(4)),
                        "plan_rate": float(m.group(5)), "items": 60, "seed": 0}
    else:
        e["probe60"] = {"parse_error": True, "stderr_tail": r.stderr.strip().splitlines()[-3:]}
    # per-item latency from out jsonl if present
    lats = []
    if out_jsonl.exists():
        for line in out_jsonl.read_text().splitlines():
            try: d = json.loads(line)
            except Exception: continue
            for k in ("latency_ms", "latency", "elapsed_ms", "ms", "wall_ms"):
                if isinstance(d.get(k), (int, float)): lats.append(d[k]); break
    if lats:
        e["lat_med_ms"] = round(statistics.median(lats), 1); e["lat_p90_ms"] = pct(lats, 0.9)
    print(seat, json.dumps(e.get("probe60")), "lat_mean", e["lat_mean_ms_wall"], flush=True)
    results[seat] = e; save(results)

# fix probe60 parse for the two llama-server seats from their stderr lines in census.json
for seat in ("wide-coder30b", "wide-vl30b"):
    e = results.get(seat, {})
    p = e.get("probe60", {})
    if p.get("parse_error"):
        m = re.search(r"agreement=([0-9.]+) valid_call_rate=([0-9.]+) clean_rate=([0-9.]+) parse_rate=([0-9.]+) plan_rate=([0-9.]+)",
                      " ".join(p.get("stderr_tail", [])))
        if m:
            e["probe60"] = {"agreement": float(m.group(1)), "valid_call_rate": float(m.group(2)),
                            "clean_rate": float(m.group(3)), "parse_rate": float(m.group(4)),
                            "plan_rate": float(m.group(5)), "items": 60, "seed": 0}
            results[seat] = e
save(results)
print("PHASE A DONE", flush=True)

# ---- Phase B: smoke matches in windows ----
def wait_window(tag, timeout=14400):
    t0 = time.time()
    while match_live():
        if time.time() - t0 > timeout:
            print(f"[{tag}] no window", flush=True); return False
        time.sleep(15)
    print(f"[{tag}] window after {int(time.time()-t0)}s", flush=True)
    return True

for seat in SMOKE_ORDER:
    e = results.get(seat, {})
    if e.get("smoke400"):
        print(f"skip smoke {seat}", flush=True); continue
    if not wait_window(seat + "/smoke400"):
        continue
    model = MODELS[seat]
    if e.get("backend") == "ollama" and e.get("cold_load_s") is None:
        try:
            ollama_gen(model, 0); time.sleep(3)
            wall, load_s = ollama_gen(model, "30m")
            e["cold_load_s"] = round(load_s, 2); e.pop("cold_load_note", None)
        except Exception as ex:
            print("cold load failed", ex, flush=True)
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
    }
    e["seatable"] = bool(decisions and valid_dec > 0)
    print(seat, json.dumps(e["smoke400"]), "seatable", e["seatable"], flush=True)
    results[seat] = e; save(results)

print("CENSUS3 DONE", flush=True)
