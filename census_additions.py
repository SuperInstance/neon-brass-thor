#!/usr/bin/env python3
"""Wide census additions: seatability census for newly acquired player models.

Per seat (download order, resumable): Ollama import for HF GGUF seats,
cold load + footprint, chunked probe60 (12 chunks x 5 items from
eval_v2.jsonl, seed 0, authors' eval.py unmodified; scores aggregated
from per-item rows with score.py's exact math; per-chunk backend seconds
give latency med/p90), then a 400-tick smoke vs scripted:easy in an
all-clear window. Writes docs/wide/census-additions.json after every
seat and regenerates census-additions.md. Pushes are done by the
coordinating agent via the Oracle gh API route (Thor gh token is dead).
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
ACQ = SYS / "results/wide-acquire"
DLDIR = SYS.parent / "downloads/wide-acquire"
LOG = ACQ / "census-additions.log"
CENSUS = OUT / "census-additions.json"

# seat, ollama model, hf gguf file (None = registry pull)
SEATS = [
    ("wide-xlam3b", "xlam-2-3b-fc-r", "xLAM-2-3B-fc-r-Q4_K_M.gguf"),
    ("wide-smollm3", "smollm3", "SmolLM3-Q4_K_M.gguf"),  # Ollama library 404; ggml-org GGUF import
    ("wide-phi4mini", "phi4-mini", None),
    ("wide-qwen3-4b", "qwen3:4b", None),
    ("wide-gemma-v2d", "neon-brass-gemma-v2d", "neon-brass-e2b-sft-v2d_q4_0.gguf"),
    ("wide-gemma-v2f", "neon-brass-gemma-v2f", "neon-brass-e2b-sft-v2f-c360_q4_0.gguf"),
    ("wide-gemma3-4b", "gemma3:4b", None),
    ("wide-llama31-8b", "llama3.1:8b", None),
    ("wide-qwen3-8b", "qwen3:8b", None),
    ("wide-deepseek-r1-8b", "deepseek-r1:8b", None),
]
MODELS = {s: m for s, m, _ in SEATS}

def log(*a):
    msg = time.strftime("%FT%TZ", time.gmtime()) + " " + " ".join(str(x) for x in a)
    print(msg, flush=True)
    with open(LOG, "a") as f:
        f.write(msg + "\n")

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
                if c.get("model"):
                    models.add(c["model"])
        except Exception:
            pass
    return models

def league_live():
    """True if a league batch match with an LLM seat is live (probe guard)."""
    out = subprocess.run(["pgrep", "-af", "cli_main.gd -- --match="],
                         capture_output=True, text=True).stdout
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

def gapfill_model():
    """Model the Wave 0 gapfill runner is currently probing (protected)."""
    try:
        tail = (SYS / "results/census-wide0-gapfill.log").read_text().splitlines()[-30:]
    except Exception:
        return None
    for line in reversed(tail):
        m = re.search(r"probe (wide-\S+) (\S+)", line)
        if m:
            return m.group(2)
    return None

def ollama_ps():
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/ps", timeout=10) as r:
            return json.loads(r.read())["models"]
    except Exception:
        return []

def ollama_tags():
    with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=30) as r:
        return {m["name"]: m for m in json.loads(r.read())["models"]}

def ollama_gen(model, keep_alive):
    body = json.dumps({"model": model, "prompt": "OK", "stream": False,
                       "keep_alive": keep_alive}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1200) as r:
        d = json.loads(r.read())
    return time.time() - t0, d.get("load_duration", 0) / 1e9

def mem_avail_gb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1e6
    return 0.0

def pct(v, q):
    if not v:
        return None
    s = sorted(v); k = (len(s) - 1) * q; f = math.floor(k); c = math.ceil(k)
    return round(s[int(k)] if f == c else s[f] * (c - k) + s[c] * (k - f), 1)

def aggregate(rows):
    """score.py aggregate(), replicated exactly (authors' math)."""
    n = max(len(rows), 1)
    calls = sum(r["n_calls"] for r in rows)
    errs = {}
    for r in rows:
        for e in r["errors"]:
            k = e.split(":")[0]
            errs[k] = errs.get(k, 0) + 1
    return {
        "items": len(rows),
        "agreement": round(sum(r["agreement"] for r in rows) / n, 4),
        "valid_call_rate": round(sum(r["n_valid"] for r in rows) / max(calls, 1), 4),
        "clean_rate": round(sum(1 for r in rows if r["parsed"] and r["n_valid"] == r["n_calls"]) / n, 4),
        "parse_rate": round(sum(1 for r in rows if r["parsed"]) / n, 4),
        "plan_rate": round(sum(1 for r in rows if r["plan"]) / n, 4),
        "errors": dict(sorted(errs.items(), key=lambda kv: -kv[1])),
    }

def save(results):
    CENSUS.write_text(json.dumps(results, indent=1))
    write_md(results)

def write_md(results):
    dl = {}
    try:
        dl = json.loads((ACQ / "downloads.json").read_text())
    except Exception:
        pass
    total_gb = sum(v.get("bytes", 0) for v in dl.values() if v.get("verified")) / 1e9
    lines = [
        "# Wide census additions — newly acquired player models",
        "",
        "Model-acquisition track of the wide experimentation programme (Casey,",
        "2026-12-19: \"Keep going strong download other models that might be",
        "awesome for this too\"). Method mirrors Wave 0: fixed-state probe60",
        "(60 items from `eval_v2.jsonl`, seed 0, authors' `eval.py` unmodified,",
        "run as 12 chunks of 5 so per-chunk backend seconds give a latency",
        "median/p90; scores aggregated from per-item rows with `score.py`'s",
        "exact math) plus a 400-tick smoke match vs `scripted:easy` (ruleset",
        "v2) in a match-free window. A seat is *seatable* if its smoke shows",
        "real decisions with at least one accepted command. Footprint is",
        "Ollama `size_vram` when loaded; cold load is Ollama `load_duration`",
        "after unload. Downloads were serial, smallest first, digest/sha256",
        f"verified before use. Running total: **{total_gb:.2f} GB of the 40 GB cap**.",
        "",
        "| Seat | Model | Size GB | Digest/sha256 | Footprint GiB | Cold load s | Probe60 agree/valid/parse/plan | Probe lat med/p90 ms | Smoke rej % | Valid-dec % | Seatable? | Verdict |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for seat, model, _ in SEATS:
        e = results.get(seat)
        d = dl.get(seat, {})
        size = f"{d['bytes']/1e9:.2f}" if d.get("bytes") else "—"
        dig = (d.get("digest") or d.get("sha256") or "—")
        dig = dig.replace("sha256:", "")[:12] if dig != "—" else "—"
        if not e:
            lines.append(f"| {seat} | {model} | {size} | {dig} | — | — | pending | — | — | — | pending | census pending |")
            continue
        p = e.get("probe60", {})
        probe = (f"{p['agreement']:.3f}/{p['valid_call_rate']:.3f}/{p['parse_rate']:.3f}/{p['plan_rate']:.3f}"
                 if p and "agreement" in p else "—")
        lat = (f"{e['probe_lat_med_ms']:.0f}/{e['probe_lat_p90_ms']:.0f}"
               if e.get("probe_lat_med_ms") else "—")
        sm = e.get("smoke400", {})
        rej = f"{sm['rej_rate']*100:.1f}" if sm.get("rej_rate") is not None else "—"
        vd = f"{sm['valid_decision_rate']*100:.1f}" if sm.get("valid_decision_rate") is not None else "—"
        seatable = {True: "**Yes**", False: "**No**", None: "pending"}[e.get("seatable")]
        lines.append(
            f"| {seat} | {model} | {size} | {dig} | {e.get('footprint_vram_gb','—')} | "
            f"{e.get('cold_load_s','—')} | {probe} | {lat} | {rej} | {vd} | {seatable} | {e.get('verdict','—')} |")
    lines += ["", "## Evidence and negatives", ""]
    for seat, model, _ in SEATS:
        e = results.get(seat)
        if not e:
            lines.append(f"- **{seat}**: census pending.")
            continue
        lines.append(f"- **{seat}** ({model}): {e.get('seatable_basis','')}")
        for err in e.get("smoke400", {}).get("sample_errors", [])[:2]:
            lines.append(f"  - smoke error: `{err}`")
        if e.get("negative_evidence"):
            lines.append(f"  - evidence: `{e['negative_evidence']}`")
    lines += ["", "Machine-readable record: `census-additions.json` (same schema family as",
              "Wave 0 `census.json`). Per-item probe rows: `census-additions-<seat>-eval60.jsonl`.",
              "Smoke batches: `system/results/batches/wide-add-smoke400-<seat>/`.", ""]
    (OUT / "census-additions.md").write_text("\n".join(lines))

def ensure_import(seat, model, gguf):
    tags = ollama_tags()
    if any(n == model or n == model + ":latest" for n in tags):
        return tags.get(model) or tags.get(model + ":latest")
    mf = ACQ / f"Modelfile.{seat}"
    mf.write_text(f"FROM {DLDIR / gguf}\n")
    log(seat, "ollama create", model, "from", gguf)
    r = subprocess.run(["ollama", "create", model, "-f", str(mf)],
                       capture_output=True, text=True, timeout=1800)
    log(seat, "create exit", r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] )
    tags = ollama_tags()
    return tags.get(model) or tags.get(model + ":latest")

def ram_guard(seat, model, need_gb):
    """Free RAM by unloading idle Ollama models (never live/gapfill models)."""
    avail = mem_avail_gb()
    if avail >= need_gb + 3:
        return
    protected = set(live_match_models())
    gf = gapfill_model()
    if gf:
        protected.add(gf)
    protected.add(model)
    for m in ollama_ps():
        name = m["name"]
        if any(name.startswith(p.split(":")[0]) or p.startswith(name.split(":")[0]) for p in protected):
            continue
        log(seat, f"RAM guard: unloading idle {name} (avail {avail:.1f}G, need {need_gb:.1f}G)")
        try:
            ollama_gen(name, 0)
        except Exception as ex:
            log(seat, "unload failed", name, ex)
        time.sleep(3)
        avail = mem_avail_gb()
        if avail >= need_gb + 3:
            break

def wait_league_clear(tag, timeout=1800):
    t0 = time.time()
    while league_live():
        if time.time() - t0 > timeout:
            log(tag, "league guard timeout; proceeding flagged")
            return False
        time.sleep(20)
    return True

def wait_window(tag, timeout=2700):
    t0 = time.time()
    while match_live():
        if time.time() - t0 > timeout:
            log(tag, "no all-clear window in", timeout)
            return False
        time.sleep(15)
    log(tag, "window after", int(time.time() - t0), "s")
    return True

def probe60(seat, model, e):
    items = [json.loads(l) for l in ITEMS.read_text().splitlines() if l.strip()][:60]
    chunkdir = ACQ / f"probe-{seat}"
    chunkdir.mkdir(exist_ok=True)
    rows, chunk_lats = [], []
    e["match_live_at_probe_start"] = match_live()
    e["league_clear_at_probe_start"] = wait_league_clear(seat + "/probe60")
    t_all = time.time()
    for ci in range(12):
        chunk = items[ci * 5:(ci + 1) * 5]
        cf = chunkdir / f"chunk{ci}.jsonl"
        cf.write_text("\n".join(json.dumps(x) for x in chunk) + "\n")
        of = chunkdir / f"chunk{ci}-out.jsonl"
        r = subprocess.run(["python3", "eval.py", "--backend", "openai", "--base-url", OLLAMA,
                            "--model", model, "--items", str(cf), "--seeds", "0",
                            "--limit", "5", "--parallel", "1", "--out", str(of)],
                           cwd=EVALDIR, capture_output=True, text=True, timeout=3600)
        secs = None
        try:
            summary = json.loads(r.stdout)
            secs = summary["per_seed"]["0"]["seconds"]
        except Exception:
            log(seat, "chunk", ci, "stdout parse failed", r.stderr.strip().splitlines()[-2:])
        if secs is not None:
            chunk_lats.append(secs * 1000 / 5)
        if of.exists():
            rows += [json.loads(l) for l in of.read_text().splitlines() if l.strip()]
        log(seat, "chunk", ci, "exit", r.returncode, "secs", secs, "rows", len(rows))
    e["probe_wall_s"] = round(time.time() - t_all, 1)
    e["match_live_at_probe_end"] = match_live()
    if rows:
        agg = aggregate(rows)
        agg["seed"] = 0
        agg["chunks"] = "12x5"
        e["probe60"] = agg
        out_jsonl = OUT / f"census-additions-{seat}-eval60.jsonl"
        out_jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    if chunk_lats:
        e["probe_lat_med_ms"] = round(statistics.median(chunk_lats), 1)
        e["probe_lat_p90_ms"] = pct(chunk_lats, 0.9)
        e["probe_chunk_lats_ms"] = [round(x, 1) for x in chunk_lats]
    log(seat, "probe60", json.dumps(e.get("probe60")), "lat_med", e.get("probe_lat_med_ms"))

def smoke400(seat, model, e):
    if not wait_window(seat + "/smoke400"):
        e["smoke400"] = {"pending": "no all-clear window"}
        return False
    env = dict(os.environ)
    env["GODOT"] = str(GODOT)
    env["PATH"] = f"{GODOT.parent}:{env.get('PATH','')}"
    batch = f"wide-add-smoke400-{seat}"
    t0 = time.time()
    r = subprocess.run(["python3", "harness/profiles.py", "league", seat, "scripted:easy",
                        "--dir", str(SYS / "profiles"), "--seeds", "1", "--max-ticks", "400",
                        "--ruleset", "v2", "--parallel", "1", "--batch-id", batch,
                        "--out", str(SYS / "results/batches")],
                       cwd=NB, env=env, capture_output=True, text=True, timeout=3600)
    bdir = SYS / "results/batches" / batch
    lats, cmds, rej, timeouts, decisions, valid_dec = [], 0, 0, 0, 0, 0
    errs, evidence = [], None
    for f in sorted(bdir.glob("*.jsonl")) if bdir.exists() else []:
        for line in f.read_text().splitlines():
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("type") != "decision" or d.get("controller") != "llm":
                continue
            decisions += 1
            lats.append(d.get("latency_ms", 0))
            if d.get("timed_out"):
                timeouts += 1
            ok_any = False
            for res in d.get("results", []):
                cmds += 1
                if res.get("ok"):
                    ok_any = True
                else:
                    rej += 1
                    if evidence is None:
                        evidence = json.dumps(res)[:200]
            if ok_any:
                valid_dec += 1
            raw = d.get("raw") or {}
            if raw.get("error"):
                errs.append(str(raw["error"])[:160])
                if evidence is None:
                    evidence = str(raw["error"])[:200]
    e["smoke400"] = {
        "wall_s": round(time.time() - t0, 1), "exit": r.returncode,
        "decisions": decisions, "commands": cmds,
        "lat_med_ms": round(statistics.median(lats), 1) if lats else None,
        "lat_p90_ms": pct(lats, 0.9),
        "rej_rate": round(rej / cmds, 3) if cmds else None,
        "valid_decision_rate": round(valid_dec / decisions, 3) if decisions else None,
        "timeouts": timeouts, "sample_errors": errs[:3],
        "stderr_tail": r.stderr.strip().splitlines()[-3:],
        "overlap_match_started": match_live(),
    }
    e["seatable"] = bool(decisions and valid_dec > 0)
    e["seatable_basis"] = (f"smoke400 vs scripted:easy: {decisions} decisions, {cmds} commands, "
                           f"{valid_dec} valid decisions, {timeouts} timeouts")
    if not e["seatable"] and evidence:
        e["negative_evidence"] = evidence
    log(seat, "smoke400", json.dumps(e["smoke400"]), "seatable", e["seatable"])
    return True

def verdict(e):
    if e.get("seatable") is None:
        return "census pending"
    p = e.get("probe60", {})
    sm = e.get("smoke400", {})
    if not e["seatable"]:
        return "not seatable — see evidence"
    if (sm.get("rej_rate") or 1) > 0.6:
        return "seatable, marginal (high rejection)"
    if p.get("agreement", 0) >= 0.2:
        return "seatable, strong probe agreement"
    return "seatable"

def main():
    results = {}
    if CENSUS.exists():
        results = json.loads(CENSUS.read_text())
    dl = {}
    if (ACQ / "downloads.json").exists():
        dl = json.loads((ACQ / "downloads.json").read_text())
    pending_smoke = []
    for seat, model, gguf in SEATS:
        e = results.get(seat, {})
        if e.get("seatable") is not None and e.get("probe60"):
            log(seat, "already complete, skip")
            continue
        d = dl.get(seat, {})
        if not d.get("verified"):
            log(seat, "download not verified yet, skip this pass")
            continue
        log("===", seat, model)
        e.update({"backend": "ollama", "model": model,
                  "download": d, "window_open_utc": time.strftime("%FT%TZ", time.gmtime())})
        if gguf:
            tag = ensure_import(seat, model, gguf)
            if not tag:
                e["seatable"] = False
                e["seatable_basis"] = "Ollama import of GGUF failed"
                e["negative_evidence"] = "ollama create failed; see census-additions.log"
                e["verdict"] = verdict(e)
                results[seat] = e; save(results); continue
            e["ollama_digest"] = tag["digest"]
            e["ollama_bytes"] = tag["size"]
        # cold load + footprint
        need_gb = d.get("bytes", 3e9) / 1e9
        ram_guard(seat, model, need_gb)
        try:
            loaded = [m["name"] for m in ollama_ps()]
            if any(model.split(":")[0] in n for n in loaded):
                ollama_gen(model, 0); time.sleep(3)
            wall, load_s = ollama_gen(model, "30m")
            e["cold_load_s"] = round(load_s, 2)
            e["cold_load_wall_s"] = round(wall, 2)
        except Exception as ex:
            e["error"] = f"warm failed: {ex}"
            e["seatable"] = False
            e["seatable_basis"] = f"model failed to load: {ex}"
            e["negative_evidence"] = str(ex)[:200]
            e["verdict"] = verdict(e)
            results[seat] = e; save(results); continue
        for m in ollama_ps():
            if model.split(":")[0] in m["name"]:
                e["footprint_vram_gb"] = round(m.get("size_vram", 0) / 1e9, 2)
                e["ctx"] = m.get("context_length")
        log(seat, "cold_load", e.get("cold_load_s"), "footprint", e.get("footprint_vram_gb"))
        if not e.get("probe60"):
            probe60(seat, model, e)
            results[seat] = e; save(results)
            log(seat, "PUSH-READY probe")
        if not smoke400(seat, model, e):
            pending_smoke.append(seat)
        e["verdict"] = verdict(e)
        results[seat] = e; save(results)
        log(seat, "PUSH-READY seatable=", e.get("seatable"))
    for seat in pending_smoke:
        e = results[seat]
        log("retry smoke", seat)
        if smoke400(seat, MODELS[seat], e):
            e["verdict"] = verdict(e)
            results[seat] = e; save(results)
            log(seat, "PUSH-READY seatable=", e.get("seatable"))
    log("CENSUS-ADDITIONS DONE")

if __name__ == "__main__":
    main()
