#!/bin/bash
# Seat (a) native think:false seed expansion (pre-registered rule fired
# 2026-12-21: native s0 agreement 0.2449 vs baseline s0 0.0390, delta
# +0.206 > 0.01). Waits for DECISION-EVAL-BATTERY-DONE in driver2.log
# (drills gate releases first), then runs native seeds 1 and 2 with the
# identical runner invocation as s0. Match-guarded + lock-serialised.
cd ~/neon-brass-thor/system/gemma-eval
LOG=~/neon-brass-thor/system/gemma-eval/native-seeds.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
log "NATIVE-SEEDS-WATCHER-START (waiting for DECISION-EVAL-BATTERY-DONE)"
while ! grep -q DECISION-EVAL-BATTERY-DONE driver2.log 2>/dev/null; do sleep 60; done
log "battery marker present; native seed expansion begins"
run_one(){
  seed=$1; out=ollama-native-nothink-s$seed
  if [ -f results/$out-summary.json ] && grep -q agreement results/$out-summary.json; then
    log "skip $out (summary present)"; return
  fi
  log "start $out"
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed $seed --backend ollama-native \
    --outprefix results/$out --label "ollama native api think:false" >> $LOG 2>&1
  log "done $out rc=$?"
}
run_one 1
run_one 2
log "NATIVE-SEEDS-DONE"
