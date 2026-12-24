#!/bin/bash
cd ~/neon-brass-thor/system/gemma-eval/perf
while kill -0 $(cat probe.pid) 2>/dev/null; do sleep 5; done
python3 probe.py ollama-thinkon > probe-thinkon.log 2>&1
python3 probe.py ollama-ctx16k > probe-ctx16k.log 2>&1
python3 probe.py decode-synth > probe-decode-synth.log 2>&1
python3 cold.py > cold.log 2>&1
for v in fa-on-f16-ctx8k fa-off-f16-ctx8k fa-on-q8-ctx8k fa-on-f16-ctx16k fa-on-q8-ctx16k; do bash llama-block.sh $v >> llama-blocks.log 2>&1; done
for q in q8_0 q5_k_m q4_k_m; do
  while [ ! -f ../quants/neon-brass-e2b-sft-v2g-c610_$q.gguf ] || pgrep -f llama-quantize >/dev/null; do sleep 20; done
  GGUF=../quants/neon-brass-e2b-sft-v2g-c610_$q.gguf bash llama-block.sh quant-$q >> llama-blocks.log 2>&1
done
echo SEQUENCE2-DONE >> sequence.log
