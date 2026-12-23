# Neon Brass Gemma checkpoint — Thor serving configuration (shared record)

Checkpoint: akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610 (Gemma 4 E2B SFT v2g c610).
This file is the shared evidence base for serving decisions: PM-AR and wide-experiment
programmes should read latency numbers from here so cross-programme comparisons stay
honest. Owned by the gemma-test-improve lane (coordinator-verified; seat findings in
docs/gemma-eval/findings-*.md). Every row: same decision eval (eval_v2.jsonl, 300 items,
3 seeds), same drills (10 seeds), same fixed league bracket (v2@12000 vs scripted:normal +
scripted:hard, seeds 1-3, replay-verified) unless labelled otherwise.

## Trade-off table (filled as measured; blank = not yet measured)

| Variant | Eval agreement | Valid | Parse | Drills v2 mean | League W-D-L (fixed bracket) | ms/decision (median, league) | TTFT / tok-s (probe) | Memory (VRAM/RSS) | Cold load | Thermals (sustained) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ollama q4_0, league route (thinking OFF by controller default; authors' GGUF) | 0.2391 native think:false (OpenAI route thinking-on: 0.0399 — never serve that way) | 0.9701 | 0.9900 | | 0-12-0 vs scripted (round-2 cells) | 978 (p99 3,353) = 428 prefill-side + 550 decode | decode 89.0 tok/s (11.11 ms/tok, R2=0.996); cold prefill 0.54 ms/tok upper bound | see memory note | tick-0 1,380 ms; cold load 24.9 s from evicted (~27.5 s penalty; tail to 282 s under memory pressure) | GPU med 65.0 C, p90 70.6, max 76.9 over 34.9 h; no throttling evidence |
| Ollama q4_0, thinking OFF explicit (harness think key) | | | | | null predicted vs baseline (league already off) | | think:true costs ~7x wall on eval-style prompts (25.3 s vs 3.6 s) | | | |
| llama-server q4_0, flash-attn ON, KV f16, ctx 16384, thinking off (recommended server flags: -c 16384 -np 1 --flash-attn on) | 0.2324 | 0.9649 | 0.9989 | | | | FA-off costs +47% resident prefill (corrected blocks, cmdlines verified) | q4_0 baseline 1,652 MiB GPU | quiet start-to-ready 5.5-6.8 s | |
| llama-server q4_0, flash-attn off | 0.2363 (neutral, validity-worse — rejected) | 0.9497 | 1.0000 | | | | | | | |
| llama-server q4_0, KV q8_0 | | | | | | | latency-neutral vs f16 | saves 26-48 MiB; ctx16384 +34 MiB (q8) / +56 MiB (f16), speed-free | | |
| llama-server q8_0 (local convert, 4.95 GB) — RECOMMENDED QUANT | 0.3112 | 0.9828 | 1.0000 | | | | speed unproven (window too light) | +982 MiB vs q4_0 | 30.33 s start under pressure | |
| llama-server q5_k_m (local convert, 3.62 GB) — memory-bound alternative | 0.2830 | 0.9740 | 1.0000 | | | | latency-neutral at matched decode gauge | +256 MiB vs q4_0 | | |
| llama-server q4_k_m (local convert, 3.42 GB) | 0.2225 (q4_0-equivalent — rejected) | 0.9803 | 1.0000 | | | | latency-neutral (rotate peval 1,003 ms; nonce 0.54 ms/tok) | +64 MiB vs q4_0 (1,716 MiB) | 5.54 s quiet start | |
| llama-server f16 (local convert, 9.27 GB) | 0.3066 | 0.9835 | 1.0000 | | | | | | | |
| Observation-trimmed prompts (T1 -12% / T2 -27% / T3 -50% state text) | 0.1506 / 0.1406 / 0.1367 (s0) — REJECTED, history is load-bearing (-0.102 paired) | ~0.96/0.96/0.92 | 1.0000 | | | | ~540 ms/1k tok saved cold-cache vs ~50 ms/1k cache-resident (tail trims only; prefix-moving trims backfire) | | | |
| TensorRT-LLM | dead end on Jetson (vendor statement; no installable package) | | | | | | | | | |
| TensorRT Edge-LLM FP16 (vendor Thor route) | | | | | | | TTFT 0.73/0.08 s cold/warm; decode 26-28 tok/s | 13.2 GB RSS | 33 s warm (2,173 s first serve) | |
| TensorRT Edge-LLM INT4-AWQ | quality unverified (output lengths diverge from FP16) | | | | | | TTFT 0.92/0.07 s; decode 38-40 tok/s | 11.5-14.3 GB RSS | 45-60 s warm (918 s first serve) | |
| MLC-LLM q4f16_1 | cannot compile Gemma-4 to CUDA (TVM DispatchAllocTensor rejects dynamic stack alloc; upstream fix required) | | | | | | | | | |

## Recommended configuration

**Stay on llama.cpp/Ollama q4_0** (seat e2 spike verdict, 2026-12-20; decode
83-90 tok/s vs Edge-LLM FP16 26-28 / INT4-AWQ 38-40). Edge-LLM warm TTFT
(0.07-0.08 s) is best-in-class, but at the league-median decision (~49 visible
tokens) its ~0.36 s TTFT advantage is outweighed by ~0.70 s of decode penalty;
crossover is ~25 output tokens, below the median, and thinking-off only
shortens outputs toward that crossover without crossing it. Edge-LLM INT4-AWQ
is the proven fallback (vendor-supported on this silicon, end-to-end working)
if decisions get shorter, seats get batched, or NVIDIA-stack features are
needed; its decision quality is unverified and would need eval scoring before
any adoption. MLC-LLM is not revisitable until upstream fixes gemma4 CUDA
codegen. All 72 spike bench reps ran under league contention (disclosed);
seat (b) isolated probes anchor the llama.cpp side, and the 2.2x decode gap
dwarfs contention effects. Full record: docs/gemma-eval/findings-trtspike.md.

Seat (b) final (2026-12-21) settles the llama.cpp internals: flash-attn **on**
(FA-off +47% resident prefill in the bias-against-conclusion comparison), KV
type latency-neutral (q8_0 saves 26-48 MiB), ctx 16384 speed-free. Recommended
server flags: `-c 16384 -np 1 --flash-attn on`. Quant choice is a
memory/quality decision, not a latency one (q4_k_m/q5_k_m latency-neutral at
matched gauge; q8_0 +982 MiB, speed unproven) — eval agreement decides.
Trimming: halving a league prompt saves ~15% of the median decision **if the
constant prefix is preserved** (tail/state trims only; trims that move the
prefix backfire); completion discipline dominates (100 tokens ≈ 1.1 s). A 2 s
think-cap is an ablation, not a lever (cap must clear the 3,353 ms p99).
Thinking: the league route is already thinking-off (controller default;
tokens.reasoning = 0 across 25,471 decisions — coordinator's earlier
thinking-on claim corrected); the eval Ollama OpenAI route is thinking-on and
collapses agreement to 0.0399 — never serve this checkpoint that way under a
tight token budget. Seat (a) eval verdicts (2026-12-23, paired CIs in
findings-eval.md): quantization is the delta vs the authors' bf16 number
(q4_0 -0.059); **serve q8_0** (0.3112 agreement, f16-equivalent paired +0.005
at half the footprint, 61 tok/s) or q5_k_m where memory binds (0.2830,
3.62 GB, 74.6 tok/s); q4_k_m is q4_0-equivalent and rejected; observation
trims rejected (history load-bearing). Recommended Thor serving configuration:
llama-server, q8_0 GGUF, `-c 16384 -np 1 --flash-attn on`, thinking off, full
observation. Remaining rows (drills, league brackets per variant) fill as the
league programme lands.

## Method notes

- Decision eval: authors' halo_task scoring unmodified (score.py/items.py), temperature
  0.7, per-item seed = seed*100003+index. Authors' bf16/H100 reference (thinking off):
  agreement 0.291, valid 0.990, parse 1.000. Ollama's OpenAI route ignores
  enable_thinking=false (~300/384 tokens on reasoning); llama-server honours it. The
  llama-server arm is the apples-to-apples comparison.
- League latency: median latency_ms from trace decision records (seat b, 29,184 decisions
  mined). Gemma v2: 978 ms median, cost share 73.5% of sim ticks thinking. Queueing:
  vs qwen, Gemma p99 more than doubles (6,708 ms) through the single Ollama runner.
  Prefix-cache reuse confirmed (uncached-tail prefill ~0.3 ms/tok vs decode ~11 ms/tok
  visible); in-league latency floor ~300 ms. Trace completion counts exclude reasoning
  tokens (recorded separately); thinking-off rows will re-price decode.
- Memory (seat b, bracket start 2026-12-19 21:07 UTC): 122 GB total, 16 GB available —
  the binding co-residency constraint. Ollama resident: nemotron-3-nano:30b 24.4 GB
  (ctx 16384) + qwen3.5:9b 5.9 GB (ctx 8192). A q8_0 Gemma (~4.6 GB weights + KV) fits
  easily; co-residency with nemotron-30b is the squeeze, not Gemma itself.
- Thermals (seat b, passive tegrastats under round-2 load): GPU median 72.8 C, plateau
  ~73 C; CPU at 2601 MHz ceiling throughout; overcurrent counters static. No throttling
  evidence in the window; SM clocks unavailable on this driver, so sustained tok/s decay
  across probe blocks is the clock proxy.
- Quants: converted locally from merged bf16 (all shards sha256-verified; see
  docs/gemma-checkpoint.md for the fetch record). Authors publish q4_0 only.
- Contention discipline: measurements taken with no league match live, or labelled
  contended. Resident services (:8001 Coder, :8002 VL, portal) never evicted.
