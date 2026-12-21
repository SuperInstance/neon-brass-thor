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

# seat, model id, hf gguf file (None = registry pull), backend, port
# Function-calling specialists serve via llama-server --jinja: xLAM's
# Ollama import emits prose, not calls (evidenced); llama-server is the
# route the task allows and Wave 0 used for its 30B seats.
SEATS = [
    ("wide-xlam3b", "xlam-2-3b-fc-r", "xLAM-2-3B-fc-r-Q4_K_M.gguf", "llamaserver", 18081),
    ("wide-hammer3b", "hammer2.1-3b", "hammer2.1-3b-q4_k_m.gguf", "llamaserver", 18082),
    ("wide-smollm3", "smollm3", "SmolLM3-Q4_K_M.gguf", "ollama", None),  # Ollama library 404; ggml-org GGUF import
    ("wide-phi4mini", "phi4-mini", None, "ollama", None),
    ("wide-qwen3-4b", "qwen3:4b", None, "ollama", None),
    ("wide-gemma-v2d", "neon-brass-gemma-v2d", "neon-brass-e2b-sft-v2d_q4_0.gguf", "ollama", None),
    ("wide-gemma-v2f", "neon-brass-gemma-v2f", "neon-brass-e2b-sft-v2f-c360_q4_0.gguf", "ollama", None),
    ("wide-gemma3-4b", "gemma3:4b", None, "ollama", None),
    ("wide-llama31-8b", "llama3.1:8b", None, "ollama", None),
    ("wide-qwen3-8b", "qwen3:8b", None, "ollama", None),
    ("wide-deepseek-r1-8b", "deepseek-r1:8b", None, "ollama", None),
]
MODELS = {s: m for s, m, _, _, _ in SEATS}
LLAMA_BIN = Path.home() / "llama.cpp/build/bin/llama-server"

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
        "v2) in a sustained all-clear window. Probes and smokes run under the",
        "Wave 0 gapfill guard (fast polling, scripted-only matches exempt for",
        "probes, 30 s sustained clear for smokes) because the round-2 league",
        "hands off matches sub-second; contended chunks are flagged and",
        "excluded from latency medians when enough clean chunks exist.",
        "Serving paths are recorded per seat: probe60 is Ollama's",
        "OpenAI-compat endpoint via eval.py (max_tokens 384); smokes use the",
        "game harness's native Ollama /api/chat (thinking on by default when",
        "the model supports it). A reasoning model that fails think-on is",
        "retried with `think: false` before any negative verdict, and an",
        "empty-reply probe signature triggers a native think-off diagnostic.",
        "A seat is *seatable* if its smoke shows",
        "real decisions with at least one accepted command. Footprint is",
        "Ollama `size_vram` when loaded; cold load is Ollama `load_duration`",
        "after unload. Downloads were serial, smallest first, digest/sha256",
        f"verified before use. Running total: **{total_gb:.2f} GB of the 40 GB cap**.",
        "",
        "| Seat | Model | Size GB | Digest/sha256 | Footprint GiB | Cold load s | Probe60 agree/valid/parse/plan | Probe lat med/p90 ms | Smoke rej % | Valid-dec % | Seatable? | Verdict |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for seat, model, _, _, _ in SEATS:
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
            f"| {seat} | {model} | {size} | {dig} | {e.get('footprint_vram_gb', e.get('footprint_rss_gb','—'))} | "
            f"{e.get('cold_load_s','—')} | {probe} | {lat} | {rej} | {vd} | {seatable} | {e.get('verdict','—')} |")
    lines += ["", "## Evidence and negatives", ""]
    for seat, model, _, _, _ in SEATS:
        e = results.get(seat)
        if not e:
            lines.append(f"- **{seat}**: census pending.")
            continue
        lines.append(f"- **{seat}** ({model}): {e.get('seatable_basis','')}")
        lines.append(f"  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, "
                     f"enable_thinking=false requested); smoke = harness native Ollama /api/chat "
                     f"(think {'supported, default on' if e.get('think_supported') else 'not supported'}); "
                     f"capabilities {e.get('capabilities')}; probe latency basis: {e.get('probe_lat_basis','—')}")
        if e.get("probe_empty_rate") is not None:
            lines.append(f"  - probe empty-reply rate: {e['probe_empty_rate']}")
        if e.get("diag_thinkoff"):
            dg = e["diag_thinkoff"]
            lines.append(f"  - think-off diagnostic (native /api/chat, 10 items): parse {dg['parse_rate']}, "
                         f"valid {dg['valid_call_rate']}, agreement {dg['agreement']}")
        if e.get("empty_reply_evidence"):
            lines.append(f"  - empty-reply evidence: `{e['empty_reply_evidence']}`")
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

