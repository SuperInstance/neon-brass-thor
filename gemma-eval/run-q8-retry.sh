#!/bin/bash
# Seat (a) q8_0 s2 retry. The quant-seeds chain skipped it
# 2026-12-23 16:20Z: llama_server_ctl start hit its 180 s
# health timeout under match contention and the chain moved
# on to q5_k_m. This watcher waits for QUANT-SEEDS-DONE,
# then retries the identical q8_0 s2 arm with up to 6 server
# start attempts. V2f seed completion queues behind it.
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/q8-retry.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
log "Q8-RETRY-WATCHER-START (waiting for QUANT-SEEDS-DONE)"
while ! grep -q QUANT-SEEDS-DONE quant-seeds.log 2>/dev/null; do sleep 60; done
out=ls-q8_0-s2
gguf=$HOME/neon-brass-thor/system/gemma-eval/quants/neon-brass-e2b-sft-v2g-c610_q8_0.gguf
if [ -f results/$out-summary.json ]; then log "skip $out (summary present)"; log "Q8-RETRY-DONE"; exit 0; fi
started=0
for attempt in 1 2 3 4 5 6; do
  ./llama_server_ctl.sh stop >> $LOG 2>&1
  if ./llama_server_ctl.sh start q8_0 8192 on f16 "$gguf" >> $LOG 2>&1; then
    started=1; log "server start ok attempt $attempt"; break
  fi
  log "server start failed attempt $attempt; retrying in 120s"
  sleep 120
done
if [ $started -ne 1 ]; then log "Q8-RETRY-FAILED server never healthy"; exit 1; fi
log "start $out"
python3 run_eval_guarded2.py --model neon-brass-gemma --seed 2 \
  --outprefix results/$out --base-url http://127.0.0.1:18080 \
  --items $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl \
  --label "llama-server q8_0" \
  --expect-model "q8_0" --server-tag q8_0 --server-ctx 8192 \
  --server-flash on --server-kv f16 --server-gguf "$gguf" >> $LOG 2>&1
log "done $out rc=$?"
log "Q8-RETRY-DONE"
