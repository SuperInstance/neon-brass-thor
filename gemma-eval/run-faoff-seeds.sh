#!/bin/bash
# Seat (a) fa-off seed completion (s1/s2; s0 paired delta
# -0.0154 crossed the 0.01 expansion trigger). Recreated
# 2026-12-22 ~06:40Z: the original script file was 0 bytes
# (stdin-write race), so no watcher ever ran. Waits for
# BASE-SEEDS-DONE, then identical server-managed invocation
# to the variants-chain faoff s0 arm.
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/faoff-seeds.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
log "FAOFF-SEEDS-WATCHER-START (recreated; waiting for BASE-SEEDS-DONE)"
while ! grep -q BASE-SEEDS-DONE ls-base-seeds.log 2>/dev/null; do sleep 60; done
log "base seeds done; faoff seed completion begins"
run_seed(){
  seed=$1; out=ls-q4_0-faoff-s$seed
  gguf=$HOME/neon-brass-thor/system/gemma-eval/gguf/neon-brass-e2b-sft-v2g-c610_q4_0.gguf
  if [ -f results/$out-summary.json ]; then log "skip $out (summary present)"; return; fi
  ./llama_server_ctl.sh stop
  ./llama_server_ctl.sh start faoff 8192 off f16 "$gguf" || { log "server start failed for faoff s$seed"; return; }
  log "start $out"
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed $seed \
    --outprefix results/$out --base-url http://127.0.0.1:18080 \
    --items $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl \
    --label "llama-server faoff" \
    --expect-model "q4_0" --server-tag faoff --server-ctx 8192 \
    --server-flash off --server-kv f16 --server-gguf "$gguf" >> $LOG 2>&1
  log "done $out rc=$?"
}
run_seed 1
run_seed 2
log "FAOFF-SEEDS-DONE"
