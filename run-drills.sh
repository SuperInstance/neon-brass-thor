#!/bin/bash
export GODOT=$HOME/neon-brass-thor/tools/godot
export PATH=$HOME/neon-brass-thor/tools:$PATH
cd ~/neon-brass-thor/neon-brass
mkdir -p ~/neon-brass-thor/system/results/drills
for seat in qwen35-rusher llama32-turtle nemotron30-balanced scripted:easy scripted:normal scripted:hard; do
  label=$(echo $seat | tr ":" "-")
  echo "=== DRILLS $seat $(date -u +%FT%TZ)"
  case $seat in scripted*) p0=$seat;; *) p0=profile:$seat;; esac
  python3 harness/scenarios.py --p0 $p0 --seeds 1-3 --verify --out ~/neon-brass-thor/system/results/drills/$label --godot $GODOT
done
echo DRILLS-DONE $(date -u +%FT%TZ)
