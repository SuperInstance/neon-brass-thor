#!/bin/bash
# Phase B: the purpose-trained Gemma joins. Drills first, then Gemma
# against every other seat. Run after league-20261219-a finishes so
# Ollama latency measurements stay clean.
set -e
export GODOT=$HOME/neon-brass-thor/tools/godot
export PATH=$HOME/neon-brass-thor/tools:$PATH
cd ~/neon-brass-thor/neon-brass
python3 harness/scenarios.py --p0 profile:gemma-sft-balanced --seeds 1-3 --verify --out ~/neon-brass-thor/system/results/drills/gemma-sft-balanced --godot $GODOT
cd ~/neon-brass-thor/system
python3 league.py league --seeds 1 --max-ticks 6000 --ruleset v1 --batch-id league-20261219-b --seats gemma-sft-balanced qwen35-rusher llama32-turtle nemotron30-balanced scripted:easy scripted:hard
