# Decision-eval findings — seat (a) DECISION-EVAL RUNNER

Programme: multi-agent test of the Neon Brass authors' fine-tuned checkpoint
(`akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610`, q4_0 GGUF served as Ollama
`neon-brass-gemma`) on Casey's Jetson Thor, directed by Casey 2026-12-19.
Lane: `gemma-test-improve-eval` (booked on the Thor board 2026-12-19 21:04 UTC).
Seat: (a) decision-eval runner. Findings are signed; numbers count when
cross-checked (two seats agreeing, or this seat + primary evidence).
Coordinator verifies; this file is the process record, written as the work
happens. All times UTC. Language: en-GB.

## Method (applies to every number below unless stated otherwise)

- Items: `eval_v2.jsonl`, 300 held-out states, sha256
  `ff26cdee7f55e8636a32e61af865b2be0c4cbd87a46311abb2ef8981cb4dfc69`
  (verified against the dataset `SHA256SUMS`). Ruleset v2, 14 tools.
- Scoring: the authors' `halo-src/competition/neon_brass/halo_task/score.py`
  and `items.py`, unmodified (clone @3c2cb29). Per item: `agreement` is the
  F1 of the reply's intent set (valid calls only) against the reference
  intent set; `valid_call_rate` = valid calls / all calls; `parse_rate` =
  replies with ≥1 parsed call; `clean_rate` = replies with ≥1 call and all
  valid; `plan_rate` = replies carrying a PLAN line. Headline agreement is
  the mean over items.
- Sampling: temperature 0.7, max_tokens 384, per-item seed `seed*100003+idx`,
  seeds 0/1/2, one request at a time (parallel=1) — identical to the
  authors' `eval.py` OpenAI route and to the guarded runner this seat
  inherited.
- Match guard: no inference while a league match godot is live
  (`pgrep -f "cli_main.gd -- --matc[h]="`, polled every 0.2 s between
  items). An item whose inference overlaps a match start is flagged
  `overlapped` in its row; latency statistics are reported with and
  without overlapped items. Agreement scoring does not use latency.
- Portal courtesy: if the Thor portal (`127.0.0.1:8100`) answers in >2 s,
  the runner pauses 60 s. Casey's interactive use outranks this lane.
- Runner: `run_eval_guarded2.py` (this seat's parameterised copy of
  `run_eval_guarded.py`; seeding/scoring identical, verified by offline
  smoke test 2026-12-19 21:1x UTC: item 0 scores empty/plan-only replies
  as agreement 0.0, parse False, as expected). Every summary JSON records
  its conditions (items sha256, temperature, base URL, ruleset).
