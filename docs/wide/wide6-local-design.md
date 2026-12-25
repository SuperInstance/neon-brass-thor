# Wave 6 local — visiting-seat series on Thor locals (no pay)

Casey 2026-12-24: "Use local models on the Thor instead of paying" +
"You can download from hugging face ideal ones for our hardware too."
Cloud pilot declined; `--allow-paid` stays off; no keys, no spend.
Orin is OFF (Casey 2026-12-24): targets Thor + ProArt only.
Thor booked agent-inbox 4c3937b (lane neon-brass-wide6-local).

## Question

Does the biggest local brain break the ceiling the census says scale
doesn't? Standing finding: no LLM seat has beaten scripted:normal;
generalist scale/family near-zero across 11 seats; SFT checkpoints are
the only economy converters. A clean null at the top of the local range
closes the scale question for this hardware.

## Brackets (v2 @12000, seeds 1-3 both faction orders = 6/cell,
replay-verified before counting, think-off serving, wide-balanced text)

Existing seats:
- wide6-coder30b (Qwen3-Coder-30B-A3B, llama-server :8001) vs
  scripted:normal; vs wide-gemma-v2f-nothink
- wide6-nemotron30 (nemotron-3-nano:30b Ollama) vs scripted:normal;
  vs wide-gemma-v2f-nothink

HF arrivals (acquisition below): smoke400 vs scripted:easy (2 matches)
for valid tool-call orders; promising (valid_rate >= 0.3, commands > 0)
seat vs scripted:normal (6); extend vs v2f if score > 0 or
workers@4000 >= 10.

Cross-box split (ProArt renders/plays, Thor thinks): ProArt WSL client
profile pointing at Thor-served model (base_url http://192.168.0.78:8001/v1)
vs Thor wide-gemma-v2f, seeds 1-2, both-side replay verify; rendered
spectate frame if the WSL client supports it (wave 6 captured under Xvfb).

## Acquisition (serial, smallest-first, ~21 Mb/s courtesy cap,
sha256-gated vs HF LFS oid, 3 attempts/day/file, total < 40 GB)

Already on Thor (not re-downloaded): smollm3, qwen3:4b/8b, phi4-mini,
gemma3:4b, llama3.1:8b, deepseek-r1:8b, xLAM-2-3b, v2d/v2f/v2g,
qwen3.5:9b, nemotron-3-nano:30b, nemotron-3.5-lightning, qwen3-coder.
Authors' checkpoints checked 2026-12-24: nothing beyond v2g on HF.

| model | source | file | size | why |
|---|---|---|---|---|
| FunctionGemma-270M | ggml-org/functiongemma-270m-it-GGUF | q8_0 | 0.29 GB | function-calling specialist, tiny seat |
| Hermes-4-14B | bartowski/NousResearch_Hermes-4-14B-GGUF | Q4_K_M | 9.0 GB | agent/tool-use tune, SFT-friendly class |
| gpt-oss-20b | ggml-org/gpt-oss-20b-GGUF | MXFP4 | 12.1 GB | native tool use |
| GLM-4.7-Flash | unsloth/GLM-4.7-Flash-GGUF | UD-Q4_K_XL | 17.5 GB | 30B-A3B agent/coding MoE |

Total ~38.9 GB. Served on demand via llama-server :18091 (no Ollama
copy; disk was 81 GB free at start). Manifest with hashes/smoke/seat
verdicts: docs/wide/wide6-local-acquisition.md (generated at close;
live state results/wide6local-acquisition.json on the Thor).

## Registration / plane

Wide-wave batches were NOT registered in plane/nb-exporter.mjs
SEASON_REGISTRY (only league + PM-AR batches are); these follow the
same convention — dashboard round only, no plane posting. Registering
deliberately later is one line per batch if Casey wants them public.

## State

- Runner: wide6local_runner.py (state results/wide6local-state.json)
- Acquisition: wide6local_acquire.py (manifest above)
- Metrics: wide6local_metrics.py -> results/wide6local-metrics.json
- Push per block to SuperInstance/neon-brass-thor via Oracle clone.

## State update (closed 2026-12-25)

Runner + r0 extension + cross-box split complete: 68 headless matches
68/68 replay-verified, 2 cross-box matches both-side verified, no seat
beat scripted:normal. Results: docs/wide/wide6-local-results.md.
Acquisition closed: docs/wide/wide6-local-acquisition.md (38.92 GB,
all sha256-verified). Serving lesson: arrival llama-server needs
--reasoning off --reasoning-budget 0 (wide6local_r0.py); profile
think:false alone left GLM/gpt-oss timing out at the 20 s cap.
Frames: wide6local-best-frame.png (trace-rendered),
wide6local-spectate-xvfb.png (ProArt Xvfb UI frame).
