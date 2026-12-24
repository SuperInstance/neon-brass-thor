#!/bin/bash
# Decision-eval battery for the Gemma checkpoint lane. Serial, match-guarded:
# never runs while a league match godot is live (verify-replay is fine).
cd ~/neon-brass-thor/system/gemma-eval/halo-src/competition/neon_brass/halo_task
OUT=~/neon-brass-thor/system/gemma-eval/results
mkdir -p $OUT
LOG=~/neon-brass-thor/system/gemma-eval/driver.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
match_live(){ pgrep -f "cli_main.gd -- --match=" > /dev/null; }
wait_clear(){
  while match_live; do log "match live; waiting 30s"; sleep 30; done
}
for model in neon-brass-gemma llama3.2:3b qwen3.5:9b; do
  safe=$(echo $model | tr ":/" "__")
  for seed in 0 1 2; do
    if [ -f $OUT/$safe-s$seed-summary.json ]; then log "skip $model seed $seed (done)"; continue; fi
    wait_clear
    log "start $model seed $seed"
    python3 eval.py --backend openai --base-url http://127.0.0.1:11434 --model $model \
      --items ~/neon-brass-thor/system/gemma-eval/eval_v2.jsonl --seeds $seed \
      --out $OUT/$safe-s$seed.jsonl > $OUT/$safe-s$seed-summary.json 2>> $LOG
    log "done $model seed $seed rc=$?"
  done
done
log "DECISION-EVAL-BATTERY-DONE"
