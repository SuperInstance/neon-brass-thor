#!/bin/bash
# Seat (b) full probe sequence. Waits for the running ollama-main probe, then runs
# ctx16k, decode-synth, cold-load, and llama-server variant blocks. Every step is
# match-guarded internally. Logs to sequence.log.
cd ~/neon-brass-thor/system/gemma-eval/perf
exec >> sequence.log 2>&1
echo "=== sequence start $(date -u +%H:%M:%S)"
if [ -f probe.pid ]; then
  P=$(cat probe.pid)
  while kill -0 "$P" 2>/dev/null; do sleep 10; done
  echo "ollama-main probe finished $(date -u +%H:%M:%S)"
fi
python3 probe.py ollama-thinkon
python3 probe.py ollama-ctx16k
python3 probe.py decode-synth
python3 cold.py
# llama variants: base(fa on, kv f16, ctx 8192), fa off, kv q8_0, ctx 16384, fa-on+kvq8+ctx16k
./llama-block.sh fa-on-f16-ctx8k    -c 8192  --flash-attn on  --cache-type-k f16  --cache-type-v f16
./llama-block.sh fa-off-f16-ctx8k   -c 8192  --flash-attn off --cache-type-k f16  --cache-type-v f16
./llama-block.sh fa-on-q8-ctx8k     -c 8192  --flash-attn on  --cache-type-k q8_0 --cache-type-v q8_0
./llama-block.sh fa-on-f16-ctx16k   -c 16384 --flash-attn on  --cache-type-k f16  --cache-type-v f16
./llama-block.sh fa-on-q8-ctx16k    -c 16384 --flash-attn on  --cache-type-k q8_0 --cache-type-v q8_0
echo "=== sequence done $(date -u +%H:%M:%S)"
# quant latency blocks (section 6): wait for each GGUF to exist and stabilise, then base-args block
for q in q8_0 q5_k_m q4_k_m; do
  F=~/neon-brass-thor/system/gemma-eval/quants/neon-brass-e2b-sft-v2g-c610_$q.gguf
  while [ ! -f "$F" ] || pgrep -f "llama-quantize.*$q" >/dev/null; do sleep 30; done
  sha256sum "$F" > "quant-$q.sha256"
  GGUF="$F" ./llama-block.sh "quant-$q" -c 8192 --flash-attn on --cache-type-k f16 --cache-type-v f16
done
echo "=== quant blocks done $(date -u +%H:%M:%S)"