def wait_clear(tag, timeout=3600, sustained=0, league_only=False):
    """Gapfill-style guard (census_gapfill_wide0.py): the round-2 league
    hands off matches sub-second, so poll fast and require a sustained
    clear before starting work that latency would corrupt."""
    t0 = time.time(); clear_since = None
    while True:
        live = league_live() if league_only else match_live()
        if live:
            clear_since = None
            if time.time() - t0 > timeout:
                log(tag, "no window in", timeout); return False
            time.sleep(0.15 if league_only else 0.7)
        else:
            if clear_since is None:
                clear_since = time.time()
            if time.time() - clear_since >= sustained:
                log(tag, "window after", int(time.time() - t0), "s")
                return True
            time.sleep(0.5)

def model_capabilities(model):
    try:
        body = json.dumps({"model": model}).encode()
        req = urllib.request.Request(f"{OLLAMA}/api/show", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read()).get("capabilities", [])
    except Exception:
        return []

def reply_empty(reply):
    if reply is None:
        return True
    if isinstance(reply, str):
        return not reply.strip()
    if isinstance(reply, dict):
        content = reply.get("content") or ""
        calls = reply.get("tool_calls") or []
        return not str(content).strip() and not calls
    return False

def diag_thinkoff(seat, model, items):
    """Native /api/chat probe with think:false on 10 items, scored with
    the authors' score.py. Distinguishes OpenAI-path budget exhaustion
    (empty replies) from a model that cannot emit calls at all."""
    sys_path = str(EVALDIR)
    if sys_path not in __import__("sys").path:
        __import__("sys").path.insert(0, sys_path)
    from score import load_tools, score_item, tools_by_name  # noqa: E402
    tools = load_tools("v2")
    spec = tools_by_name(tools)
    rows = []
    for it in items[:10]:
        body = json.dumps({"model": model, "messages": it["messages"], "tools": tools,
                           "stream": False, "think": False,
                           "options": {"temperature": 0.7, "num_predict": 1024}}).encode()
        req = urllib.request.Request(f"{OLLAMA}/api/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read())
            msg = d.get("message", {})
            reply = {"content": msg.get("content", ""), "tool_calls": msg.get("tool_calls") or []}
        except Exception as ex:
            reply = {"content": "", "tool_calls": [], "error": str(ex)[:120]}
        rows.append(score_item(it, reply, spec))
    agg = aggregate(rows)
    agg["path"] = "ollama native /api/chat, think:false, num_predict 1024"
    log(seat, "diag_thinkoff", json.dumps(agg))
    return agg

def server_pid_on_port(port, gguf_name):
    out = subprocess.run(["pgrep", "-af", "llama-server"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if f"--port {port}" in line and gguf_name in line:
            return int(line.split()[0])
    return None

def ensure_llamaserver(seat, gguf, port, alias):
    """Start (or restart) a llama-server for a specialist seat; returns
    (cold_load_s, rss_gb, pid). Restart measures a true cold load."""
    pid = server_pid_on_port(port, gguf)
    if pid:
        subprocess.run(["kill", str(pid)], capture_output=True)
        # wait until the old server is really gone (port free), else the
        # health check below answers from the dying process and the new
        # one dies on bind
        for _ in range(60):
            if server_pid_on_port(port, gguf) is None:
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2)
                except Exception:
                    break
            time.sleep(1)
    logf = open(ACQ / f"server-{seat}.log", "ab")
    t0 = time.time()
    proc = subprocess.Popen([str(LLAMA_BIN), "-m", str(DLDIR / gguf), "--host", "127.0.0.1",
                             "--port", str(port), "-ngl", "99", "-c", "8192",
                             "--jinja", "--alias", alias],
                            stdout=logf, stderr=logf, start_new_session=True)
    while time.time() - t0 < 600:
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server on {port} exited early rc={proc.returncode}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if json.loads(r.read()).get("status") == "ok":
                    break
        except Exception:
            time.sleep(2)
    else:
        raise RuntimeError(f"llama-server on {port} did not become healthy")
    time.sleep(2)  # let RSS settle after load
    cold = round(time.time() - t0, 2)
    rss = None
    try:
        for line in Path(f"/proc/{proc.pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                rss = round(int(line.split()[1]) / 1e6, 2)
    except Exception:
        pass
    log(seat, "llama-server up pid", proc.pid, "cold", cold, "rss_gb", rss)
    return cold, rss, proc.pid

def stop_llamaserver(seat, gguf, port):
    pid = server_pid_on_port(port, gguf)
    if pid:
        subprocess.run(["kill", str(pid)], capture_output=True)
        log(seat, "llama-server stopped pid", pid)

CHUNK_N, CHUNK_SIZE = 6, 10

def tool_list_text(tools):
    """Replicate game tools.gd tool_list_text() from the eval schemas:
    '- name(arg:type, arg?:type): desc' per tool."""
    lines = []
    for t in tools:
        f = t.get("function", t)
        params = f.get("parameters", {})
        props = params.get("properties", {})
        required = set(params.get("required", []))
        parts = []
        for name, spec in props.items():
            if "enum" in spec:
                ty = "|".join(str(v) for v in spec["enum"])
            elif spec.get("type") == "array":
                items = spec.get("items", {})
                if "enum" in items:
                    ty = "[%s]" % "|".join(str(v) for v in items["enum"])
                else:
                    ty = "[id]"
            elif spec.get("type") == "integer":
                ty = "int"
            elif spec.get("type") == "number":
                ty = "num"
            elif spec.get("type") == "boolean":
                ty = "bool"
            else:
                ty = "str"
            parts.append("%s%s:%s" % (name, "" if name in required else "?", ty))
        lines.append("- %s(%s): %s" % (f.get("name", "?"), ", ".join(parts),
                                       f.get("description", "")))
    return "\n".join(lines)

TEXT_BLOCK_TMPL = ("\n\nTOOLS\n%s\n\nOUTPUT FORMAT: the PLAN line, then one block per "
                   "command exactly like:\n<tool_call>{\"name\": \"gather\", \"arguments\": "
                   "{\"units\": [21, 22], \"node\": 55}}</tool_call>\n"
                   "Output nothing after the last </tool_call>.")

def harvest_chunk_text(seat, model, chunk):
    """Text-protocol probe chunk for Ollama models without native tool
    support (e.g. gemma3): the eval OpenAI path returns HTTP 400 for
    these. Replicates the game's text protocol (prompt.gd): TOOLS block
    appended to the system prompt, native /api/chat without tools,
    scored with the authors' score.py. Returns (rows, secs)."""
    sys_path = str(EVALDIR)
    if sys_path not in __import__("sys").path:
        __import__("sys").path.insert(0, sys_path)
    from score import load_tools, score_item, tools_by_name  # noqa: E402
    tools = load_tools("v2")
    spec = tools_by_name(tools)
    block = TEXT_BLOCK_TMPL % tool_list_text(tools)
    rows, secs = [], 0.0
    for it in chunk:
        msgs = []
        for m in it["messages"]:
            if m["role"] == "system":
                msgs.append({"role": "system", "content": m["content"] + block})
            else:
                msgs.append(m)
        body = json.dumps({"model": model, "messages": msgs, "stream": False,
                           "options": {"temperature": 0.7, "num_predict": 1024,
                                       "num_ctx": 8192}}).encode()
        req = urllib.request.Request(f"{OLLAMA}/api/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read())
            msg = d.get("message", {})
            reply = {"content": msg.get("content", ""), "tool_calls": msg.get("tool_calls") or []}
            secs += (d.get("total_duration") or 0) / 1e9 or (time.time() - t0)
        except Exception as ex:
            reply = {"content": "", "tool_calls": [], "error": str(ex)[:120]}
            secs += time.time() - t0
        rows.append(score_item(it, reply, spec))
    return rows, round(secs, 1)

def probe60(seat, model, e, base_url=OLLAMA):
    items = [json.loads(l) for l in ITEMS.read_text().splitlines() if l.strip()][:60]
    chunkdir = ACQ / f"probe-{seat}"
    chunkdir.mkdir(exist_ok=True)
    rows, chunk_lats, clean_lats = [], [], []
    e["match_live_at_probe_start"] = match_live()
    t_all = time.time()
    contended_chunks = 0
    text_path = (e.get("backend") == "ollama" and base_url == OLLAMA
                 and "tools" not in model_capabilities(model))
    path_tag = "ollama-text" if text_path else "eval-openai"
    if text_path:
        e["probe_path"] = ("ollama native /api/chat text protocol (model lacks native "
                           "tool support; eval OpenAI path returns HTTP 400); TOOLS block "
                           "replicates game prompt.gd; scored with authors' score.py")
        log(seat, "text-protocol probe path (no native tools capability)")
    elif e.get("backend") == "ollama":
        e["probe_path"] = "eval.py OpenAI-compat path via Ollama /v1 (Wave 0 basis)"
    else:
        e["probe_path"] = "eval.py OpenAI-compat path via llama-server --jinja"
    for ci in range(CHUNK_N):
        cf = chunkdir / f"chunk{ci}.jsonl"
        of = chunkdir / f"chunk{ci}-out.jsonl"
        mf = chunkdir / f"chunk{ci}-meta.json"
        if mf.exists() and of.exists():
            meta = json.loads(mf.read_text())
            crows = [json.loads(l) for l in of.read_text().splitlines() if l.strip()]
            err_rows = sum(1 for r in crows
                           if isinstance(r.get("reply"), dict) and r["reply"].get("error"))
            if (len(crows) == CHUNK_SIZE and meta.get("chunk_size") == CHUNK_SIZE
                    and meta.get("path", "eval-openai") == path_tag and err_rows == 0):
                rows += crows
                if meta.get("secs") is not None:
                    chunk_lats.append(meta["secs"] * 1000 / CHUNK_SIZE)
                    if not meta.get("contended"):
                        clean_lats.append(meta["secs"] * 1000 / CHUNK_SIZE)
                if meta.get("contended"):
                    contended_chunks += 1
                log(seat, "chunk", ci, "reused harvested chunk")
                continue
        if not wait_clear(f"{seat}/chunk{ci}", timeout=3600, league_only=True):
            log(seat, "chunk", ci, "no league-clear window; probe deferred")
            e["probe_deferred"] = f"chunk {ci}: no league-clear window in 3600s"
            return False
        chunk = items[ci * CHUNK_SIZE:(ci + 1) * CHUNK_SIZE]
        cf.write_text("\n".join(json.dumps(x) for x in chunk) + "\n")
        if text_path:
            crows, secs = harvest_chunk_text(seat, model, chunk)
            of.write_text("\n".join(json.dumps(r) for r in crows) + "\n")
            exit_code = 0
            contended = league_live()
            if contended:
                contended_chunks += 1
            chunk_lats.append(secs * 1000 / CHUNK_SIZE)
            if not contended:
                clean_lats.append(secs * 1000 / CHUNK_SIZE)
            mf.write_text(json.dumps({"secs": secs, "contended": contended, "exit": 0,
                                      "chunk_size": CHUNK_SIZE, "path": path_tag}))
            rows += crows
            log(seat, "chunk", ci, "text-path secs", secs, "rows", len(rows), "contended", contended)
            continue
        r = subprocess.run(["python3", "eval.py", "--backend", "openai", "--base-url", base_url,
                            "--model", model, "--items", str(cf), "--seeds", "0",
                            "--limit", str(CHUNK_SIZE), "--parallel", "1", "--out", str(of)],
                           cwd=EVALDIR, capture_output=True, text=True, timeout=3600)
        contended = league_live()
        if contended:
            contended_chunks += 1
        secs = None
        try:
            summary = json.loads(r.stdout)
            secs = summary["per_seed"]["0"]["seconds"]
        except Exception:
            log(seat, "chunk", ci, "stdout parse failed", r.stderr.strip().splitlines()[-2:])
        if secs is not None:
            chunk_lats.append(secs * 1000 / CHUNK_SIZE)
            if not contended:
                clean_lats.append(secs * 1000 / CHUNK_SIZE)
        mf.write_text(json.dumps({"secs": secs, "contended": contended, "exit": r.returncode,
                                  "chunk_size": CHUNK_SIZE, "path": path_tag}))
        if of.exists():
            rows += [json.loads(l) for l in of.read_text().splitlines() if l.strip()]
        log(seat, "chunk", ci, "exit", r.returncode, "secs", secs, "rows", len(rows), "contended", contended)
    e["probe_wall_s"] = round(time.time() - t_all, 1)
    e["match_live_at_probe_end"] = match_live()
    e["probe_contended_chunks"] = contended_chunks
    err_rows = sum(1 for r in rows
                   if isinstance(r.get("reply"), dict) and r["reply"].get("error"))
    if rows and err_rows > len(rows) // 2:
        e["probe_error"] = (f"{err_rows}/{len(rows)} probe rows are transport errors "
                            f"(first: {next((r['reply']['error'] for r in rows if isinstance(r.get('reply'), dict) and r['reply'].get('error')), '?')}); "
                            "probe invalid, retry next pass")
        log(seat, "probe invalid:", e["probe_error"])
        return False
    if rows:
        agg = aggregate(rows)
        agg["seed"] = 0
        agg["chunks"] = f"{CHUNK_N}x{CHUNK_SIZE}"
        e["probe60"] = agg
        out_jsonl = OUT / f"census-additions-{seat}-eval60.jsonl"
        out_jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        empties = sum(1 for r in rows if reply_empty(r.get("reply")))
        e["probe_empty_rate"] = round(empties / len(rows), 3)
        if (agg["parse_rate"] == 0 or e["probe_empty_rate"] >= 0.5) and e.get("backend") == "ollama":
            log(seat, "empty-reply signature; running think-off diagnostic")
            e["diag_thinkoff"] = diag_thinkoff(seat, model, items)
            first = next((r.get("reply") for r in rows if reply_empty(r.get("reply"))), None)
            e["empty_reply_evidence"] = json.dumps(first)[:200] if first is not None else "all replies empty"
    lat_src = clean_lats if len(clean_lats) >= 3 else chunk_lats
    if lat_src:
        e["probe_lat_med_ms"] = round(statistics.median(lat_src), 1)
        e["probe_lat_p90_ms"] = pct(lat_src, 0.9)
        e["probe_lat_basis"] = (f"{len(clean_lats)} uncontended chunks" if lat_src is clean_lats
                                else f"all {len(chunk_lats)} chunks ({contended_chunks} contended)")
        e["probe_chunk_lats_ms"] = [round(x, 1) for x in chunk_lats]
    log(seat, "probe60", json.dumps(e.get("probe60")), "lat_med", e.get("probe_lat_med_ms"))
    return True

def run_smoke(profile_name, batch):
    env = dict(os.environ)
    env["GODOT"] = str(GODOT)
    env["PATH"] = f"{GODOT.parent}:{env.get('PATH','')}"
    t0 = time.time()
    r = subprocess.run(["python3", "harness/profiles.py", "league", profile_name, "scripted:easy",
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
    stats = {
        "wall_s": round(time.time() - t0, 1), "exit": r.returncode,
        "decisions": decisions, "commands": cmds, "valid_decisions": valid_dec,
        "lat_med_ms": round(statistics.median(lats), 1) if lats else None,
        "lat_p90_ms": pct(lats, 0.9),
        "rej_rate": round(rej / cmds, 3) if cmds else None,
        "valid_decision_rate": round(valid_dec / decisions, 3) if decisions else None,
        "timeouts": timeouts, "sample_errors": errs[:3],
        "stderr_tail": r.stderr.strip().splitlines()[-3:],
        "overlap_match_started": match_live(),
        "evidence": evidence,
    }
    log(profile_name, "smoke", json.dumps(stats))
    return stats

def smoke400(seat, model, e):
    # league_only: scripted-only league matches don't block (Wave 0
    # gapfill precedent); seatability is robust to that mild contention
    # and it is recorded. Sustained 30 s with no LLM league match live.
    if not wait_clear(seat + "/smoke400", timeout=2700, sustained=30, league_only=True):
        e["smoke400"] = {"pending": "no sustained league-clear window"}
        return False
    stats = run_smoke(seat, f"wide-add-smoke400-{seat}")
    e["smoke400"] = stats
    seatable = bool(stats["decisions"] and stats["valid_decisions"] > 0)
    e["seatable"] = seatable
    e["seatable_basis"] = (f"smoke400 vs scripted:easy (harness native Ollama, think default): "
                           f"{stats['decisions']} decisions, {stats['commands']} commands, "
                           f"{stats['valid_decisions']} valid decisions, {stats['timeouts']} timeouts")
    if not seatable and stats.get("evidence"):
        e["negative_evidence"] = stats["evidence"]
    # Reasoning-model guard: a think-on failure is not yet a census
    # negative. Retry once with thinking off (profile think: false).
    if not seatable and e.get("think_supported"):
        log(seat, "think-on smoke failed; retrying with think:false profile")
        base = (SYS / "profiles" / f"{seat}.md").read_text()
        nothink = base.replace(f"name: {seat}", f"name: {seat}-nothink")
        nothink = nothink.replace("description:", "think: false\ndescription:", 1)
        nf = SYS / "profiles" / f"{seat}-nothink.md"
        nf.write_text(nothink)
        env = dict(os.environ); env["GODOT"] = str(GODOT)
        v = subprocess.run(["python3", "harness/profiles.py", "validate", str(nf)],
                           cwd=NB, env=env, capture_output=True, text=True)
        log(seat, "nothink profile validate exit", v.returncode)
        if v.returncode == 0 and wait_clear(seat + "/smoke400-nothink", timeout=2700, sustained=30, league_only=True):
            stats2 = run_smoke(f"{seat}-nothink", f"wide-add-smoke400-{seat}-nothink")
            e["smoke400_nothink"] = stats2
            if stats2["decisions"] and stats2["valid_decisions"] > 0:
                e["seatable"] = True
                e["seatable_basis"] += (f"; think-on failed, think:false smoke seated: "
                                        f"{stats2['decisions']} decisions, {stats2['valid_decisions']} valid")
                e.pop("negative_evidence", None)
            elif stats2.get("evidence"):
                e["negative_evidence"] = stats2["evidence"]
    log(seat, "smoke400 seatable", e["seatable"])
    return True

def verdict(e):
    if e.get("seatable") is None:
        return "census pending"
    p = e.get("probe60", {})
    sm = e.get("smoke400", {})
    if not e["seatable"]:
        return "not seatable — see evidence"
    if e.get("smoke400_nothink"):
        return "seatable with thinking-off serving only"
    rej = sm.get("rej_rate")
    if rej is None:
        rej = e.get("smoke400_nothink", {}).get("rej_rate")
    if rej is not None and rej > 0.6:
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
    for seat, model, gguf, backend, port in SEATS:
        e = results.get(seat, {})
        if e.get("seatable") is not None and e.get("probe60"):
            # One smoke retest when the negative rests on <=2 all-timeout
            # decisions but the probe shows the model emits valid calls:
            # a 2-decision timeout sample is too thin to close a census.
            sm0 = e.get("smoke400", {})
            strong_probe = (e.get("probe60", {}).get("parse_rate", 0) >= 0.8
                            or e.get("diag_thinkoff", {}).get("parse_rate", 0) >= 0.8)
            if (e.get("seatable") is False and not e.get("smoke_retest_done")
                    and sm0.get("decisions", 99) <= 2
                    and sm0.get("timeouts", 0) >= max(1, sm0.get("decisions", 0))
                    and strong_probe):
                log(seat, "smoke retest: thin all-timeout negative vs strong probe")
                e["smoke400_first"] = sm0
                if e.get("smoke400_nothink"):
                    e["smoke400_nothink_first"] = e["smoke400_nothink"]
                    e.pop("smoke400_nothink", None)
                e.pop("smoke400", None)
                e["seatable"] = None
                e["smoke_retest_done"] = True
            else:
                log(seat, "already complete, skip")
                continue
        d = dl.get(seat, {})
        if not d.get("verified"):
            log(seat, "download not verified yet, skip this pass")
            continue
        log("===", seat, model)
        if backend == "llamaserver":
            caps = []
            serving = {
                "probe60_path": f"llama-server --jinja :{port} via eval.py OpenAI-compat (max_tokens 384, enable_thinking=false)",
                "smoke_path": f"game harness openai_compat -> llama-server :{port} (tool_choice auto, temp 0.4)",
                "route_note": "GGUF served by llama-server; Ollama import route evidenced separately where tried",
            }
        else:
            caps = model_capabilities(model)
            serving = {
                "probe60_path": "ollama OpenAI-compat via eval.py (max_tokens 384, chat_template_kwargs enable_thinking=false)",
                "smoke_path": "game harness native ollama /api/chat (think default on when supported, num_predict 4096, temp 0.4)",
                "smoke_nothink_path": "same harness path with profile think: false (num_predict 1024)",
            }
        e.update({"backend": backend, "model": model,
                  "download": d, "window_open_utc": time.strftime("%FT%TZ", time.gmtime()),
                  "capabilities": caps, "think_supported": "thinking" in caps,
                  "serving": serving})
        if seat == "wide-xlam3b":
            old = ACQ / "probe-wide-xlam3b/chunk0-out.jsonl"
            if old.exists() and "ollama_path_evidence" not in e:
                orows = [json.loads(l) for l in old.read_text().splitlines() if l.strip()]
                if orows:
                    e["ollama_path_evidence"] = {
                        "items": len(orows), "parse_rate": 0.0,
                        "note": "Ollama-import route: prose replies, zero tool calls on all sampled items",
                        "excerpt": json.dumps(orows[0].get("reply"))[:250],
                    }
        if gguf and backend == "ollama":
            tag = ensure_import(seat, model, gguf)
            if not tag:
                e["seatable"] = False
                e["seatable_basis"] = "Ollama import of GGUF failed"
                e["negative_evidence"] = "ollama create failed; see census-additions.log"
                e["verdict"] = verdict(e)
                results[seat] = e; save(results); continue
            e["ollama_digest"] = tag["digest"]
            e["ollama_bytes"] = tag["size"]
        # Cold load + footprint. Guard grabs a league handoff instant
        # (sustained=0, like gapfill's per-item waits): a sustained clear
        # may not occur for hours inside a 60-match batch. Contention
        # during the load is recorded, since Ollama load_duration can
        # include scheduler queue wait behind resident models. With two
        # programmes running matches in parallel, handoff instants can
        # vanish for hours; a cold load is seconds-long, so after the
        # timeout it proceeds contended and says so (probe chunks and
        # smokes keep the strict guard).
        if not wait_clear(seat + "/coldload", timeout=1800, sustained=0, league_only=True):
            log(seat, "coldload proceeding contended (no handoff instant in 1800s)")
            e["cold_load_window"] = "none in 1800s; loaded during live league match"
        need_gb = d.get("bytes", 3e9) / 1e9
        ram_guard(seat, model, need_gb)
        base_url = OLLAMA
        if backend == "llamaserver":
            base_url = f"http://127.0.0.1:{port}"
            try:
                if e.get("cold_load_s") is not None and server_pid_on_port(port, gguf):
                    log(seat, "llama-server already up (cold load already recorded)")
                else:
                    cold, rss, pid = ensure_llamaserver(seat, gguf, port, model)
                    e["cold_load_s"] = cold
                    e["cold_load_contended"] = league_live()
                    e["footprint_rss_gb"] = rss
                    e["ctx"] = 8192
            except Exception as ex:
                e["error"] = f"llama-server failed: {ex}"
                e["seatable"] = False
                e["seatable_basis"] = f"llama-server failed to start: {ex}"
                e["negative_evidence"] = str(ex)[:200]
                e["verdict"] = verdict(e)
                results[seat] = e; save(results); continue
            log(seat, "cold_load", e.get("cold_load_s"), "rss", e.get("footprint_rss_gb"))
        try:
            if backend == "llamaserver":
                pass
            elif e.get("cold_load_s") is not None:
                # cold load already measured on an earlier pass; just ensure residency
                wall, load_s = ollama_gen(model, "30m")
                log(seat, "residency warm (cold load already recorded)")
            else:
                loaded = [m["name"] for m in ollama_ps()]
                if any(model.split(":")[0] in n for n in loaded):
                    ollama_gen(model, 0); time.sleep(3)
                wall, load_s = ollama_gen(model, "30m")
                e["cold_load_s"] = round(load_s, 2)
                e["cold_load_wall_s"] = round(wall, 2)
                e["cold_load_contended"] = league_live()
                if e["cold_load_contended"]:
                    e["cold_load_note"] = ("league match live during load; load_duration may "
                                           "include Ollama scheduler queue wait")
        except Exception as ex:
            e["error"] = f"warm failed: {ex}"
            e["seatable"] = False
            e["seatable_basis"] = f"model failed to load: {ex}"
            e["negative_evidence"] = str(ex)[:200]
            e["verdict"] = verdict(e)
            results[seat] = e; save(results); continue
        if backend == "ollama":
            for m in ollama_ps():
                if model.split(":")[0] in m["name"]:
                    e["footprint_vram_gb"] = round(m.get("size_vram", 0) / 1e9, 2)
                    e["ctx"] = m.get("context_length")
            log(seat, "cold_load", e.get("cold_load_s"), "footprint", e.get("footprint_vram_gb"))
        if not e.get("probe60"):
            if not probe60(seat, model, e, base_url=base_url):
                results[seat] = e; save(results)
                log(seat, "probe deferred; seat retries next pass")
                continue
            results[seat] = e; save(results)
            log(seat, "PUSH-READY probe")
        if not smoke400(seat, model, e):
            pending_smoke.append(seat)
        e["verdict"] = verdict(e)
        results[seat] = e; save(results)
        log(seat, "PUSH-READY seatable=", e.get("seatable"))
        if backend == "llamaserver" and seat not in pending_smoke:
            stop_llamaserver(seat, gguf, port)
    for seat in pending_smoke:
        e = results[seat]
        log("retry smoke", seat)
        sdef = next(s for s in SEATS if s[0] == seat)
        if sdef[3] == "llamaserver" and not server_pid_on_port(sdef[4], sdef[2]):
            ensure_llamaserver(seat, sdef[2], sdef[4], sdef[1])
        if smoke400(seat, MODELS[seat], e):
            e["verdict"] = verdict(e)
            results[seat] = e; save(results)
            log(seat, "PUSH-READY seatable=", e.get("seatable"))
            if sdef[3] == "llamaserver":
                stop_llamaserver(seat, sdef[2], sdef[4])
    # Final render: recompute verdicts for complete seats and rewrite docs
    for seat, e in results.items():
        if e.get("seatable") is not None:
            e["verdict"] = verdict(e)
    save(results)
    log("CENSUS-ADDITIONS DONE")

if __name__ == "__main__":
    main()
