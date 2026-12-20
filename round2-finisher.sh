#!/bin/bash
# Waits for round2.py to finish, then analyses + refreshes dashboard.
cd ~/neon-brass-thor/system
while [ ! -f results/round2.done ]; do sleep 120; done
python3 analyse_round2.py > results/round2-analysis.log 2>&1
python3 league.py dashboard >> results/round2-analysis.log 2>&1
date -u > results/round2-finished.marker
echo FINISHER-DONE >> results/round2-analysis.log
