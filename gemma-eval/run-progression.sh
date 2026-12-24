#!/bin/bash
# Seat (a) SFT-progression screening (coordinator note 2026-12-20
# 01:35Z): v2d/v2f seed-0 decision-eval on the identical llama-server
# arm as v2g (ctx8192, flash-attn on, KV f16, thinking off). Waits for
# (1) baseline battery done, (2) variants chain done (serialises port
# 18080 use), (3) hash-verified v2d/v2f GGUFs in downloads/ (wide lane
# owns downloads; this lane pulls nothing). Full 3 seeds decided from
# screening results (within noise of v2g or better), per coordinator.
cd ~/neon-brass-thor/system/gemma-eval
log(){ echo "$(date -u +%FT%TZ) $*"; }
log "PROGRESSION-CHAIN-START (waiting: battery marker, variants chain, v2d/v2f files)"
while ! grep -q DECISION-EVAL-BATTERY-DONE driver2.log 2>/dev/null; do sleep 60; done
log "baseline battery done"
while ! grep -q VARIANTS-CHAIN-DONE ls-variants.log 2>/dev/null; do sleep 60; done
log "variants chain done"
while ! grep -q BASE-SEEDS-DONE ls-base-seeds.log 2>/dev/null; do sleep 60; done
log "base seeds done"
while ! grep -q FAOFF-SEEDS-DONE faoff-seeds.log 2>/dev/null; do sleep 60; done
log "faoff seeds done"

run_prog(){
  ver=$1
  gguf=""
  for i in $(seq 1 288); do
    gguf=$(ls ~/neon-brass-thor/downloads/wide-acquire/*${ver}*.gguf ~/neon-brass-thor/downloads/*${ver}*.gguf ~/neon-brass-thor/system/gemma-eval/quants/*${ver}*.gguf 2>/dev/null | head -1)
    [ -n "$gguf" ] && break
    sleep 300
  done
  if [ -z "$gguf" ]; then log "no $ver GGUF after 24h; skipping"; return; fi
  out=ls-${ver}-s0
  if [ -f results/$out-summary.json ]; then log "skip $out (summary present)"; return; fi
  log "$ver GGUF: $gguf"
  ./llama_server_ctl.sh stop
  ./llama_server_ctl.sh start $ver 8192 on f16 "$gguf" || { log "server start failed for $ver"; return; }
  python3 run_eval_guarded2.py --model neon-brass-gemma --seed 0 \
    --outprefix results/$out --base-url http://127.0.0.1:18080 \
    --label "llama-server $ver q4_0 ctx8192 fa-on kv-f16" \
    --expect-model "$ver" --server-tag $ver --server-ctx 8192 \
    --server-flash on --server-kv f16 --server-gguf "$gguf"
  log "$out done rc=$?"
}

run_prog v2d
run_prog v2f
log "PROGRESSION-CHAIN-DONE"
