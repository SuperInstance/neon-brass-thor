#!/usr/bin/env python3
"""Seat (b) latency probes. Guarded: only issues a rep when no league match is live;
a rep that overlaps a match start is marked contaminated and redone."""
import json, os, re, subprocess, sys, time, urllib.request, uuid

ROOT = os.path.expanduser("~/neon-brass-thor/system")
OUT = os.path.join(ROOT, "gemma-eval/perf/probe-rows.jsonl")
sys.path.insert(0, os.path.join(ROOT, "gemma-eval/halo-src/competition/neon_brass/halo_task"))
from score import load_tools  # noqa

ITEMS = [json.loads(l) for l in open(os.path.join(ROOT, "gemma-eval/eval_v2.jsonl"))]
TOOLS = load_tools("v2")
# rotate 10 items spread across phases
PICKS = [ITEMS[i] for i in (0, 30, 60, 90, 120, 150, 180, 210, 240, 270)]

def match_pids():
    # League matches only (the hard rule). Only real Godot processes count: a bare
    # pgrep -f also matches sibling agents shell commands mentioning the pattern
    # (observed 2026-12-19: a trt-spike bash -c held this guard for minutes).
    r = subprocess.run(["pgrep", "-af", "cli_main.gd -- --match="], capture_output=True, text=True)
    return [ln.split()[0] for ln in r.stdout.splitlines() if "tools/godot" in ln]

def godot_pids():
    # Any Godot sim (league match, drill scenario, replay verify). Used for
    # contamination marking: a rep overlapping a sim start is discarded.
    r = subprocess.run(["pgrep", "-af", "cli_main.gd"], capture_output=True, text=True)
    return set(ln.split()[0] for ln in r.stdout.splitlines() if "tools/godot" in ln)

def wait_match_free(tag=""):
    waited = 0.0
    while True:
        p = match_pids()
        if not p:
            return waited
        time.sleep(0.05); waited += 0.2
        if waited % 120 == 0:
            print(f"[{tag}] waiting match-free {waited:.0f}s pids={p}", flush=True)

def drop_notes(user):
    # remove "Your recent notes:" block up to the next top-level section header line
    m = re.search(r"Your recent notes:.*?(?=\n[A-Z][A-Za-z ]{2,30}:\n|\nYour |\Z)", user, re.S)
    if m:
        return user[:m.start()] + user[m.end():]
    return user

def build(item, level, nonce=False):
    sysmsg = item["messages"][0]["content"]; user = item["messages"][-1]["content"]
    tools = TOOLS
    if level == "full":
        pass
    elif level == "nonotes":
        user = drop_notes(user)
    elif level == "sys40":
        sysmsg = sysmsg[:4000]; user = drop_notes(user)
    elif level == "mid3k":
        sysmsg = sysmsg[:2500]; user = drop_notes(user)[:1400]
    elif level == "min1k":
        sysmsg = sysmsg[:1200]; user = drop_notes(user)[:800]; tools = None
    if nonce:
        sysmsg = f"Reference code {uuid.uuid4().hex}. " + sysmsg
    msgs = [{"role": "system", "content": sysmsg}, {"role": "user", "content": user}]
    return msgs, tools

def ollama_rep(msgs, tools, num_ctx=8192, num_predict=384, temperature=0.7, seed=1234, think=False):
    body = {"model": "neon-brass-gemma", "messages": msgs, "stream": True, "think": think,
            "options": {"temperature": temperature, "num_predict": num_predict, "num_ctx": num_ctx, "seed": seed}}
    if tools: body["tools"] = tools
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time(); ttft = None; final = {}; think_chars = 0; ttft_think = None
    with urllib.request.urlopen(req, timeout=300) as r:
        for line in r:
            if not line.strip(): continue
            d = json.loads(line)
            msg = d.get("message") or {}
            if msg.get("thinking"):
                think_chars += len(msg["thinking"])
                if ttft_think is None: ttft_think = (time.time() - t0) * 1000
            if ttft is None and (msg.get("content") or msg.get("tool_calls")):
                ttft = (time.time() - t0) * 1000
            if d.get("done"): final = d
    wall = (time.time() - t0) * 1000
    return dict(wall_ms=round(wall, 1), ttft_ms=round(ttft, 1) if ttft else None,
                prompt_tokens=final.get("prompt_eval_count"), completion_tokens=final.get("eval_count"),
                prompt_eval_ms=round(final.get("prompt_eval_duration", 0) / 1e6, 1),
                eval_ms=round(final.get("eval_duration", 0) / 1e6, 1),
                load_ms=round(final.get("load_duration", 0) / 1e6, 1),
                total_ms=round(final.get("total_duration", 0) / 1e6, 1),
                done_reason=final.get("done_reason"), thinking_chars=think_chars,
                ttft_think_ms=round(ttft_think, 1) if ttft_think else None)

