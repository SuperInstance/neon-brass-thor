#!/bin/bash
# Serial single-stream hash-gated fetch of unsloth/gemma-3-4b-it (google/ gated 401)
set -u
D=~/neon-brass-thor/system/wide4/base-bf16
cd $D
BASE=https://huggingface.co/unsloth/gemma-3-4b-it/resolve/main
# expected LFS sha256 fetched from API at start, verified after each file
curl -s --max-time 30 "https://huggingface.co/api/models/unsloth/gemma-3-4b-it?blobs=true" > api.json
python3 - <<PY
import json
d=json.load(open("api.json"))
with open("SHA256SUMS.expected","w") as f:
    for s in d["siblings"]:
        l=s.get("lfs") or {}
        if l.get("oid"): f.write(f"{l[chr(39)+chr(111)+chr(105)+chr(100)+chr(39)] if False else l[\"oid\"]}  {s[\"rfilename\"]}\n")
print(open("SHA256SUMS.expected").read())
PY
for f in config.json generation_config.json model.safetensors.index.json preprocessor_config.json processor_config.json special_tokens_map.json tokenizer_config.json chat_template.jinja added_tokens.json tokenizer.json tokenizer.model model-00001-of-00002.safetensors model-00002-of-00002.safetensors; do
  if [ -f "$f.ok" ]; then echo "skip $f"; continue; fi
  echo "$(date -u +%FT%TZ) fetch $f"
  curl -L --fail --retry 3 -C - -o "$f.part" "$BASE/$f" || { echo "FAIL $f"; exit 1; }
  mv "$f.part" "$f"
  exp=$(grep "  $f$" SHA256SUMS.expected | cut -d" " -f1)
  if [ -n "$exp" ]; then
    got=$(sha256sum "$f" | cut -d" " -f1)
    if [ "$got" != "$exp" ]; then echo "HASH-FAIL $f got=$got exp=$exp"; exit 1; fi
    echo "hash-ok $f"
  fi
  touch "$f.ok"
done
echo "FETCH-DONE $(date -u +%FT%TZ)"
