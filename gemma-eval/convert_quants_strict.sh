#!/bin/bash
# Strict-gated conversion (coordinator, 2026-12-19). Replaces convert_quants.sh,
# which fired on FETCH-DONE alone. Gate: all three shard .ok markers present AND
# sha256 of each shard matches the HF etag recorded in fetch.log. Any mismatch
# blocks conversion loudly.
GE=$HOME/neon-brass-thor/system/gemma-eval
LOG=$GE/convert.log
log(){ echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }
declare -A WANT=(
 [model-00001-of-00003.safetensors]=9ebcea1985a201703cd702b4bb5e3cfc4efddaa4e2b4c58fce3703baa456a11e
 [model-00002-of-00003.safetensors]=11d9b14c3c4d50d8d41d3afb72d76a47b1a869e658d7978714951a23e904ea3f
 [model-00003-of-00003.safetensors]=230b428d9bd964da6f86e34e34656635c84265803b41558e70cc84e2e339ef94
)
while true; do
  ok=1
  for f in "${!WANT[@]}"; do [ -f "$GE/merged-bf16/$f.ok" ] || ok=0; done
  [ $ok -eq 1 ] && break
  sleep 120
done
log "all shard .ok markers present; verifying hashes"
for f in "${!WANT[@]}"; do
  got=$(sha256sum "$GE/merged-bf16/$f" | awk '{print $1}')
  if [ "$got" != "${WANT[$f]}" ]; then log "CONVERT-BLOCKED $f got=$got want=${WANT[$f]}"; exit 1; fi
  log "hash OK $f"
done
log "hashes verified; converting"
mkdir -p "$GE/quants"
cd "$HOME/llama.cpp" || exit 1
nice -n 10 "$HOME/ml/.venv/bin/python" convert_hf_to_gguf.py "$GE/merged-bf16" --outfile "$GE/quants/neon-brass-e2b-sft-v2g-c610_f16.gguf" --outtype f16 >> "$LOG" 2>&1
log "f16 convert rc=$?"
for q in q8_0 q5_k_m q4_k_m; do
  nice -n 10 "$HOME/llama.cpp/build/bin/llama-quantize" "$GE/quants/neon-brass-e2b-sft-v2g-c610_f16.gguf" "$GE/quants/neon-brass-e2b-sft-v2g-c610_$q.gguf" $q >> "$LOG" 2>&1
  log "quantize $q rc=$?"
done
ls -la "$GE/quants/" >> "$LOG"
log "CONVERT-DONE"
