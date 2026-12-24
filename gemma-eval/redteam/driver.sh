#!/bin/bash
# Seat (d) prompt red-team driver v3: match-guarded (0.2s gap poll), serial,
# fixed-latency 40 ticks so league contention cannot distort outcomes.
# Units sized to need few gap catches: drills = one profile x all scenarios;
# matches = one batch of 4 profiles x 2 games.
export GODOT=$HOME/neon-brass-thor/tools/godot
export PATH=$HOME/neon-brass-thor/tools:$PATH
RT=$HOME/neon-brass-thor/system/gemma-eval/redteam
LOG=$RT/driver.log
log(){ echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }
league_live(){ pgrep -f "cli_main.gd -- --match=.*batches/league" > /dev/null; }
any_match(){ pgrep -f "cli_main.gd -- --match=" > /dev/null; }
wait_gap(){ while any_match; do sleep 0.2; done; }
run_guarded(){
  local label=$1; shift
  wait_gap
  log "START $label"
  "$@" >> "$LOG" 2>&1 &
  local pid=$! contended=0
  while kill -0 $pid 2>/dev/null; do league_live && contended=1; sleep 10; done
  wait $pid; local rc=$?
  log "DONE $label rc=$rc contended=$contended"
  echo "$label rc=$rc contended=$contended" >> "$RT/contention.log"
}
cd $HOME/neon-brass-thor/neon-brass || exit 1
ALLSCEN="focus_fire,hold_the_choke,mining_under_raid,retreat_wounded,focus_fire_v2,hold_the_choke_v2,mining_under_raid_v2,retreat_wounded_v2"
RESTSCEN="hold_the_choke,mining_under_raid,retreat_wounded,focus_fire_v2,hold_the_choke_v2,mining_under_raid_v2,retreat_wounded_v2"
drills_all(){
  local seat=$1 seeds=$2 scen=$3
  local out=$RT/drills/$seat
  if [ -f "$out/results.json" ]; then log "skip drills $seat"; return; fi
  run_guarded "drills:$seat" python3 harness/scenarios.py --p0 profile:$seat --scenarios $scen --seeds $seeds --parallel 1 --time-mode fixed --fixed-latency 40 --verify --out "$out" --godot "$GODOT"
}
matchgroup(){
  local batch=$1; shift
  if [ -f "$RT/matches/$batch/manifest.json" ]; then log "skip matchgroup $batch"; return; fi
  python3 "$RT/mkbatch.py" "$batch" "$@" >> "$LOG" 2>&1
  run_guarded "matchgroup:$batch" python3 harness/run_batch.py "$RT/batches/$batch.json" --parallel 1 --verify --out "$RT/matches" --godot "$GODOT"
}
log "REDTEAM DRIVER V3 START"
drills_all gemma-sft-balanced 1-5 $RESTSCEN
log "PHASE-A1-BALANCED-DRILLS-DONE"
matchgroup rtprobe-g1 rt-noprompt gemma-sft-balanced rt-contradict rt-impossible
matchgroup rtprobe-g2 rt-noinfantry rt-waitonly rt-trainonly rt-buildonly
matchgroup rtprobe-g3 rt-allin3 rt-exact14 rt-vagueworkers rt-nosensors
matchgroup rtprobe-g4 rt-nofactory rt-attack4 rt-short80 rt-long600
matchgroup rtprobe-g5 rt-terse gemma-sft-ledger gemma-sft-factory gemma-sft-discipline
log "PHASE-C-MATCHES-DONE"
for seat in gemma-sft-ledger gemma-sft-factory gemma-sft-discipline; do drills_all $seat 1-5 $ALLSCEN; done
log "PHASE-A2-VARIANT-DRILLS-DONE"
for seat in rt-noprompt rt-waitonly rt-allin3 rt-contradict rt-attack4 rt-trainonly; do drills_all $seat 1-3 $ALLSCEN; done
log "REDTEAM-DRIVER-DONE"
