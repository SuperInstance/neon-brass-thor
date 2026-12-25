# Wave 6 local — HF acquisition manifest (closed)

Casey 2026-12-24: "You can download from hugging face ideal ones for
our hardware too." Serial, smallest-first, ~21 Mb/s courtesy cap
(curl --limit-rate 2621440), sha256-gated against the HF LFS oid
before any file entered service, 3 attempts/day/file budget.
All four files verified on attempt 1. Total 38,923,047,264 bytes
(38.92 GB). Live manifest: results/wide6local-acquisition.json;
downloader: wide6local_acquire.py; served on demand via llama-server
:18091 (no Ollama copies). Models live at ~/models/wide6local/ on
the Thor. Thor disk after acquisition: 45 GB free (96% full).

| model | source repo | file | size bytes | sha256 (expected = actual) | verified |
|---|---|---|---|---|---|
| FunctionGemma-270M-it q8_0 | ggml-org/functiongemma-270m-it-GGUF | functiongemma-270m-it-q8_0.gguf | 291,557,792 | 83940d4dd9676710856f43523bed096164a595a96f6b34771610a03937de5270 | 2026-12-24T21:19:33Z (167 s) |
| Hermes-4-14B Q4_K_M | bartowski/NousResearch_Hermes-4-14B-GGUF | NousResearch_Hermes-4-14B-Q4_K_M.gguf | 9,001,753,536 | 7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073 | 2026-12-24T22:46:43Z (5223 s) |
| gpt-oss-20b MXFP4 | ggml-org/gpt-oss-20b-GGUF | gpt-oss-20b-MXFP4.gguf | 12,109,566,624 | 27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901 | 2026-12-25T00:48:31Z (7295 s) |
| GLM-4.7-Flash UD-Q4_K_XL | unsloth/GLM-4.7-Flash-GGUF | GLM-4.7-Flash-UD-Q4_K_XL.gguf | 17,520,169,312 | b0d4fbc1211f891b4cfbf2a497160bfe06a49412420068904d426b7a13f4ba7f | 2026-12-25T03:38:17Z (10168 s) |

## Smoke + seat verdict per arrival

Smoke = smoke400 vs scripted:easy, 2 matches, gate valid_rate ≥ 0.3
and commands > 0 to seat vs scripted:normal (6 matches). Full numbers
in docs/wide/wide6-local-results.md.

- **FunctionGemma-270M** — smoke valid 0.000, 0 commands, lat med
  3893 ms. Emitted native `<start_function_call>call:gather{...}`
  text that the harness never parsed as tool calls, looping to the
  1024-token cap. Not seated. Fleet-citizen note: 0.29 GB, keep —
  a format adapter or SFT base candidate; useless as a drop-in seat.
- **Hermes-4-14B** — smoke valid 0.333, seated. Vs normal 0-0-6
  (workers@4000 10.5, mil_train 23, valid 0.487, lat 19173 ms);
  extended vs v2f on the economy gate: 0-5-1, army_max 9.5,
  mil_train 55 — best visiting seat vs v2f, worst cadence.
  Reasoning-off re-serve (r0) barely moved latency (17729 ms):
  its reasoning is in-band. Fleet-citizen note: keep as the
  agent/tool-use SFT-friendly 14B; do not seat realtime without
  think-off prompt work.
- **gpt-oss-20b** — first smoke valid 0.000 (20 s think-cap timeout,
  serving defect). Reasoning-off r0 smoke valid 1.000, lat 1067 ms;
  seated vs normal 0-0-6 with valid 0.998, rejection 0.024,
  workers@4000 4.0, army 0 — cleanest emitter, zero conversion.
  Fleet-citizen note: keep; fast (1.0 s/decision reasoning-off) and
  syntax-perfect — a good structured-output citizen, not a player.
  Serve with `--reasoning off --reasoning-budget 0` or it thinks
  through every cap.
- **GLM-4.7-Flash** — first smoke valid 0.000 (same serving defect).
  r0 smoke valid 0.909, lat 3724 ms; seated vs normal 0-0-6,
  valid 0.939, army_max 7.0, mil_train 34, workers@4000 5.5,
  rejection 0.481 cant_afford-dominated. Fleet-citizen note: keep —
  biggest local brain in budget, most active converter of the
  arrivals; 17.5 GB is the prune candidate if disk pressure bites.
  Same reasoning-off serving requirement as gpt-oss.

## Serving lesson (recorded for every future arrival)

Profile `think: false` does not stop template-level reasoning in
llama-server. Arrival seats must be served explicitly:
`llama-server ... --jinja --reasoning off --reasoning-budget 0`
(wide6local_r0.py). Without it, GLM-4.7-Flash and gpt-oss-20b score
valid 0.000 by timeout; with it, 0.909 / 1.000.
