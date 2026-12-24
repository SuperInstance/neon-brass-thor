#!/bin/bash
# Seat (a) baseline driver: 3 models x 3 seeds on eval_v2.jsonl via Ollama,
# guarded per item against live league matches. Resumable: completed
# summaries are skipped, partial rows resume inside the runner.
# Writes DECISION-EVAL-BATTERY-DONE to driver2.log at the end (the drills
# lane gates on that marker).
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/eval-driver.log
D2=~/neon-brass-thor/system/gemma-eval/driver2.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; echo "$(date -u +%FT%TZ) $*" >> $D2; }
missing(){ [ ! -f results/$1-s$2-summary.json ] || ! grep -q agreement results/$1-s$2-summary.json; }
log "BASELINE-DRIVER-START (seat a takeover)"
for model in neon-brass-gemma llama3.2:3b qwen3.5:9b; do
  safe=$(echo $model | tr ":/" "__")
  for seed in 0 1 2; do
    if missing $safe $seed; then
      log "start $model s$seed"
      python3 run_eval_guarded2.py --model "$model" --seed $seed \
        --outprefix results/$safe-s$seed --label "baseline-ollama" >> $LOG 2>&1
      log "done $model s$seed rc=$?"
    else
      log "skip $model s$seed (summary present)"
    fi
  done
done
log "DECISION-EVAL-BATTERY-DONE"
