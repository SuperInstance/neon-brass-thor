#!/bin/bash
# Shard-2 remediation (coordinator, 2026-12-19): fetch.sh attempt 1 FAILed sha256
# and fetch.sh writes FETCH-DONE unconditionally. Wait for the running fetch to
# exit, quarantine the corrupt shard 2 (so curl -C - cannot resume from it),
# then re-run fetch.sh (attempt 2; .ok files are skipped).
GE=$HOME/neon-brass-thor/system/gemma-eval
cd "$GE/merged-bf16" || exit 1
while pgrep -f "bash ./fetch.sh" > /dev/null; do sleep 30; done
echo "$(date -u +%FT%TZ) refetch: prior fetch exited; quarantining shard 2" >> fetch.log
mv model-00002-of-00003.safetensors model-00002-of-00003.safetensors.corrupt-20261219 2>/dev/null
echo "$(date -u +%FT%TZ) refetch: attempt 2 start" >> fetch.log
./fetch.sh
echo "$(date -u +%FT%TZ) refetch: attempt 2 done" >> fetch.log
