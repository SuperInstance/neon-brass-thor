#!/usr/bin/env python3
"""Ollama serving-stack probes (seat (a)). Guarded: waits for a match gap,
runs 3 requests serially, writes probe-ollama.json.
P1 prompt_tokens for item 0 (context-truncation check).
P2 seed repeatability: same request twice, seed 42000.
P3 reply inspection: thinking markers, content/tool_calls shape.
"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path
BASE = Path.home() / "neon-brass-thor/system/gemma-eval"
sys.path.insert(0, str(BASE / "halo-src/competition/neon_brass/halo_task"))
from items import read_jsonl
from score import load_tools

def live():
    return subprocess.run(["pgrep", "-f", "cli_main.gd -- --matc[h]="], capture_output=True).returncode == 0

items = read_jsonl(str(BASE / "eval_v2.jsonl"))
tools = load_tools("v2")
it = items[0]

def call(seed, max_tokens=384):
    body = {"model": "neon-brass-gemma", "messages": it["messages"], "tools": tools,
            "temperature": 0.7, "max_tokens": max_tokens, "seed": seed, "stream": False,
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request("http://127.0.0.1:11434/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read())
    return d, time.time() - t0

print("waiting for gap...", flush=True)
while live():
    time.sleep(0.5)
print("gap; probing", flush=True)
out = {}
d1, lat1 = call(42000)
out["p1_usage"] = d1.get("usage")
out["p1_latency_s"] = round(lat1, 3)
msg1 = d1["choices"][0]["message"]
out["p1_finish"] = d1["choices"][0].get("finish_reason")
out["p3_content_head"] = (msg1.get("content") or "")[:600]
out["p3_content_len"] = len(msg1.get("content") or "")
out["p3_tool_calls"] = msg1.get("tool_calls")
out["p3_keys"] = sorted(msg1.keys())
print("P1 usage:", out["p1_usage"], "lat", lat1, flush=True)
if live():
    print("match started; waiting for next gap for P2", flush=True)
    while live():
        time.sleep(0.5)
d2, lat2 = call(42000)
msg2 = d2["choices"][0]["message"]
out["p2_latency_s"] = round(lat2, 3)
out["p2_identical_content"] = (msg1.get("content") or "") == (msg2.get("content") or "")
out["p2_identical_tool_calls"] = msg1.get("tool_calls") == msg2.get("tool_calls")
out["p2_usage"] = d2.get("usage")
print("P2 identical content:", out["p2_identical_content"],
      "tool_calls:", out["p2_identical_tool_calls"], flush=True)
(BASE / "probe-ollama.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print("wrote probe-ollama.json")
