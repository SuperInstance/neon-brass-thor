#!/usr/bin/env python3
"""Merge Wave 4 LoRA into base bf16, convert to GGUF f16, quantize q4_0,
import into Ollama with the gemma3 template + base sampling parameters.
Usage: wide4_serve.py <adapter_dir> <ollama_name> <tag>
Serving parity: q4_0 (SFT seats), temperature 1 / top_k 64 / top_p 0.95 /
stop <end_of_turn> (ollama show gemma3:4b), think-off by profile default."""
import json, subprocess, sys, time
from pathlib import Path
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import PeftModel

SYS = Path.home() / "neon-brass-thor/system"
BASE = SYS / "wide4/base-bf16"
adapter, ollama_name, tag = sys.argv[1], sys.argv[2], sys.argv[3]
merged = SYS / f"wide4/merged-{tag}"
gguf_f16 = SYS / f"wide4/gemma3-wide4-{tag}-f16.gguf"
gguf_q40 = SYS / f"wide4/gemma3-wide4-{tag}-q4_0.gguf"
t0 = time.time()

if not (merged / "config.json").exists():
    print("merging...", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.bfloat16)
    model = PeftModel.from_pretrained(model, adapter)
    model = model.merge_and_unload()
    merged.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(merged)
    AutoTokenizer.from_pretrained(BASE).save_pretrained(merged)
    # processor files for convert script
    for f in ("preprocessor_config.json", "processor_config.json", "chat_template.jinja"):
        src = BASE / f
        if src.exists():
            (merged / f).write_bytes(src.read_bytes())
    print(f"merged {time.time()-t0:.0f}s", flush=True)

if not gguf_f16.exists():
    print("converting f16 gguf...", flush=True)
    r = subprocess.run([str(Path.home() / "ml/.venv/bin/python"),
                        str(Path.home() / "llama.cpp/convert_hf_to_gguf.py"),
                        str(merged), "--outfile", str(gguf_f16), "--outtype", "f16"],
                       capture_output=True, text=True)
    print(r.stdout[-2000:], r.stderr[-2000:])
    assert r.returncode == 0 and gguf_f16.exists()

if not gguf_q40.exists():
    print("quantizing q4_0...", flush=True)
    r = subprocess.run([str(Path.home() / "llama.cpp/build/bin/llama-quantize"),
                        str(gguf_f16), str(gguf_q40), "q4_0"],
                       capture_output=True, text=True)
    print(r.stdout[-1000:], r.stderr[-1000:])
    assert r.returncode == 0 and gguf_q40.exists()

template = """{{- range $i, $_ := .Messages }}
{{- $last := eq (len (slice $.Messages $i)) 1 }}
{{- if or (eq .Role "user") (eq .Role "system") }}<start_of_turn>user
{{ .Content }}<end_of_turn>
{{ if $last }}<start_of_turn>model
{{ end }}
{{- else if eq .Role "assistant" }}<start_of_turn>model
{{ .Content }}{{ if not $last }}<end_of_turn>
{{ end }}
{{- end }}
{{- end }}"""
modelfile = SYS / f"wide4/Modelfile.{tag}"
modelfile.write_text(
    f"FROM {gguf_q40}\n"
    f'TEMPLATE """{template}"""\n'
    'PARAMETER stop "<end_of_turn>"\n'
    "PARAMETER temperature 1\nPARAMETER top_k 64\nPARAMETER top_p 0.95\n")
r = subprocess.run(["ollama", "create", ollama_name, "-f", str(modelfile)],
                   capture_output=True, text=True)
print(r.stdout, r.stderr)
assert r.returncode == 0
print(f"SERVE-DONE {ollama_name} wall {time.time()-t0:.0f}s gguf {gguf_q40.stat().st_size/1e9:.2f}GB")
