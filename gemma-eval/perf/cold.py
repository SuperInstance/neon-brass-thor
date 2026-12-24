#!/usr/bin/env python3
"""Seat (b) cold-load test: match-free only. ollama stop neon-brass-gemma, timed first
generate (cold), warm reps, restore loaded with keep_alive. Records api/ps + RSS."""
import json, os, subprocess, sys, time, urllib.request
sys.path.insert(0, os.path.expanduser("~/neon-brass-thor/system/gemma-eval/perf"))
import probe

def ps():
    with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as r:
        return json.load(r)

def runner_rss():
    r = subprocess.run(["bash", "-c", "ps -eo pid,rss,cmd | grep -E 'ollama.*llama-server|/usr/local/lib/ollama' | grep -v grep"], capture_output=True, text=True)
    return r.stdout.strip()

out = []
probe.wait_match_free("cold")
print("match-free; stopping neon-brass-gemma", flush=True)
print("ps before:", [m["name"] for m in ps()["models"]], flush=True)
subprocess.run(["ollama", "stop", "neon-brass-gemma"], capture_output=True, text=True)
time.sleep(2)
print("ps after stop:", [m["name"] for m in ps()["models"]], flush=True)
item = probe.PICKS[1]
msgs, tools = probe.build(item, "full")
for i, tag in enumerate(["cold", "warm1", "warm2"]):
    probe.wait_match_free("cold")
    t0 = time.time()
    res = probe.ollama_rep(msgs, tools)
    wall = time.time() - t0
    p = ps()
    gem = [m for m in p["models"] if "gemma" in m["name"]]
    row = dict(tag=tag, wall_s=round(wall, 3), **res,
               size_vram=gem[0]["size_vram"] if gem else None,
               size=gem[0]["size"] if gem else None,
               ctx=gem[0]["context_length"] if gem else None,
               runner_rss=runner_rss())
    out.append(row); print(json.dumps(row), flush=True)
# restore loaded state with keep_alive 30m via a tiny generate
body = {"model": "neon-brass-gemma", "prompt": "ok", "stream": False, "keep_alive": "30m", "options": {"num_predict": 1}}
req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=120) as r:
    r.read()
print("restored; ps:", [(m["name"], m.get("expires_at")) for m in ps()["models"]], flush=True)
with open(os.path.expanduser("~/neon-brass-thor/system/gemma-eval/perf/cold-load.json"), "w") as f:
    json.dump(out, f, indent=1)
print("COLD DONE")
