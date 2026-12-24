#!/usr/bin/env python3
"""llama-server probes (seat (a)): thinking-off verification + tokenize
counts for trim levels. Takes the shared inference flock; waits for a
match gap before the generation probe. /tokenize is CPU-only."""
import fcntl, json, subprocess, sys, time, urllib.request
from pathlib import Path
BASE = Path.home() / "neon-brass-thor/system/gemma-eval"
sys.path.insert(0, str(BASE / "halo-src/competition/neon_brass/halo_task"))
from items import read_jsonl
from score import load_tools

def live():
    return subprocess.run(["pgrep", "-f", "cli_main.gd -- --matc[h]="], capture_output=True).returncode == 0

def post(path, body, timeout=300):
    req = urllib.request.Request("http://127.0.0.1:18080" + path,
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

items = read_jsonl(str(BASE / "eval_v2.jsonl"))
tools = load_tools("v2")
out = {}

# tokenize: render via /apply-template? llama-server tokenizes raw text;
# approximate prompt tokens by tokenizing system+user+tools JSON text is
# misleading. Instead: use chat completions usage from the probe call for
# item 0, and /tokenize on message texts for trim deltas (same text the
# template embeds). Record both, labelled.
def tok(text):
    return len(post("/tokenize", {"content": text})["tokens"])

for name, path in [("full", "eval_v2.jsonl"), ("t1", "trim-t1.jsonl"),
                   ("t2", "trim-t2.jsonl"), ("t3", "trim-t3.jsonl")]:
    rows = read_jsonl(str(BASE / path))
    import statistics
    sys_t = [tok(r["messages"][0]["content"]) for r in rows[:30]]
    usr_t = [tok(r["messages"][1]["content"]) for r in rows]
    out[f"tokens_{name}"] = {"system_median_first30": int(statistics.median(sys_t)),
                             "user_median": int(statistics.median(usr_t)),
                             "user_total": sum(usr_t)}
    print(name, out[f"tokens_{name}"], flush=True)

print("waiting for gap + lock for generation probe...", flush=True)
lockf = open(BASE / "eval-inference.lock", "w")
while True:
    while live():
        time.sleep(0.5)
    fcntl.flock(lockf, fcntl.LOCK_EX)
    if not live():
        break
    fcntl.flock(lockf, fcntl.LOCK_UN)
body = {"model": "neon-brass-gemma", "messages": items[0]["messages"], "tools": tools,
        "temperature": 0.7, "max_tokens": 384, "seed": 42000, "stream": False,
        "chat_template_kwargs": {"enable_thinking": False}}
t0 = time.time()
d = post("/v1/chat/completions", body)
lat = time.time() - t0
fcntl.flock(lockf, fcntl.LOCK_UN); lockf.close()
msg = d["choices"][0]["message"]
out["gen_usage"] = d.get("usage")
out["gen_latency_s"] = round(lat, 3)
out["gen_finish"] = d["choices"][0].get("finish_reason")
out["gen_content"] = (msg.get("content") or "")[:500]
out["gen_content_len"] = len(msg.get("content") or "")
out["gen_reasoning_len"] = len(msg.get("reasoning_content") or msg.get("reasoning") or "")
out["gen_tool_calls"] = msg.get("tool_calls")
out["gen_keys"] = sorted(msg.keys())
print("usage:", out["gen_usage"], "lat:", lat, "reasoning_len:", out["gen_reasoning_len"], flush=True)
(BASE / "probe-ls.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print("wrote probe-ls.json")
