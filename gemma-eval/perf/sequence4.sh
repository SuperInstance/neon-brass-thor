#!/bin/bash
cd ~/neon-brass-thor/system/gemma-eval/perf
echo "SEQUENCE4 START $(date -u +%FT%TZ)" >> llama-blocks.log
for v in c-fa-on-f16-ctx8k c-fa-off-f16-ctx8k c-fa-on-q8-ctx8k c-fa-on-f16-ctx16k c-fa-on-q8-ctx16k; do bash llama-block.sh $v >> llama-blocks.log 2>&1; done
for q in q8_0 q5_k_m q4_k_m; do
  while [ ! -f ../quants/neon-brass-e2b-sft-v2g-c610_$q.gguf ] || pgrep -f llama-quantize >/dev/null; do sleep 20; done
  GGUF=../quants/neon-brass-e2b-sft-v2g-c610_$q.gguf bash llama-block.sh c-quant-$q >> llama-blocks.log 2>&1
done
echo SEQUENCE4-DONE >> sequence.log
echo "SEQUENCE4 DONE $(date -u +%FT%TZ)" >> llama-blocks.log