- Authors' published reference (bf16 merged weights, one H100, same items,
  3 seeds, temperature 0.7): agreement **0.291**, valid **0.990**, parse
  **1.000**. Base model `google/gemma-4-E2B-it`: 0.080 / 0.682 / 0.743.
  Source: `gemma-checkpoint.md` in this directory (lane record of the
  authors' published table).

## Process log

### 2026-12-19 21:04–21:12 UTC — takeover

- Booked lane `gemma-test-improve-eval` on `schedule/thor.md`
  (SuperInstance/agent-inbox via Oracle), 12 h planned, check-by 23:04 UTC.
- Found battery2 (`run-eval-battery2.sh`, PID 284013) with guarded child
  s0 (PID 284018) **and an orphaned guarded child s2 (PID 283857, PPID 1)**
  from an earlier battery shell. Two guarded processes would have fired
  concurrently in the same match gap, breaking serial inference. Killed
  all three by PID (SIGTERM); verified gone. Results rows at takeover:
  0/300 on all three gemma seeds — the battery had produced nothing in
  ~18 min because round-2 matches were continuously live (see cadence
  below). Nothing was lost by the kill; resume state is the row files.
- Preserved the drills lane's gate contract: `run-drills10.sh` waits for
  `DECISION-EVAL-BATTERY-DONE` in `driver2.log`. This seat's baseline
  driver appends to `driver2.log` and writes that marker when the
  9-run baseline completes.
- Copied the q4_0 GGUF out of the Ollama blob store to
  `gguf/neon-brass-e2b-sft-v2g-c610_q4_0.gguf` (3,349,510,272 bytes);
  sha256 `82c8dd64…9640a` matches the blob name. Ollama serves it with
  renderer/parser `gemma4`, stop `<turn|>`, context 131072.
- `~/llama.cpp/build/bin/llama-server` exists, CUDA-linked (libggml-cuda,
  libcudart 13), supports `--jinja`, `--cache-type-k/v`, `--parallel`.
  Version string `0.7.0-dev (build 1, commit 21ec307)`; gemma4 load test
  pending (serving-variant step).
- Prompt sizes (chars, system+user): median 12,810, p95 13,518, max
  13,764. Item 0: system 9,683 chars (rules), user 2,188 chars (state).

### Match cadence (why the inherited battery starved)

Round 2 at takeover: phase 1 complete (90/90), phase 2 (think-cap A/B,
`league-20261219-b-ab2-qwen-hard`) at 5/6 in its first batch. Remaining
round-2 work per `system/round2.py`: phase 2 (24 matches), phase 3 v1
league (60 matches @15,000 ticks), phase 4 A/B v1 (24 matches) — ~103
matches. A transition logger (`match-transitions.log`, 0.25 s poll,
bracket-pattern guard) records LIVE/clear edges; gap statistics will be
reported here from that primary log. Replay verification between batches
uses `--verify-replay=`, which does not match the guard pattern, so
verification windows are guard-clear time this lane can use.

_(gap statistics and baseline progress appended as measured)_

## 1. Baseline battery (Ollama q4_0, eval_v2, seeds 0/1/2)

_(pending — driver launched 2026-12-19 21:1x UTC)_

## 2. Serving variant: llama-server direct

_(pending)_

## 3. Quant variants (q8_0 / q5_k_m / q4_k_m)

_(pending — merged-bf16 fetch in flight at takeover: shard 1/3 verified
21:04 UTC, shard 2 fetching; no `quants/` directory yet)_

## 4. Observation trimming

_(pending)_

## Deficits

- D1. Inherited battery starvation: 0 rows in ~18 min under continuous
  matches; root cause is match density, not a runner fault (guard
  behaviour verified). Throughput of this programme is bounded by
  inter-match gaps until round 2 ends; measured gap statistics above
  will quantify it. — seat (a)
- D2. Orphaned guarded child (s2, PPID 1) alongside battery2's child:
  a serial-inference hazard left by the earlier battery shell's death.
  Killed at takeover. — seat (a)

_Signed: seat (a), decision-eval runner, 2026-12-19._

### 2026-12-19 21:11–21:2x UTC — serving-stack probes + cadence, first gaps

Method: `probe_ollama.py` (guarded; waits for a match gap, then serial
requests). Conditions: round-2 phase-2 batch boundary (ab2-qwen-hard
finished 21:11:14Z, replay verify 6/6, next batch warming), CPU saturated
by sibling lanes, Ollama serialising all seats through one runner.

- **P1 (context/truncation): item 0 prompt = 5,826 tokens** (Ollama
  `usage.prompt_tokens`, cached_tokens 0 — cold), completion 360 tokens,
  total 6,186. `/api/ps` shows `neon-brass-gemma` at **context_length
  16384** — the full prompt fits with wide margin; **no context
  truncation on the Ollama route**. Seat (b) trace mining independently
  puts v2 league prompts at median 6,566 tokens (findings-perf.md §1.1),
  consistent with this count for a held-out early-phase item.
- P1 wall latency 117.4 s is a queueing artefact (request queued behind
  league/warmup generations on the single Ollama runner plus a cold
  model load), not a serving measurement; seat (b) owns latency. It does
  show that gap time at batch boundaries is contested by the league
  drivers own warmup traffic.
- **Cadence (primary: `match-transitions.log`)**: match
  `qwen35-rusher_vs_scripted-hard__sh__s3` LIVE 21:07:48Z → clear
  21:11:14Z (3 min 26 s — an early HQ-kill finish, shorter than seat (e)s
  5–7.5 min typical). The batch boundary then flapped LIVE/clear at
  21:11:28–21:12:35Z (short godot bursts matching the guard pattern
  during verify/warmup), then clear. Inter-match gaps inside a batch
  remain to be measured from this log as phase 2 proceeds; seat (e)
  reports tens of seconds from replay timestamps (findings-trtspike.md).
- **Trim levels built** (`build_trims.py`, validated: read_jsonl +
  check_rules_only + score smoke pass on all three). Validity-preserving
  by design (all callable ids, build spots, trainable/research lists
  survive; `state` untouched): T1 history-off (state text median
  3,127 → 2,752 chars, −12%), T2 + economy detail (−27%), T3 + spatial
  detail (−50%). A first draft that stripped `[ids ...]` lists was
  rejected before any run: it destroys call validity mechanically and
  confounds the trimming question. Token counts to be filled from
  llama-server `/tokenize` in step 2; char counts above are exact.
  Levels shared with seat (b) via this file per programme; seat (b)s
  §5 prompt-length probes are the latency counterpart.

_(P2 seed-repeatability and baseline rows appended next)_

### Probe verdicts (probe-ollama.json, 21:11–21:18 UTC)

- **P3 — thinking is ON through Ollamas OpenAI route.** The reply message
  carries a `reasoning` field; completion_tokens = 360 (cap 384) while
  visible content is 98 chars (one PLAN line) plus 3 tool calls. Roughly
  300 tokens went to hidden reasoning despite the request carrying
  `chat_template_kwargs: {enable_thinking: false}` — Ollamas gemma4
  renderer does not honour that kwarg on this route (capability default
  thinking=true). The authors published run (HF backend) renders with
  `enable_thinking=False`; their OpenAI backend docstring states thinking
  is turned off "the way the game does it for llama-server
  (chat_template_kwargs)" — i.e. llama-server honours the kwarg, Ollama
  (this route) does not. **This is the leading candidate mechanism for
  any Ollama-vs-published agreement delta**: reasoning tokens consume the
  384-token budget before calls are emitted. Baseline rows will show the
  completion-token distribution and any cap-truncated replies; step 2
  (llama-server, thinking off) is the controlled comparison.
  — seat (a), primary evidence probe-ollama.json.
- **P2 — seed honoured.** Identical request (seed 42000) twice: identical
  visible content, identical usage (5,826/360/6,186 both times);
  tool_calls differ only in server-generated call ids (content-identical
  generation). Per-item seeding is therefore reproducible on this route
  modulo id minting, which scoring ignores. P2 wall latency 284 s is
  queueing (league warmup + flapping match spawns), not serving speed.
- **Prefix cache reporting**: `cached_tokens: 0` on both calls, including
  the identical repeat 4 min later. Either Ollamas OpenAI usage does not
  report cache hits or the cache was evicted by intervening league
  traffic; seat (b)s trace regression (§1.4) independently evidences
  prefix reuse in league conditions. Not load-bearing for agreement.
- Baseline driver relaunched 21:17Z behind the probe chain (gemma s0
  first). Match spawns flap at batch boundaries (same-second LIVE/clear
  edges 21:12:35Z, 21:17:06Z); the runner polls at 0.2 s and flags
  overlapped items.

## 2. Serving variant: llama-server direct — plan (pre-registered)

Server: `~/llama.cpp/build/bin/llama-server` (0.7.0-dev @21ec307,
CUDA-linked), GGUF `gguf/neon-brass-e2b-sft-v2g-c610_q4_0.gguf`
(sha256 82c8dd64…), port 18080, `--jinja`, one slot (`-np 1`), all layers
on GPU (`-ngl 99`). Runner: `run_eval_guarded2.py --base-url
http://127.0.0.1:18080` (identical items/seeds/scoring; backend sends
`chat_template_kwargs enable_thinking=false`, which llama-server
honours — verified from the first rows completion lengths before any
variant counts). Server launched inside a guard gap; idle server during
matches issues no inference, and the runner guard still gates every
request. Variants, one factor at a time from base (ctx 8192, flash-attn
on, KV f16/f16): V1 flash-attn off; V2 KV q8_0/q8_0; V3 ctx 16384.
Seed 0 screening; full 3 seeds for any variant moving agreement >0.01
or median non-overlapped latency >20% (latency cross-read with seat (b)
findings-perf.md §2/§3 when published). Trim token counts via
`/tokenize` on this server.

### Coordinator cross-check + sequencing change (21:20-21:2x UTC)

- **P3 confirmed and widened by the coordinator** (primary evidence:
  `neon-brass/game/ai/llm/ollama_client.gd` lines 47-55 default
  `think=true` for thinking-capable models; `llm_client.gd` passes the
  whole cfg as `extra`; `bot_profiles.gd` KEYS had no `think`, so no
  profile could disable it). The league Gemma seat has therefore also
  played thinking-ON throughout (num_predict 4096 there, so not
  budget-starved - slower, and off-distribution vs the SFT direct-answer
  training). Harness fix landed by the coordinator (think key + parsing;
  profiles `gemma-sft-balanced-nothink` and `gemma-ls-q4_0-fa-nothink`);
  the league driver runs an L0 thinking A/B ahead of the quant brackets.
  Eval-side consequence: seat (b) notes trace completion counts exclude
  reasoning tokens (separate `tokens.reasoning`), while this seat
  Ollama OpenAI-route `usage.completion_tokens` includes them -
  cross-read with care.
- **Optional arm adopted: Ollama native-API think:false, seed 0.**
  Reasoning: the llama-server arm changes two things at once vs the
  Ollama baseline (serving stack and thinking). The native arm holds
  the stack (same Ollama runner, same GGUF) and flips only thinking,
  separating the two mechanisms on the eval route. Cost is one seed-0
  run through the slow Ollama queue; sequenced after ls-base s0 in the
  screening chain. Runner: `run_eval_guarded2.py --backend
  ollama-native` (POST /api/chat, think:false, num_predict 384, same
  per-item seeds; usage + thinking_chars recorded per row).
- **Throughput sequencing.** Measured cadence: Ollama-route items queue
  behind league generations on the single Ollama runner (item 0 took
  34.3 s in a clear gap; batch-boundary probes 117-284 s). At roughly
  1-3 items per 6 min match cycle the 2,700-item baseline cannot
  complete inside round 2; its bulk will land in batch-verify windows
  and after round2.done (phase 2-4: 102 matches remaining at 21:20Z).
  The llama-server route has no shared queue, so screening runs proceed
  at gap speed. All runners now serialise through
  `eval-inference.lock` (flock around each generation; guard re-checked
  inside the lock), so baseline and screening progress concurrently
  without ever issuing parallel inference. Baseline driver relaunched
  lock-aware 21:19:50Z (resumed at 1 row). Ollama serving detail for
  the record: bundled llama-server runner, `-c 16384 -np 1
  --flash-attn auto --context-shift --keep 4`, Go-side gemma4
  renderer/parser (not Jinja).

### llama-server probe + cadence decision (21:22-21:2x UTC)

- Server healthy 22 s after gap-gated launch (base: ctx 8192,
  flash-attn on, KV f16, -np 1, -ngl 99). Generation probe (item 0,
  seed 42000): prompt_tokens 5,824 (Ollama route: 5,826 - template
  rendering differs by 2 tokens), **completion_tokens 48,
  reasoning_len 0 - thinking OFF confirmed** on this route, latency
  4.81 s cold. Same item/seed through Ollama: 360 completion tokens,
  ~300 of them hidden reasoning. First screening rows: item 0 agreement
  1.0 (3.15 s), item 1 agreement 0.667 - pipeline sound.
- Token counts (`/tokenize`, exact): system median 3,122 tokens; user
  median full 1,533 / T1 1,411 (-8%) / T2 1,176 (-23%) / T3 795
  (-48%). Tools+template overhead approx 1,250 tokens (probe total
  5,824 minus system+user). Trim savings on total prompt: T1 -2%,
  T2 -6%, T3 -13% approx - modest, because system+tools dominate and
  are prefix-cached; seat (b) rotate/nonce arms price the cache effect.
- Decode note for seat (b) cross-read: server log shows 15.9 tok/s
  eval on one contended task vs seat (b) trace estimate approx
  90 tok/s on the Ollama runner; item latencies here (3.2-9.6 s) are
  recorded per row for variant-relative comparison, conditions stated.
- **Baseline paused during round 2** (driver killed 21:2xZ at 1 row;
  resume-safe). Rationale: Ollama-route items queue 30 s+ behind league
  generations and would hold the inference lock through whole gaps,
  starving llama-server screening (3-10 s/item) that can use gap time
  productively. Baseline bulk was already gated on round2.done; the
  native think:false arm likewise moves after round 2 (20 min at full
  speed vs 15 h queued). Round-2 gap time goes to llama-server runs:
  base s0, variants V1-V3 s0, trims s0. Baseline + native + expansions
  run at full speed after round2.done.

### Cadence measurement + guard correction (21:38-21:4x UTC)

- **Intra-batch match handoffs are sub-second.** Match
  qwen-gemma s1 ended and s2 spawned with no clear edge visible to a
  0.25 s transition logger (manifest mtime 21:38Z, s2 trace growing by
  21:39Z, logger silent). profiles.py writes results and spawns the
  next godot within a few hundred ms. Seat (e) tens-of-seconds gaps
  describe batch boundaries (verify + courtesy + warmup), not
  intra-batch handoffs.
- **Guard correction (this seat, owned):** the lock-aware runner
  re-checked match_live inside the flock and abandoned the item if a
  match had started - stricter than the inherited guarded runner
  (check at item start) and fatal to sub-second gap-catching (0 items
  caught across the 21:38 handoff). Restored inherited semantics:
  guard checked once at item start, poll 0.05 s, flock retained for
  serialisation only, overlapped flag records mid-item match starts.
  Runner restarted 21:40:10Z, resumed at 2 rows.
- **Yield model (measured):** approx 1 item per intra-batch handoff
  (item runs into the next match start, flagged overlapped), plus
  full-speed bursts in batch-verify windows (6 replays approx 20-60 s
  clear per phase-2 boundary; phase-3 end verify of 60 replays is the
  largest window). LLM-vs-LLM matches run 12-17 min (qwen-gemma s1:
  21:23:27-21:38Z). Projected round-2 yield: roughly 100-150
  llama-server items - **no 300-item run completes inside round 2**.
  Programme completion is therefore gated on round2.done, after which
  all routes run at full speed (llama-server approx 3-10 s/item,
  Ollama queue-free similar). This is deficit D3 below; the booking is
  rebooked to cover the post-round-2 window.
- Partial-data honesty: eval_v2 items are shuffled (phase/faction
  balanced in every 50-item block, verified), so prefix agreement is
  an unbiased early estimate with wide confidence intervals - usable
  as signal, never reported as a run result.

### Guard fixes, second instance (21:52-21:56 UTC)

- The 21:52:57Z handoff (1 s clear window, logger-verified) was caught
  by the runner (preload printed) but the item was abandoned by a
  second re-check: post-preload `if match_live(): continue`. Removed;
  preload is part of item start under check-at-item-start semantics.
  Runner restarted 21:56:07Z (resume 2 rows). Two self-inflicted
  throughput faults, both mine, both fixed and recorded: in-lock
  re-check (21:40Z) and post-preload re-check (21:56Z). The inherited
  guarded runner had neither.
- Server timing (task 103, item 1): prompt eval 1,309 tok/s over 1,695
  uncached tokens (prefix cache reused the rest), decode 15.9 tok/s
  (62.9 ms/tok). Item latency is decode-bound: approx 1.3 s prefill
  tail + 3-10 s decode. Seat (b) owns the 16 vs approx 90 tok/s
  decode comparison against the Ollama runner; variant latencies here
  are relative under stated conditions.

### Thor door outage (21:58-22:11 UTC)

SSH banner exchange timed out for approx 13 min (Oracle tunnel
listener alive, autossh reconnected 22:00Z, forwarded-connection
backlog peaked at 98 - consistent with Thor sshd MaxStartups
exhaustion under multi-lane retry load; recovered when the backlog
drained to 6). Detached runners/chains were unaffected: item 2 landed
at the 22:04Z handoff during the outage. Load on recovery: 10.4
(14 cores). No programme state lost.

### bf16 fetch setback (observed 23:01 UTC, coordinator-owned)

Fetch attempt 1 exited; shards 2 and 3 were quarantined as
`.corrupt-20261219` (1.75 GB and 2.65 GB) and attempt 2 began
22:51:56Z (shard 2 refetching, 835 MB at 23:01Z). Shard 1 remains
sha256-verified. Quant step (step 3) remains blocked on FETCH-DONE +
coordinator conversion; ETA approx 01:30Z at observed rates. This
seat runs no competing downloads.

### Guard false-positive fix (00:06 UTC)

Two cap-gemma handoffs were missed with no server task issued. Cause
found by /proc inspection: sibling seats probe processes carry the
literal guard pattern in their command lines (e.g. pid 681963,
python3), and the /proc scan matched them as live matches. The guard
now requires argv0 to be the godot binary. The inherited pgrep guard
had the same exposure in principle (pgrep -f matches any cmdline);
the bracket pattern protected only shells quoting the bracket form.
Runner restarted 00:06Z at 18 rows.

### Quants unblocked + port-18080 coordination (00:10 UTC)

Coordinator: FETCH-DONE-ROBUST 00:01Z (root cause of earlier failures:
truncated curl transfers accepted as complete); strict conversion
00:05Z. `quants/` holds f16 (9.27 GB), q8_0 (4.95 GB), q5_k_m
(3.62 GB), q4_k_m (3.42 GB) + authors q4_0 (3.35 GB), hash-gated.
Step 3 unblocked. Sequencing: quant screening joins the variants
chain after serving variants and trims (all seed 0 first, expansions
per the >0.01 / >20% rule), with **f16 added as the quant-ladder top
rung** - it separates quantization loss from serving-stack loss
against the authors bf16/H100 0.291. League L4 brackets share port
18080 via the managed llama-server, one at a time: runners now verify
the served model via /props before every item (expected-GGUF check),
wait while another model holds the port, restart their own server
when the port is free, and retry (never record) backend-error items.
Base runner restarted with server management 00:10Z at 18 rows.

### Partial signal, llama-server q4_0 base s0 (00:52 UTC, n=20/300)

Prefix estimate (items shuffled, so unbiased; CI wide): agreement
0.2917 (95% CI 0.11-0.47), valid 1.0, parse 1.0, clean 1.0, plan 1.0,
zero call errors in 20 items, median 1 call/item. The point estimate
coincides with the authors 0.291 but n=20 cannot distinguish 0.29 from
0.15 or 0.45 - recorded as signal only, not a result. Format health
(parse/valid at ceiling) matches the authors published shape.
Intent breakdown (n=1-3 each, noise-dominated): wait 1.0, build
0.556, army 0.583; gather/research/set_rally/train/ability 0.0 so
far - flagged for the full-run breakdown, not interpreted yet.
15/20 items overlapped a match start (handoff-caught); non-overlapped
median latency 3.15 s (n=5).

Phase 2 ended 01:15:58Z; the verify + phase-3 warmup window yielded
32 items (21 to 53 rows). Partial at n=53 (01:17Z): agreement 0.295
(95% CI 0.183-0.407), valid/parse/clean/plan all 1.0. Still
consistent with the authors 0.291; the interval now excludes the
untuned-base region (0.080) by a wide margin. Phase 3 (v1 league,
60 matches, scripted seats included) should yield more per hour than
phase 2.

Partial at n=83 (01:27Z): agreement 0.2667 (CI 0.180-0.353), valid
0.9802, parse 1.0, clean 0.9759, plan 1.0. Intent structure now
visible (n=6-11 per intent): wait 0.80, army 0.537, build 0.364,
train 0.267, ability 0.183, gather 0.044, set_rally 0.044,
research 0.0 (n=6), workers 0.0 (n=9). The model systematically
under-predicts worker-assignment and research intents relative to
the reference policy; whether this structure is also present in the
authors bf16 run (same items, same reference) is determinable only
from their per-item data, which is not published - the f16 arm will
show whether quantization changes the structure or only the level.
Phase split is flat (early 0.288 / mid 0.258 / late 0.255); faction
hackers 0.300 vs suits 0.239 (n=38/45, within noise).
