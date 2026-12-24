#!/bin/bash
# Seat (a) ls q4_0 base seed completion (s1/s2). Recreated
# 2026-12-22 ~06:40Z: the original script file was 0 bytes
# (stdin-write race), so no watcher ever ran; variants chain
# completed 06:32Z without releasing base seeds. Identical
# server-managed invocation to the variants-chain s0 arms.
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/ls-base-seeds.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
log "BASE-SEEDS-WATCHER-START (recreated; waiting for VARIANTS-CHAIN-DONE)"
while ! grep -q VARIANTS-CHAIN-DONE ls-variants.log 2>/dev/null; do sleep 30; done
log "variants chain done; base seed completion begins"
run_seed(){
  seed=$1; out=ls-q4_0-base-s$seed
  gguf=$HOME/neon-brass-thor/system/gemma-eval/gguf/neon-brass-e2b-sft-v2g-c610_q4_0.gguf
  if [ -f results/$out-summary.json ]; then log "skip $out (summary present)"; return; fi
  ./llama_server_ctl.sh stop
  ./llama_server_ctl.sh start base 8192 on f16 "$gguf" || { log "server start failed for base s$seed"; return; }
  log "start $out"
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed $seed \
    --outprefix results/$out --base-url http://127.0.0.1:18080 \
    --items $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl \
    --label "llama-server base" \
    --expect-model "q4_0" --server-tag base --server-ctx 8192 \
    --server-flash on --server-kv f16 --server-gguf "$gguf" >> $LOG 2>&1
  log "done $out rc=$?"
}
run_seed 1
run_seed 2
log "BASE-SEEDS-DONE"
