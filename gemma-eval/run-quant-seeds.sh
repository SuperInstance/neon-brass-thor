#!/bin/bash
# Seat (a) quant-ladder seed completion (programme section 3: 3 seeds
# per quant; f16 s0 delta +0.0344 vs q4_0 base also crosses the 0.01
# expansion trigger). Waits for FAOFF-SEEDS-DONE and for the SFT
# progression s0 summaries (serialises port-18080 server swaps behind
# the progression arms), then runs seeds 1 and 2 for f16, q8_0,
# q5_k_m, q4_k_m with the identical server-managed invocation as the
# variants chain s0 runs. Match-guarded + lock-serialised.
cd ~/neon-brass-thor/system/gemma-eval
Q=$HOME/neon-brass-thor/system/gemma-eval/quants
LOG=~/neon-brass-thor/system/gemma-eval/quant-seeds.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
log "QUANT-SEEDS-WATCHER-START (waiting for FAOFF-SEEDS-DONE + progression s0 summaries)"
while ! grep -q FAOFF-SEEDS-DONE faoff-seeds.log 2>/dev/null; do sleep 60; done
while [ ! -f results/ls-v2d-s0-summary.json ] || [ ! -f results/ls-v2f-s0-summary.json ]; do sleep 60; done
log "gates clear; quant seed completion begins"
run_quant(){
  tag=$1; seed=$2; out=ls-$tag-s$seed
  gguf=$Q/neon-brass-e2b-sft-v2g-c610_$tag.gguf
  expect=$tag
  if [ -f results/$out-summary.json ] && grep -q agreement results/$out-summary.json; then
    log "skip $out (summary present)"; return
  fi
  ./llama_server_ctl.sh stop
  ./llama_server_ctl.sh start $tag 8192 on f16 "$gguf" || { log "server start failed for $tag"; return; }
  log "start $out"
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed $seed \
    --outprefix results/$out --base-url http://127.0.0.1:18080 \
    --items $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl \
    --label "llama-server $tag" \
    --expect-model "$expect" --server-tag $tag --server-ctx 8192 \
    --server-flash on --server-kv f16 --server-gguf "$gguf" >> $LOG 2>&1
  log "done $out rc=$?"
}
for tag in f16 q8_0 q5_k_m q4_k_m; do
  run_quant $tag 1
  run_quant $tag 2
done
log "QUANT-SEEDS-DONE"
