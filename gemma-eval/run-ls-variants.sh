#!/bin/bash
# Seat (a) llama-server variant + trim + quant screening chain.
# Waits for the base s0 summary, then runs one-factor-at-a-time serving
# variants (seed 0), observation trims on the base configuration, then
# quant ladder (f16, q8_0, q5_k_m, q4_k_m; seed 0). Every runner is
# match-guarded, lock-serialised, and server-managed (expected-model
# check on port 18080, shared with league L4 brackets one at a time).
cd ~/neon-brass-thor/system/gemma-eval
Q=$HOME/neon-brass-thor/system/gemma-eval/quants
log(){ echo "$(date -u +%FT%TZ) $*"; }
log "VARIANTS-CHAIN-START (waiting for ls-q4_0-base-s0 summary)"
while [ ! -f results/ls-q4_0-base-s0-summary.json ]; do sleep 30; done
log "base s0 summary present; variants begin"

run_variant(){
  tag=$1; ctx=$2; flash=$3; kv=$4; out=$5; items=${6:-$HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl}
  gguf=${7:-$HOME/neon-brass-thor/system/gemma-eval/gguf/neon-brass-e2b-sft-v2g-c610_q4_0.gguf}
  expect=$(basename $gguf | sed "s/neon-brass-e2b-sft-v2g-c610_//; s/.gguf//")
  if [ -f results/$out-summary.json ]; then log "skip $out (summary present)"; return; fi
  ./llama_server_ctl.sh stop
  ./llama_server_ctl.sh start $tag $ctx $flash $kv "$gguf" || { log "server start failed for $tag"; return; }
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed 0 \
    --outprefix results/$out --base-url http://127.0.0.1:18080 \
    --items "$items" --label "llama-server $tag" \
    --expect-model "$expect" --server-tag $tag --server-ctx $ctx \
    --server-flash $flash --server-kv $kv --server-gguf "$gguf"
  log "$out done rc=$?"
}

run_variant faoff 8192 off f16 ls-q4_0-faoff-s0
run_variant kvq8 8192 on q8_0 ls-q4_0-kvq8-s0
run_variant ctx16k 16384 on f16 ls-q4_0-ctx16k-s0
run_variant base 8192 on f16 ls-trim-t1-s0 $HOME/neon-brass-thor/system/gemma-eval/trim-t1.jsonl
run_variant base 8192 on f16 ls-trim-t2-s0 $HOME/neon-brass-thor/system/gemma-eval/trim-t2.jsonl
run_variant base 8192 on f16 ls-trim-t3-s0 $HOME/neon-brass-thor/system/gemma-eval/trim-t3.jsonl
run_variant f16 8192 on f16 ls-f16-s0 $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl $Q/neon-brass-e2b-sft-v2g-c610_f16.gguf
run_variant q8_0 8192 on f16 ls-q8_0-s0 $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl $Q/neon-brass-e2b-sft-v2g-c610_q8_0.gguf
run_variant q5_k_m 8192 on f16 ls-q5_k_m-s0 $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl $Q/neon-brass-e2b-sft-v2g-c610_q5_k_m.gguf
run_variant q4_k_m 8192 on f16 ls-q4_k_m-s0 $HOME/neon-brass-thor/system/gemma-eval/eval_v2.jsonl $Q/neon-brass-e2b-sft-v2g-c610_q4_k_m.gguf
log "VARIANTS-CHAIN-DONE"
