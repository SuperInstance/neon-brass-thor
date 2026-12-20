# Wide census additions — newly acquired player models

Model-acquisition track of the wide experimentation programme (Casey,
2026-12-19: "Keep going strong download other models that might be
awesome for this too"). Method mirrors Wave 0: fixed-state probe60
(60 items from `eval_v2.jsonl`, seed 0, authors' `eval.py` unmodified,
run as 12 chunks of 5 so per-chunk backend seconds give a latency
median/p90; scores aggregated from per-item rows with `score.py`'s
exact math) plus a 400-tick smoke match vs `scripted:easy` (ruleset
v2) in a sustained all-clear window. Probes and smokes run under the
Wave 0 gapfill guard (fast polling, scripted-only matches exempt for
probes, 30 s sustained clear for smokes) because the round-2 league
hands off matches sub-second; contended chunks are flagged and
excluded from latency medians when enough clean chunks exist.
Serving paths are recorded per seat: probe60 is Ollama's
OpenAI-compat endpoint via eval.py (max_tokens 384); smokes use the
game harness's native Ollama /api/chat (thinking on by default when
the model supports it). A reasoning model that fails think-on is
retried with `think: false` before any negative verdict, and an
empty-reply probe signature triggers a native think-off diagnostic.
A seat is *seatable* if its smoke shows
real decisions with at least one accepted command. Footprint is
Ollama `size_vram` when loaded; cold load is Ollama `load_duration`
after unload. Downloads were serial, smallest first, digest/sha256
verified before use. Running total: **13.55 GB of the 40 GB cap**.

| Seat | Model | Size GB | Digest/sha256 | Footprint GiB | Cold load s | Probe60 agree/valid/parse/plan | Probe lat med/p90 ms | Smoke rej % | Valid-dec % | Seatable? | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide-xlam3b | xlam-2-3b-fc-r | 1.93 | bd1a0480eadf | 3.06 | 432.29 | — | — | — | — | pending | — |
| wide-hammer3b | hammer2.1-3b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-smollm3 | smollm3 | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-phi4mini | phi4-mini | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-qwen3-4b | qwen3:4b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-gemma-v2d | neon-brass-gemma-v2d | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-gemma-v2f | neon-brass-gemma-v2f | 3.35 | 3806607465d6 | — | — | pending | — | — | — | pending | census pending |
| wide-gemma3-4b | gemma3:4b | 3.35 | 68ceab7e468a | — | — | pending | — | — | — | pending | census pending |
| wide-llama31-8b | llama3.1:8b | 4.92 | 46e0c10c039e | — | — | pending | — | — | — | pending | census pending |
| wide-qwen3-8b | qwen3:8b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-deepseek-r1-8b | deepseek-r1:8b | — | — | — | — | pending | — | — | — | pending | census pending |

## Evidence and negatives

- **wide-xlam3b** (xlam-2-3b-fc-r): 
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities []; probe latency basis: —
- **wide-hammer3b**: census pending.
- **wide-smollm3**: census pending.
- **wide-phi4mini**: census pending.
- **wide-qwen3-4b**: census pending.
- **wide-gemma-v2d**: census pending.
- **wide-gemma-v2f**: census pending.
- **wide-gemma3-4b**: census pending.
- **wide-llama31-8b**: census pending.
- **wide-qwen3-8b**: census pending.
- **wide-deepseek-r1-8b**: census pending.

Machine-readable record: `census-additions.json` (same schema family as
Wave 0 `census.json`). Per-item probe rows: `census-additions-<seat>-eval60.jsonl`.
Smoke batches: `system/results/batches/wide-add-smoke400-<seat>/`.
