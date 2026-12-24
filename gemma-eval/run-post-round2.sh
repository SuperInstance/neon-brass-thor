#!/bin/bash
# Seat (a) post-round-2 completion chain. Waits for round2.done, then
# runs the Ollama baseline battery (9 runs) with the native think:false
# arm after the Gemma seeds. All runners match-guarded + lock-serialised
# (PM-AR matches, if still running, pause items as usual). Writes
# DECISION-EVAL-BATTERY-DONE to driver2.log when the 9 baseline runs
# are complete (drills lane gate).
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/post-round2.log
D2=~/neon-brass-thor/system/gemma-eval/driver2.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; echo "$(date -u +%FT%TZ) $*" >> $D2; }
missing(){ [ ! -f results/$1-s$2-summary.json ] || ! grep -q agreement results/$1-s$2-summary.json; }
log "POST-ROUND2-CHAIN-START (waiting for round2.done)"
while [ ! -f ~/neon-brass-thor/system/results/round2.done ]; do sleep 60; done
log "round2.done present; baseline battery begins"
run_one(){
  model=$1; seed=$2; backend=${3:-openai}; out=$4; label=$5
  if [ -f results/$out-summary.json ] && grep -q agreement results/$out-summary.json; then
    log "skip $out (summary present)"; return
  fi
  log "start $out"
  python3 run_eval_guarded2.py --model "$model" --seed $seed --backend $backend \
    --outprefix results/$out --label "$label" >> $LOG 2>&1
  log "done $out rc=$?"
}
for seed in 0 1 2; do run_one neon-brass-gemma $seed openai neon-brass-gemma-s$seed "baseline-ollama"; done
run_one neon-brass-gemma 0 ollama-native ollama-native-nothink-s0 "ollama native api think:false"
for seed in 0 1 2; do run_one llama3.2:3b $seed openai llama3.2_3b-s$seed "baseline-ollama"; done
for seed in 0 1 2; do run_one qwen3.5:9b $seed openai qwen3.5_9b-s$seed "baseline-ollama"; done
log "DECISION-EVAL-BATTERY-DONE"
log "POST-ROUND2-CHAIN-DONE"