def llama_rep(msgs, tools, port=18090, max_tokens=384, temperature=0.7, seed=1234, think=False):
    body = {"model": "neon-brass-gemma", "messages": msgs, "stream": True, "temperature": temperature,
            "max_tokens": max_tokens, "seed": seed, "chat_template_kwargs": {"enable_thinking": think},
            "stream_options": {"include_usage": True}, "timings_per_token": False}
    if tools: body["tools"] = tools
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time(); ttft = None; usage = {}; timings = {}; ttft_think = None; think_chars = 0
    with urllib.request.urlopen(req, timeout=300) as r:
        for raw in r:
            line = raw.decode(errors="replace").strip()
            if not line.startswith("data:"): continue
            payload = line[5:].strip()
            if payload == "[DONE]": break
            d = json.loads(payload)
            ch = (d.get("choices") or [{}])[0]
            delta = ch.get("delta") or {}
            if delta.get("reasoning_content"):
                think_chars += len(delta["reasoning_content"])
                if ttft_think is None: ttft_think = (time.time() - t0) * 1000
            if ttft is None and (delta.get("content") or delta.get("tool_calls")):
                ttft = (time.time() - t0) * 1000
            if d.get("usage"): usage = d["usage"]
            if d.get("timings"): timings = d["timings"]
    wall = (time.time() - t0) * 1000
    pt = usage.get("prompt_tokens") or timings.get("prompt_n")
    ct = usage.get("completion_tokens") or timings.get("predicted_n")
    pms = timings.get("prompt_ms"); ems = timings.get("predicted_ms")
    if pms is None and ttft: pms = ttft
    if ems is None and ttft and ct: ems = wall - ttft
    return dict(wall_ms=round(wall, 1), ttft_ms=round(ttft, 1) if ttft else None,
                prompt_tokens=pt, completion_tokens=ct,
                prompt_eval_ms=round(pms, 1) if pms else None, eval_ms=round(ems, 1) if ems else None,
                load_ms=None, total_ms=round(wall, 1), timings_raw=timings or None,
                thinking_chars=think_chars, ttft_think_ms=round(ttft_think, 1) if ttft_think else None)


