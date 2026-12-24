#!/bin/bash
# Seat (a) llama-server screening chain (serialised with the Ollama
# baseline through eval-inference.lock; every runner is match-guarded).
cd ~/neon-brass-thor/system/gemma-eval
log(){ echo "$(date -u +%FT%TZ) $*"; }
log "LS-CHAIN-START"
./llama_server_ctl.sh start base 8192 on f16
rc=$?
if [ $rc -ne 0 ]; then log "server start failed rc=$rc; aborting chain"; exit $rc; fi
python3 probe_ls.py
log "probe_ls done rc=$?"
python3 run_eval_guarded2.py --model neon-brass-gemma --seed 0 \
  --outprefix results/ls-q4_0-base-s0 --base-url http://127.0.0.1:18080 \
  --label "llama-server q4_0 ctx8192 fa-on kv-f16"
log "ls-base s0 done rc=$?"
python3 run_eval_guarded2.py --model neon-brass-gemma --seed 0 \
  --outprefix results/ollama-native-nothink-s0 --backend ollama-native \
  --label "ollama native api think:false"
log "ollama-native s0 done rc=$?"
log "LS-CHAIN-DONE"
