#!/bin/bash
# Convert merged bf16 -> f16 GGUF -> q8_0/q5_k_m/q4_k_m. Fires on FETCH-DONE.
GE=~/neon-brass-thor/system/gemma-eval
LOG=$GE/convert.log
log(){ echo "$(date -u +%FT%TZ) $*" >> $LOG; }
while ! grep -q FETCH-DONE $GE/merged-bf16/fetch.log 2>/dev/null; do sleep 120; done
log "fetch done; converting"
mkdir -p $GE/quants
cp ~/neon-brass-thor/downloads/neon-brass-e2b-sft-v2g-c610_q4_0.gguf $GE/quants/ 2>/dev/null || log "authors q4_0 copy: check downloads path"
cd ~/llama.cpp
nice -n 10 ~/ml/.venv/bin/python convert_hf_to_gguf.py $GE/merged-bf16 --outfile $GE/quants/neon-brass-e2b-sft-v2g-c610_f16.gguf --outtype f16 >> $LOG 2>&1
log "f16 convert rc=$?"
for q in q8_0 q5_k_m q4_k_m; do
  nice -n 10 ~/llama.cpp/build/bin/llama-quantize $GE/quants/neon-brass-e2b-sft-v2g-c610_f16.gguf $GE/quants/neon-brass-e2b-sft-v2g-c610_$q.gguf $q >> $LOG 2>&1
  log "quantize $q rc=$?"
done
ls -la $GE/quants/ >> $LOG
log "CONVERT-DONE"
