#!/bin/bash
# Seat (a) v2f seed completion (s1/s2). Coordinator rule:
# full 3 seeds if within noise of v2g or better; v2f s0
# paired vs v2g -0.0268 (CI -0.065..+0.011) includes zero,
# so expansion fires. Waits for QUANT-SEEDS-DONE to
# serialise port-18080 server swaps behind the quant ladder.
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/v2f-seeds.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
log "V2F-SEEDS-WATCHER-START (waiting for Q8-RETRY-DONE)"
while ! grep -q Q8-RETRY-DONE q8-retry.log 2>/dev/null; do sleep 60; done
log "q8 retry done; v2f seed completion begins"
run_seed(){
  seed=$1; out=ls-v2f-s$seed
  gguf=$(ls ~/neon-brass-thor/downloads/wide-acquire/*v2f*.gguf 2>/dev/null | head -1)
  if [ -z "$gguf" ]; then log "no v2f GGUF found; skipping s$seed"; return; fi
  if [ -f results/$out-summary.json ]; then log "skip $out (summary present)"; return; fi
  ./llama_server_ctl.sh stop
  ./llama_server_ctl.sh start v2f 8192 on f16 "$gguf" || { log "server start failed for v2f s$seed"; return; }
  log "start $out gguf=$gguf"
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed $seed \
    --outprefix results/$out --base-url http://127.0.0.1:18080 \
    --items $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl \
    --label "llama-server v2f q4_0 ctx8192 fa-on kv-f16" \
    --expect-model "v2f" --server-tag v2f --server-ctx 8192 \
    --server-flash on --server-kv f16 --server-gguf "$gguf" >> $LOG 2>&1
  log "done $out rc=$?"
}
run_seed 1
run_seed 2
log "V2F-SEEDS-DONE"
