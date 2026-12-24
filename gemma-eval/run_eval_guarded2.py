#!/usr/bin/env python3
"""Guarded decision-eval runner v2 (seat (a), gemma-test-improve-eval).

Replicates halo_task/eval.py exactly: same items, tools, per-item seed
(seed*100003+idx), temperature 0.7, max_tokens 384, score_item/aggregate
from the authors' unmodified score.py/items.py. Differences from eval.py
are operational only:
  - pauses between items while a league match godot is live
    (pgrep -f "cli_main.gd -- --matc[h]="; bracket form so helper shells
    whose command line quotes the pattern do not self-match),
  - resumes from partial rows in OUTPREFIX.jsonl,
  - records per-item latency_s / overlapped (a match started during the
    item) / waited_s as extra row fields (score fields untouched, so
    aggregate() output is identical in meaning),
  - portal courtesy: if the Thor portal answers slowly (>2 s) the runner
    pauses 60 s (Casey's interactive use outranks this lane),
  - parameterised --base-url / --items for serving and trimming variants.

Usage:
  run_eval_guarded2.py --model M --seed S --outprefix results/X-sS
      [--base-url http://127.0.0.1:11434] [--items eval_v2.jsonl]
      [--temperature 0.7] [--max-tokens 384] [--limit N] [--label TEXT]
"""
import argparse, fcntl, hashlib, json, statistics, subprocess, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path.home() / "neon-brass-thor/system/gemma-eval"
sys.path.insert(0, str(BASE / "halo-src/competition/neon_brass/halo_task"))
from items import read_jsonl, items_ruleset, check_rules_only  # noqa: E402
from score import aggregate, load_tools, score_item, tools_by_name  # noqa: E402
import backend_openai  # noqa: E402

GUARD_PATTERN = "cli_main.gd -- --matc[h]="


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_match_pid = None


def _is_match_cmd(cmd):
    # Only the godot binary itself counts: sibling shells quoting the
    # guard pattern in their command lines must not read as matches.
    argv0 = cmd.split(b"\x00")[0]
    return argv0.endswith(b"godot") and b"cli_main.gd" in cmd and b"--match=" in cmd


def match_live():
    # In-process /proc scan: sub-second match handoffs need ~10 ms
    # polling, which subprocess pgrep cannot sustain. The live godot
    # pid is cached so the steady-state check is one cmdline read;
    # a full scan runs only when the cached pid is gone.
    global _match_pid
    if _match_pid is not None:
        try:
            if _is_match_cmd(Path(f"/proc/{_match_pid}/cmdline").read_bytes()):
                return True
        except OSError:
            pass
        _match_pid = None
    try:
        for d in Path("/proc").iterdir():
            if not d.name.isdigit():
                continue
            try:
                cmd = (d / "cmdline").read_bytes()
            except OSError:
                continue
            if _is_match_cmd(cmd):
                _match_pid = int(d.name)
                return True
    except OSError:
        pass
    return False


def portal_slow():
    t0 = time.time()
    try:
        with urllib.request.urlopen("http://127.0.0.1:8100/", timeout=5) as r:
            r.read(64)
        return (time.time() - t0) > 2.0
    except Exception:
        return False  # portal check failure must not stall the eval


