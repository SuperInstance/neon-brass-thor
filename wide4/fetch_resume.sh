#!/bin/bash
set -u
D=~/neon-brass-thor/system/wide4/base-bf16
cd $D
BASE=https://huggingface.co/unsloth/gemma-3-4b-it/resolve/main
for f in model-00001-of-00002.safetensors model-00002-of-00002.safetensors; do
  if [ -f "$f.ok" ]; then echo "skip $f"; continue; fi
  attempt=0
  while [ ! -f "$f" ]; do
    attempt=$((attempt+1))
    echo "$(date -u +%FT%TZ) fetch $f attempt $attempt resume-from $(stat -c%s $f.part 2>/dev/null || echo 0)"
    if curl -L --fail --http1.1 -C - -o "$f.part" "$BASE/$f"; then
      mv "$f.part" "$f"
    else
      echo "curl rc=$? ; retry in 20s"
      sleep 20
      if [ $attempt -ge 12 ]; then echo "FAIL $f after $attempt"; exit 1; fi
    fi
  done
  exp=$(grep "  $f$" SHA256SUMS.expected | cut -d" " -f1)
  got=$(sha256sum "$f" | cut -d" " -f1)
  if [ "$got" != "$exp" ]; then echo "HASH-FAIL $f got=$got exp=$exp"; exit 1; fi
  echo "hash-ok $f"
  touch "$f.ok"
done
echo "FETCH-DONE $(date -u +%FT%TZ)"
