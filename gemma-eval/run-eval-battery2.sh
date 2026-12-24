#!/bin/bash
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/driver2.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
missing(){ [ ! -f results/$1-s$2-summary.json ] || ! grep -q agreement results/$1-s$2-summary.json; }
for pass in 1 2 3 4 5; do
  alldone=1
  for model in neon-brass-gemma llama3.2:3b qwen3.5:9b; do
    safe=$(echo $model | tr ":/" "__")
    for seed in 0 1 2; do
      if missing $safe $seed; then
        alldone=0
        log "start $model s$seed (pass $pass)"
        python3 run_eval_guarded.py $model $seed results/$safe-s$seed >> $LOG 2>&1
        log "done $model s$seed rc=$?"
      fi
    done
  done
  [ $alldone -eq 1 ] && break
done
log "DECISION-EVAL-BATTERY-DONE"
