#!/bin/bash
cd ~/neon-brass-thor/system
clear_since=0
while true; do
  if pgrep -f "cli_main.gd -- --matc[h]=" >/dev/null; then
    clear_since=0
  else
    if [ $clear_since -eq 0 ]; then clear_since=$(date +%s); fi
    if [ $(( $(date +%s) - clear_since )) -ge 60 ]; then break; fi
  fi
  sleep 20
done
echo "$(date -u +%FT%TZ) clean window; starting training" >> wide4/train-iter1.log
exec ~/ml/.venv/bin/python -u wide4_train.py --rows wide4/sft-rows-iter1.jsonl --out wide4/lora-iter1 --epochs 2 --lr 1e-4 >> wide4/train-iter1.log 2>&1
