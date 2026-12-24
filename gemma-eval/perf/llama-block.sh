#!/bin/bash
# Seat (b): one llama-server variant block. Waits for match-free, starts server on :18080,
# records start-to-ready + memory, runs probe.py llama <variant>, stops server.
# Usage: llama-block.sh <variant> <extra server args...>
set -u
VARIANT="$1"; shift
cd ~/neon-brass-thor/system/gemma-eval/perf
GGUF=${GGUF:-/usr/share/ollama/.ollama/models/blobs/sha256-82c8dd64be015c1fa2a48a899bc16c13d3e89fb3bc072b0cc65f422a6149640a}
# Variant -> server args mapping (corrected 2026-12-20: earlier blocks passed no args,
# so FA/KV/ctx labels did not match the running server; see findings D-P9).
case "$VARIANT" in
  *fa-off-f16-ctx8k*) VARGS="-c 8192 -np 1 --flash-attn off --cache-type-k f16 --cache-type-v f16";;
  *fa-on-q8-ctx8k*)   VARGS="-c 8192 -np 1 --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0";;
  *fa-on-f16-ctx16k*) VARGS="-c 16384 -np 1 --flash-attn on --cache-type-k f16 --cache-type-v f16";;
  *fa-on-q8-ctx16k*)  VARGS="-c 16384 -np 1 --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0";;
  *fa-on-f16-ctx8k*)  VARGS="-c 8192 -np 1 --flash-attn on --cache-type-k f16 --cache-type-v f16";;
  *quant-*)           VARGS="-c 8192 -np 1 --flash-attn on --cache-type-k f16 --cache-type-v f16";;
  *) echo "UNKNOWN VARIANT $VARIANT" >&2; exit 1;;
esac
echo "variant args: $VARGS"
wait_free() { while pgrep -af "cli_main.gd" | grep -q tools/godot; do sleep 3; done; }
echo "== variant $VARIANT args: $*"
wait_free
echo "match-free at $(date -u +%H:%M:%S)"
free -g > "llama-$VARIANT-mem-before.txt"
curl -s http://127.0.0.1:11434/api/ps >> "llama-$VARIANT-mem-before.txt"
T0=$(date +%s.%N)
nohup ~/llama.cpp/build/bin/llama-server -m "$GGUF" --host 127.0.0.1 --port 18090 -ngl 999 --jinja --alias neon-brass-gemma $VARGS "$@" > "llama-$VARIANT-server.log" 2>&1 &
SPID=$!
echo "server pid $SPID"
for i in $(seq 1 120); do
  if curl -s http://127.0.0.1:18090/health | grep -q '"status":"ok"\|ok'; then break; fi
  sleep 1
done
T1=$(date +%s.%N)
python3 -c "print(f'start_to_ready_s={$T1-$T0:.2f}')" | tee "llama-$VARIANT-ready.txt"
ps -o pid,rss,vsz,etime,cmd -p $SPID >> "llama-$VARIANT-ready.txt" 2>/dev/null
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv >> "llama-$VARIANT-ready.txt"
free -g >> "llama-$VARIANT-ready.txt"
grep -iE "model size|kv|buffer|flash|context|n_ctx|offload" "llama-$VARIANT-server.log" | head -20 >> "llama-$VARIANT-ready.txt"
python3 probe.py llama "$VARIANT" 2>&1 | tee "probe-llama-$VARIANT.log"
# post-block memory (server still up)
{ ps -o pid,rss,vsz,etime,cmd -p $SPID; nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv; free -g; curl -s http://127.0.0.1:11434/api/ps; } > "llama-$VARIANT-mem-after.txt"
kill $SPID 2>/dev/null; sleep 3; kill -9 $SPID 2>/dev/null
echo "== variant $VARIANT done $(date -u +%H:%M:%S)"