def preload(base_url, model):
    """Warm the model once, after the first guard-clear, so gap time is
    spent on items rather than on a cold load. Ollama: pin with
    keep_alive=-1 (the league uses the same models). llama-server:
    wait for /health."""
    try:
        if ":11434" in base_url:
            body = json.dumps({"model": model, "prompt": "", "keep_alive": -1}).encode()
            req = urllib.request.Request(base_url.rstrip("/") + "/api/generate",
                                         data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                r.read()
            print(f"{now()} preload: ollama {model} pinned", flush=True)
        else:
            for _ in range(120):
                try:
                    with urllib.request.urlopen(base_url.rstrip("/") + "/health", timeout=5) as r:
                        if r.status == 200:
                            print(f"{now()} preload: {base_url} healthy", flush=True)
                            return
                except Exception:
                    pass
                time.sleep(2)
            print(f"{now()} preload: WARNING {base_url} not healthy after 240s", flush=True)
    except Exception as e:
        print(f"{now()} preload: WARNING failed ({e}); continuing", flush=True)


def lat_stats(rows):
    def stats(vals):
        if not vals:
            return None
        vs = sorted(vals)
        return {"n": len(vs), "median_s": round(statistics.median(vs), 3),
                "mean_s": round(statistics.mean(vs), 3),
                "p95_s": round(vs[min(len(vs) - 1, int(0.95 * len(vs)))], 3),
                "min_s": round(vs[0], 3), "max_s": round(vs[-1], 3)}
    allv = [r["latency_s"] for r in rows if "latency_s" in r]
    clean = [r["latency_s"] for r in rows if "latency_s" in r and not r.get("overlapped")]
    return {"all": stats(allv), "non_overlapped": stats(clean),
            "overlapped_items": sum(1 for r in rows if r.get("overlapped"))}


def server_model_path(base_url):
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/props", timeout=5) as r:
            return json.loads(r.read()).get("model_path", "")
    except Exception:
        return None


def ensure_server(a):
    """llama-server routes only: the eval server must be the expected
    GGUF before an item runs. If the port is held by another model
    (league L4 brackets share 18080), wait. If the server is down and
    the port is free, (re)start it via llama_server_ctl.sh. Returns
    True when the expected model is serving."""
    if not a.expect_model:
        return True
    mp = server_model_path(a.base_url)
    if mp is not None and a.expect_model in mp:
        return True
    if mp is not None:
        print(f"{now()} port held by other model ({mp}); waiting 30s", flush=True)
        time.sleep(30)
        return False
    # server down: restart if we manage it
    if a.server_tag:
        print(f"{now()} server down; starting {a.server_tag}", flush=True)
        cmd = [str(BASE / "llama_server_ctl.sh"), "start", a.server_tag,
               a.server_ctx, a.server_flash, a.server_kv]
        if a.server_gguf:
            cmd.append(a.server_gguf)
        subprocess.run(cmd, capture_output=True)
        mp = server_model_path(a.base_url)
        return mp is not None and a.expect_model in mp
    time.sleep(10)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--outprefix", required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:11434")
    ap.add_argument("--items", default=str(BASE / "eval_v2.jsonl"))
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-tokens", type=int, default=384)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--poll", type=float, default=0.002)
    ap.add_argument("--label", default="")
    ap.add_argument("--backend", choices=("openai", "ollama-native"), default="openai")
    ap.add_argument("--expect-model", default="")
    ap.add_argument("--server-tag", default="")
    ap.add_argument("--server-ctx", default="8192")
    ap.add_argument("--server-flash", default="on")
    ap.add_argument("--server-kv", default="f16")
    ap.add_argument("--server-gguf", default="")
    a = ap.parse_args()

    items = read_jsonl(a.items)
    rs = items_ruleset(items)
    check_rules_only(items)
    if a.limit:
        items = items[: a.limit]
    tools = load_tools(rs)
    spec = tools_by_name(tools)
    backend = backend_openai.Backend(a.base_url, a.model, a.temperature, a.max_tokens, 1)
    def native_one(messages, tools, seed):
        body = {"model": a.model, "messages": messages, "tools": tools, "stream": False,
                "think": False,
                "options": {"temperature": a.temperature, "seed": seed, "num_predict": a.max_tokens}}
        req = urllib.request.Request(a.base_url.rstrip("/") + "/api/chat",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read())
            msg = d.get("message", {})
            return {"content": msg.get("content") or "", "tool_calls": msg.get("tool_calls"),
                    "usage": {"prompt_eval_count": d.get("prompt_eval_count"),
                              "eval_count": d.get("eval_count"),
                              "thinking_chars": len(msg.get("thinking") or "")}}
        except Exception as e:
            return {"content": "", "tool_calls": None, "error": str(e)[:200]}

    def do_call(messages, tools, seed):
        return native_one(messages, tools, seed) if a.backend == "ollama-native" else backend._one(messages, tools, seed)


    outp = Path(a.outprefix + ".jsonl")
    outp.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if outp.exists() and outp.stat().st_size > 0:
        rows = [json.loads(l) for l in open(outp)]
        idxs = [r["idx"] for r in rows]
        assert idxs == list(range(len(rows))), f"resume rows not contiguous: {idxs[:5]}..."
        print(f"{now()} resume: {len(rows)} rows present", flush=True)
    done = len(rows)

    items_sha = hashlib.sha256(Path(a.items).read_bytes()).hexdigest()
    t0 = time.time()
    waited = 0.0
    last_portal_check = 0.0
    preloaded = False
    idx = done
    with open(outp, "a") as f:
        while idx < len(items):
            w0 = time.time()
            while match_live():
                time.sleep(a.poll)
            waited += time.time() - w0
            if not preloaded:
                preload(a.base_url, a.model)
                preloaded = True
            if time.time() - last_portal_check > 45:
                last_portal_check = time.time()
                # Two consecutive slow reads 5 s apart before pausing:
                # a single slow read at a match handoff is league load,
                # not Casey interactive use.
                if portal_slow():
                    time.sleep(5)
                    if portal_slow():
                        print(f"{now()} portal slow x2; pausing 60s (item {idx})", flush=True)
                        time.sleep(60)
                        waited += 65
                        continue
            if not ensure_server(a):
                continue
            it0 = time.time()
            lockf = open(BASE / "eval-inference.lock", "w")
            fcntl.flock(lockf, fcntl.LOCK_EX)
            try:
                reply = do_call(items[idx]["messages"], tools, a.seed * 100003 + idx)
            finally:
                try:
                    fcntl.flock(lockf, fcntl.LOCK_UN); lockf.close()
                except Exception:
                    pass
            lat = time.time() - it0
            if reply.get("error"):
                print(f"{now()} item {idx} backend error ({reply['error'][:80]}); retrying in 10s", flush=True)
                time.sleep(10)
                continue
            overlapped = match_live()
            row = dict(score_item(items[idx], reply, spec), seed=a.seed, reply=reply, idx=idx,
                       latency_s=round(lat, 3), overlapped=overlapped,
                       waited_before_s=round(time.time() - w0 - lat, 1))
            rows.append(row)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            if idx % 10 == 0 or idx == len(items) - 1:
                print(f"{now()} item {idx}/{len(items)} lat={lat:.2f}s overlapped={overlapped} "
                      f"waited_total={waited:.0f}s", flush=True)
            idx += 1
    agg = aggregate(rows)
    summary = {
        "model": a.model, "backend": a.backend, "base_url": a.base_url,
        "items": len(items), "seeds": [a.seed], "label": a.label,
        "conditions": {"items_file": a.items, "items_sha256": items_sha,
                       "temperature": a.temperature, "max_tokens": a.max_tokens,
                       "per_item_seed": "seed*100003+idx", "ruleset": rs,
                       "runner": "run_eval_guarded2.py (seat a)"},
        "agreement": agg["agreement"],
        "per_seed": {str(a.seed): dict(agg, seconds=round(time.time() - t0, 1),
                                       waited_s=round(waited, 1),
                                       latency=lat_stats(rows))},
    }
    Path(a.outprefix + "-summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