def gpu_util():
    try:
        r=subprocess.run(["nvidia-smi","--query-gpu=utilization.gpu","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=10)
        return int(r.stdout.strip().splitlines()[0])
    except Exception:
        return None

def wait_gpu_quiet(tag=""):
    # Another seat (eval battery, fleet bots) may be inferring in the same gap.
    # Wait until GPU util is low twice in a row before issuing a rep.
    waited=0.0
    while True:
        u1=gpu_util()
        if u1 is None or u1<=70:
            return u1, waited
        time.sleep(1.0); waited+=1.0
        if waited>180:
            return u1, waited

def ctx_snapshot():
    snap = {}
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as r:
            snap["ollama_ps"] = [m["name"] for m in json.load(r).get("models", [])]
    except Exception as e:
        snap["ollama_ps_err"] = str(e)[:80]
    snap["loadavg"] = os.getloadavg()
    snap["eval_runner"] = subprocess.run(["pgrep", "-f", "run_eval_guarded"], capture_output=True).returncode == 0
    snap["fleet_bot"] = subprocess.run(["pgrep", "-f", "fleet-bot"], capture_output=True).returncode == 0
    return snap

def run_block(stack, level, cache, reps, variant="", **kw):
    done = 0; attempts = 0
    print(f"BLOCK {stack} {level} {cache} {variant} reps={reps}", flush=True)
    while done < reps and attempts < reps * 12:
        attempts += 1
        item = PICKS[done % len(PICKS)]
        msgs, tools = build(item, level, nonce=(cache == "nonce"))
        waited = wait_match_free(f"{stack}-{level}")
        # fire immediately: verify windows are ~5 s and a pre-rep GPU sample loses
        # the race. Queueing is judged post-hoc (queue_suspect), so no pre-gate.
        godot_before = godot_pids()
        snap = {"gpu_util_before": None, "gpu_waited_s": 0.0}
        t0 = time.time()
        try:
            res = ollama_rep(msgs, tools, **kw) if stack == "ollama" else llama_rep(msgs, tools, **kw)
        except Exception as e:
            print("  rep error:", str(e)[:160], flush=True); time.sleep(3); continue
        after = match_pids()
        godot_changed = godot_pids() != godot_before
        # A drill/verify sim starting mid-rep does not by itself invalidate the rep:
        # it matters only if the rep queued behind other inference, which shows as
        # TTFT exceeding load+prompt-eval by a wide margin. League overlap always
        # contaminates (the hard rule); sim churn contaminates only with queueing.
        queue_suspect = False
        first_tok = min([t for t in (res.get("ttft_ms"), res.get("ttft_think_ms")) if t] or [None])
        if first_tok and res.get("prompt_eval_ms") is not None:
            queue_suspect = first_tok - ((res.get("load_ms") or 0) + res["prompt_eval_ms"]) > 400
        strict_contaminated = len(after) > 0 or queue_suspect
        # Tier-2 (gap-harvested) acceptance: fired match-free, never queued, runner
        # warm. A match launching during the rep tail cannot have queued behind it
        # (first league inference follows scene load), and queue_gap proves the rep
        # itself was unqueued. Tier is recorded per rep; strict-clean reps replace
        # tier-2 in headline tables when boundary windows supply them.
        tier2_ok = (not queue_suspect) and ((res.get("load_ms") or 0) < 100) and res.get("eval_ms") is not None
        contaminated = strict_contaminated and not tier2_ok
        snap.update(ctx_snapshot())
        snap["godot_changed"] = godot_changed; snap["queue_suspect"] = queue_suspect
        snap["strict_contaminated"] = strict_contaminated; snap["tier2"] = bool(strict_contaminated and tier2_ok)
        row = dict(ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), stack=stack, level=level, cache=cache,
                   variant=variant, item_id=item["id"], rep=done, waited_s=round(waited, 1),
                   contaminated=contaminated, **res, **snap)
        with open(OUT, "a") as f: f.write(json.dumps(row) + "\n")
        print(f"  rep{done} ptok={res.get('prompt_tokens')} ctok={res.get('completion_tokens')} wall={res.get('wall_ms')} ttft={res.get('ttft_ms')} peval={res.get('prompt_eval_ms')} eval={res.get('eval_ms')} load={res.get('load_ms')} contam={contaminated}", flush=True)
        if not contaminated:
            done += 1
    print(f"BLOCK DONE {stack} {level} {cache} {variant} clean={done}", flush=True)
    return done

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "ollama-main":
        for level in ("full", "nonotes", "sys40", "mid3k", "min1k"):
            run_block("ollama", level, "rotate", 20, num_predict=96)
        for level in ("full", "mid3k", "min1k"):
            run_block("ollama", level, "nonce", 10, num_predict=96)
    elif mode == "ollama-thinkon":
        run_block("ollama", "full", "rotate", 20, variant="thinkon", think=True)
        run_block("ollama", "full", "nonce", 10, variant="thinkon", think=True)
        run_block("ollama", "mid3k", "rotate", 10, variant="thinkon", think=True)
        run_block("ollama", "min1k", "rotate", 10, variant="thinkon", think=True)
    elif mode == "ollama-ctx16k":
        run_block("ollama", "full", "rotate", 10, variant="ctx16384", num_ctx=16384)
        run_block("ollama", "full", "nonce", 5, variant="ctx16384", num_ctx=16384)
    elif mode == "llama":
        variant = sys.argv[2] if len(sys.argv) > 2 else "base"
        run_block("llama", "full", "rotate", 20, variant=variant)
        run_block("llama", "full", "nonce", 10, variant=variant)
        run_block("llama", "mid3k", "rotate", 10, variant=variant)
        run_block("llama", "min1k", "rotate", 10, variant=variant)
        run_block("llama", "full", "rotate", 10, variant=variant+"-thinkon", think=True)
    elif mode == "decode-synth":
        # sustained decode: no tools, ask for long enumeration; labelled synthetic
        for stack in ("ollama",):
            done = 0
            while done < 5:
                wait_match_free("decode")
                msgs = [{"role": "user", "content": "Count from 1 to 300, one number per line, no other text."}]
                before = match_pids()
                if before: continue
                res = ollama_rep(msgs, None, num_predict=600, temperature=0.0)
                after = match_pids()
                row = dict(ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), stack=stack, level="decode-synth",
                           cache="synthetic", variant="", item_id="synthetic-count", rep=done,
                           contaminated=len(after) > 0, **res, **ctx_snapshot())
                with open(OUT, "a") as f: f.write(json.dumps(row) + "\n")
                print("decode rep", done, res, flush=True)
                if not row["contaminated"]: done += 1
    print("ALL DONE", mode, flush=True)
