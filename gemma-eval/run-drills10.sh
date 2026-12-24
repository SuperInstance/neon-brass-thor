#!/bin/bash
# Drills battery v2: per-scenario invocations, match-guarded, contention logged.
export GODOT=$HOME/neon-brass-thor/tools/godot
export PATH=$HOME/neon-brass-thor/tools:$PATH
LOG=~/neon-brass-thor/system/gemma-eval/drills-driver.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
match_live(){ pgrep -f "cli_main.gd -- --match=" > /dev/null; }
while ! grep -q DECISION-EVAL-BATTERY-DONE ~/neon-brass-thor/system/gemma-eval/driver2.log 2>/dev/null; do sleep 60; done
log "decision eval done; drills battery starting"
cd ~/neon-brass-thor/neon-brass
run_one(){
  seat=$1; ruleset=$2; scen=$3
  label=$(echo $seat | tr ":" "-")
  out=~/neon-brass-thor/system/gemma-eval/drills10/$label-$ruleset-$scen
  if [ -f $out/results.json ]; then log "skip $seat $scen"; return; fi
  while match_live; do sleep 5; done
  log "drills $seat $scen start"
  python3 harness/scenarios.py --p0 profile:$seat --scenarios $scen --seeds 1-10 --parallel 1 --verify --out $out --godot $GODOT >> $LOG 2>&1 &
  pid=$!
  contended=0
  while kill -0 $pid 2>/dev/null; do
    # contention = a match godot that is not our drill (drills use --scenario= or match config with scenario; check for league match configs)
    if pgrep -f "cli_main.gd -- --match=.*batches/league" > /dev/null; then contended=1; fi
    sleep 10
  done
  wait $pid; rc=$?
  log "drills $seat $scen done rc=$rc contended=$contended"
  echo "$seat $scen contended=$contended" >> ~/neon-brass-thor/system/gemma-eval/drills10/contention.log
}
mkdir -p ~/neon-brass-thor/system/gemma-eval/drills10
for seat in gemma-sft-balanced qwen35-rusher; do
  for scen in focus_fire hold_the_choke mining_under_raid retreat_wounded; do run_one $seat v1 $scen; done
  for scen in focus_fire_v2 hold_the_choke_v2 mining_under_raid_v2 retreat_wounded_v2; do run_one $seat v2 $scen; done
done
log "DRILLS10-DONE"
