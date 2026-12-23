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

### SFT-progression screening slotted (01:35 UTC, coordinator)

Casey directed more candidate-model downloads (16:33 AKST); the
wide-experiment programme owns them (serial, hash-gated), including
the authors earlier SFT checkpoints v2d/v2f GGUFs. This lane reuses
their files and pulls nothing. As of 01:35Z no v2d/v2f files have
landed (wide lane mid Wave-0 census; downloads/ holds only the
original gemma pull records). Slotted: `run-progression.sh` waits for
the baseline-battery marker and the variants chain (serialising port
18080), then runs seed-0 decision-eval for v2d and v2f on the
identical llama-server arm as v2g (ctx8192, flash-attn on, KV f16,
thinking off). Full 3 seeds if within noise of v2g or better. The
progression question - whether the DAgger rounds (v2e/v2f/v2g)
reduced state-tracking errors on our conditions or only eval
agreement - will be answered from agreement plus the per-item
invalid-call error profile recorded in each run rows (the coordinator
runs matching league brackets and the rejection-taxonomy comparison
centrally). Results land in a progression section of this file.

Door event 02:14-02:17Z: Oracle tunnel slots 2222/2224/2225 all down
simultaneously (2223 unaffected), autossh restored 2225 by 02:17Z.
Thor uptime 2 days - no reboot; all eval processes and rows intact
(91 rows on recovery). Consistent with a home-network path event,
not a Thor fault. Detached runners continued throughout.

Partial at n=93 (02:44Z): agreement 0.2595 (CI 0.178-0.341), valid
0.9821, parse 1.0, clean 0.9785, plan 1.0. Only 2 invalid calls in
93 items (both bad_spot build-position errors). The agreement gap
is intent selection, not format: 64/93 items score zero (model
intent set disjoint from the reference set), and median calls/item
is 1 against multi-intent references. Whatever the final level, the
error structure on this stack is "valid calls, different choice" -
the quantity the f16/quant arms and the v2d/v2f progression will
move or fail to move.

Partial at n=100 (03:23Z): agreement 0.2713 (CI 0.192-0.351), valid
0.9837, parse 1.0, clean 0.98, plan 1.0. Intent structure (n=8-12
each): wait 0.667, army 0.528, build 0.333, train 0.306, ability
0.167, set_rally 0.127, research 0.125, gather 0.075, workers 0.0
(n=10). The workers zero is now a signal, not noise: on
worker-assignment reference states the model never produces a
matching intent. Phase remains flat (0.281/0.272/0.262); faction
hackers 0.290 vs suits 0.254 (within noise at this n). Whether the
workers gap is a training-data property (DAgger rounds v2e-v2g) is
exactly what the v2d/v2f progression screening tests.

## Faction-split agreement (decisive test for Suits passivity)

Seat (d) closed Suits passivity to (1) price-blind ordering prior
amplified by Suits prices, or (2) SFT-data faction imbalance. The
eval test: faction-split agreement (items 156 suits / 144 hackers).
Method: `faction_split.py` per arm - faction agreement with CI,
hackers-suits difference, composition adjustment (null: per-intent
skill faction-independent; faction gaps from intent mix only;
residual = observed - composition-predicted, bootstrap CI), and
intent x faction table. Item composition matters: workers
references are 23 suits / 5 hackers, train 26 hackers / 10 suits,
build 24 suits / 12 hackers; reference intent-set sizes are equal
(1.32 hackers / 1.28 suits), so no F1-denominator asymmetry.

### Interim: llama-server q4_0 base s0, n=108/300 (05:08 UTC)

- hackers 0.2780 (n=50, CI 0.165-0.391), suits 0.2454 (n=58, CI
  0.143-0.348); diff +0.0326 (CI -0.120 to +0.185). Zero-rates
  0.660 / 0.707; valid 0.984 / 0.971.
- Composition adjustment: predicted diff from intent mix alone
  +0.0167; residual diff +0.0159 (bootstrap CI -0.101 to +0.125).
  Roughly half the raw gap is composition; the faction-specific
  residual is indistinguishable from zero at this n. Direction
  leans candidate (1) - no faction-specific eval deficit - but the
  interval is too wide to decide. Full run (n=300) tightens the
  residual CI to about +-0.05; 3-seed pooling to about +-0.03.
- Workers detail (12 rows, all agreement 0): every reference is
  workers:move:home or workers:move:away (worker repositioning).
  The model answers wait (5), build:depot (4), army:engage:home,
  train:worker, train:infantry - never a workers:move call. 11/12
  are suits items. The deficit is intent-specific (worker
  repositioning under threat), and its suits concentration comes
  from the reference distribution, not from a suits-specific model
  failure on other intents (build: suits 0.400 n=10 vs hackers
  0.000 n=4; wait: suits 0.750 vs hackers 0.600 - both noisy,
  neither suits-negative).

Every arm (baseline battery, serving variants, quants, trims,
progression) will carry this faction split; the table is updated
as runs complete. First reportable read is this interim; the
decisive read is the pooled 3-seed ls-base + baseline arms.

## 2. Serving variant: llama-server direct (q4_0)

### Base configuration, seed 0 complete (09:33 UTC)

llama-server (ctx8192, flash-attn on, KV f16, -np 1, --jinja,
thinking off via chat_template_kwargs), 300/300 items, same items/
seeds/scoring as the baseline arm. Wall time 33,795 s of which
32,662 s was match-guard waiting; 76/300 items overlapped a match
start (flagged; agreement unaffected, latency reported split).

| arm | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| authors bf16/H100 (3 seeds) | 0.291 | 0.990 | 1.000 | - | - |
| ls q4_0 base s0 (Thor) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 |

Invalid calls: 11 total (bad_spot 7, unknown_unit 2, unknown_arg 1,
bad_type 1). Non-overlapped median item latency 3.584 s (n=224;
mean 3.95, p95 8.32). Breakdown: phase early 0.221 / mid 0.273 /
late 0.261; intent army 0.500, wait 0.500, build 0.326, ability
0.267, train 0.208, research 0.132, gather 0.126, set_rally 0.121,
workers 0.000 (n=28). The -0.038 agreement delta vs the authors
bf16 number is seed-0 only; seeds 1/2 are queued behind the
variants chain (run-ls-base-seeds.sh) for the 3-seed headline, and
the f16 arm separates quantization from stack.

### Faction split, complete s0 (reportable)

- hackers 0.2625 (n=144, CI 0.199-0.326), suits 0.2440 (n=156, CI
  0.182-0.306); diff +0.0185 (CI -0.070 to +0.107). Valid by
  faction 0.9679 / 0.9719 - equal.
- Composition adjustment: intent-mix-only predicted diff +0.0040;
  faction-specific residual +0.0146 (bootstrap CI -0.065 to
  +0.089). No faction-specific eval deficit is distinguishable
  from zero; residuals beyond +-0.09 are excluded at this n.
- Workers intent: 0.000 in both factions (hackers n=5, suits
  n=23). All 28 references are workers:move:home/away; the model
  never emits a workers:move call (answers wait/build:depot/
  train:infantry/army moves, twice no call at all). The blindness
  is intent-specific and faction-symmetric; its suits weight in
  the raw split comes from the reference distribution (23 of 28
  workers references are suits states).
- Intent x faction shows no consistent suits-negative pattern
  (army, wait, set_rally favour suits; ability, research, train
  favour hackers; all cells n=10-26).

Reading for seat (d) candidates: eval agreement is faction-equal
within +-0.09 (residual) while in-game Suits play collapses - this
supports candidate (1), the price-blind ordering prior amplified
by Suits prices, over candidate (2) SFT faction imbalance. The
LoRA prescription that follows is price-aware rows (and
workers:move rows, a distinct intent gap this battery exposes),
not faction rebalancing. Pooled 3-seed arms tighten the residual
bound to about +-0.05 (per arm) and +-0.03 (arms pooled); the
baseline Ollama arm and quant arms will each carry the same split
as they complete.

### Variant V1 flash-attn off, interim paired read (n=101, 09:58 UTC)

Same items/seeds as base s0, so paired per-item comparison:
agreement delta -0.0172 (sd 0.255, SE 0.025 - noise); 65/101 items
produce identical intent sets (flash-attn numerics reroute sampling
on about a third of items). Paired latency ratio median 5.73x
(n=66 non-overlapped pairs). Server timings give the mechanism:
fa-off prompt eval 247 tok/s vs fa-on ~1,309 tok/s - prefill of the
uncached tail costs ~5x. Two early items timed out under wide-lane
+ phase-4 contention (backend-error retry held; no false rows).
Verdict shape: flash-attn off is rejected on latency alone; the
agreement question settles at s0 completion. Expansion rule note:
the >20% latency trigger is met decisively, but extra seeds cannot
change a rejection grounded in server-timing mechanism + paired
5.73x item latency; seeds 1/2 will run only if s0 agreement moves
>0.01 (recorded deviation from the letter of the rule, flagged to
the coordinator).

Progression inputs ready (coordinator, 10:24 UTC): wide lane
acquired v2d/v2f GGUFs into downloads/wide-acquire/
(neon-brass-e2b-sft-v2d_q4_0.gguf 3,349,510,208 bytes;
neon-brass-e2b-sft-v2f-c360_q4_0.gguf 3,349,510,272 bytes). v2d
sha256 verified against the HF etag by the coordinator (66da8ca6...,
exact) and imported as Ollama neon-brass-gemma-v2d; v2f imported as
neon-brass-gemma-v2f. Eval screening serves the GGUFs directly via
llama-server (identical arm to v2g). Progression watcher updated:
wide-acquire glob + serialised after baseline battery, variants
chain, and base seeds (port 18080 one-at-a-time). Faction split
(faction_split.py) applies to v2d/v2f arms as to every arm.

### Variant V1 flash-attn off, seed 0 complete (11:34 UTC)

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| ls q4_0 base s0 (fa on) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| ls q4_0 faoff s0 | 0.2375 | 0.9485 | 1.0000 | 0.9367 | 1.0000 | 10.567 s |

Paired per-item (same items/seeds): agreement delta -0.0154
(SE 0.0145; CI -0.044 to +0.013), identical intent sets 201/300,
paired latency ratio median 2.77 (n=208 non-overlapped pairs;
contention differs between arms, so the server-timing mechanism -
fa-off prompt eval 247 tok/s vs fa-on ~1,309 tok/s - is the cleaner
latency evidence). Invalid calls 19 (bad_spot 12) vs base 11.
Faction split: hackers 0.2229 / suits 0.2509, diff -0.0279 (CI
-0.114 to +0.059) - sign flips vs base, both include zero;
faction-equal reading is robust across arms.

Verdict: flash-attn off rejected for serving (prefill cost ~5x by
server timings, item latency ~3x paired, no agreement benefit).
The point-estimate agreement move (0.0154) crosses the 0.01
expansion trigger, so seeds 1/2 are queued (run-faoff-seeds.sh,
serialised after base seeds) to settle whether the delta is real;
the paired test at s0 says noise. KV-q8_0 (V2) started 11:34Z.

### Variant V2 KV cache q8_0, seed 0 complete (18:56 UTC)

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| ls q4_0 base s0 (KV f16) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| ls q4_0 kvq8 s0 | 0.2549 | 0.9491 | 1.0000 | 0.9433 | 1.0000 | 6.314 s |

Paired: agreement delta +0.0020 (SE 0.0156), identical intents
197/300, paired latency ratio median 2.03 (n=190). Invalid calls 19
(bad_spot 9, unknown_arg 5, site_busy 2, off_map 1, unknown_unit 1,
bad_type 1) vs base 11. Server timings: prompt eval 1,298 tok/s
cold (base 1,309), uncached tail 701 tok/s; decode 12.85 tok/s
(77.8 ms/tok) vs base 15.9 tok/s (62.9 ms/tok) - ~24% slower decode
by server timing, measured under PM-AR-era contention, so the KV
dequant cost is bounded by, not equal to, that delta; seat (b)'s
clean probes price it. Faction split: hackers 0.2586 / suits
0.2515, diff +0.0071 (CI -0.081 to +0.095) - faction-equal again.

Verdict: KV q8_0 is agreement-neutral (delta 0.002, inside the 0.01
expansion trigger) with a decode-cost penalty to be priced cleanly
by seat (b); no seed expansion - extra seeds cannot deconfound the
latency comparison, and the agreement question is settled at s0.
Round 2 ended 14:32Z; baseline battery resumed (gemma s0 56/300 at
18:57Z, gated by PM-AR/L0 matches). V3 ctx16k started 18:56Z.
Door outage 7 (17:59Z banner timeout, backlog; banner back ~18:00Z)
- runners unaffected.

### Process notes to 2026-12-21 14:07 UTC (door, guard, yield)

Recorded late; times are UTC and row counts are `wc -l` on the
result files at the stated check. Detached Thor runners continued
through every door event below; no rows were lost and no resident
service was restarted.

- Door outage 5 (2026-12-20 ~09:25-09:28Z): SSH connection closed
  by remote host, then the Oracle 2225 listener was down;
  autossh restored it by 09:28Z. Rows grew 175 to 220 during the
  outage (phase-4 warmup window), confirming the runners were
  unaffected.
- Door outage 6 (2026-12-20 ~10:12-10:16Z): banner timeout with
  2225 flapping (present, then refused 45 s later); banner back
  10:15:57Z. Runners unaffected.
- `llama_server_ctl.sh` guard stall (2026-12-20 11:34-12:26Z,
  owned): the ctl script still used the inherited
  `pgrep -f` match guard, so sibling seats' command lines carrying
  the literal guard pattern read as live matches and the KV-q8_0
  server start stalled for ~52 min with no godot live. Patched
  12:29Z to the same godot-only `/proc` scan as the runner
  (argv0 must end with `godot`, plus `cli_main.gd` and the match
  flag; poll 0.5 s to 0.05 s). The kvq8 server then started and
  was healthy at 12:26:53Z; item 0 followed at 12:27:02Z. This
  was the second instance of the sibling-cmdline false-positive
  class (runner fixed 00:06Z; ctl script missed in that pass).
- Door outage 8 (2026-12-20 ~23:04-23:09Z): 2225 listener down
  (only 2223 listening; Oracle journal shows thor-tunnel sessions
  closed 23:04:48Z); autossh restored the tunnel and the banner
  answered at 23:09:46Z. Thor uptime 3 days 3:47 (no reboot);
  rows intact (ctx16k 47, gemma s0 93 at recovery check).
- Door outage 9 (2026-12-21 ~02:39-02:41Z): 2225 down at the
  02:39:45Z check; banner back 02:41:38Z. Rows unchanged (58/103).
- V3 ctx16k yield (started 2026-12-20 18:56Z): early burst to 44
  rows by 19:20Z, then 44 rows flat for ~3 h (19:20-22:27Z) under
  dual PM-AR + wide matches (two godot matches live concurrently,
  verified 21:10Z with both runners alive). Yield since has been
  ~1 item per match handoff with bursts in verify gaps: 45
  (22:27Z), 61 (03:25Z), 100 (06:04Z), 125 (07:51Z), burst
  125 to 148 (07:57-08:03Z), 164 (08:26Z), 181 (13:23Z), 183
  (14:07Z). Baseline gemma s0 (Ollama OpenAI route) has tracked
  the same gate: 182 (09:03Z), 199 (13:23Z), 201 (14:07Z). The
  limiter is sibling-lane match load (PM-AR llama E2/bracket at
  last checks), not eval speed: full-speed item time is ~4-10 s.
- Booking heartbeat 2026-12-21 13:36Z (agent-inbox 5a7341e):
  check-by extended to 2026-12-22T01:36Z. Seat (b) lane
  gemma-test-improve-perf reported DONE 08:05Z (schedule record);
  its final latency tables are cross-read in the variant verdicts
  below as arms complete. Seat (a) remains on port 18080.

Signed: seat (a) decision-eval runner.

### Cross-read with seat (b) final latency tables (2026-12-21)

Seat (b) findings-perf.md finalised 2026-12-21 08:01Z
(SEQUENCE4 DONE; corrected blocks with explicit `-np 1`/FA/KV/ctx
args after their D-P9 default-config invalidation). Read against
this seat's variant verdicts; agreement numbers remain this
seat's, latency mechanisms are jointly priced.

- Flash-attn: seat (b) corrected rotate comparison (cache-resident
  regime, FA-off window lighter by decode gauge 33.0 vs 62.9
  ms/tok yet prompt-eval 1,767 vs 1,199 ms, +47%) supports FA on;
  their nonce (cold) comparison is drift-dominated and no claim
  is made from it. This seat's server timings (fa-off prompt eval
  247 tok/s vs fa-on ~1,309 tok/s on the uncached tail) price a
  colder regime under heavier contention. The two seats agree on
  the verdict (keep flash-attn on); the magnitude is
  regime-dependent (+47% resident prefill by seat (b)'s gauge-
  corrected comparison; ~5x uncached-tail prefill by this seat's
  server timings). V1 rejection stands on both.
- KV q8_0: seat (b) finds no measurable KV-quantisation latency
  effect in either direction at ctx8192 or ctx16384 (improvements
  track their decode contention gauge; q8 saves 26 MiB at ctx8192
  and 48 MiB at ctx16384). This seat's V2 server timing (decode
  12.85 vs 15.9 tok/s, ~24% slower under PM-AR-era contention)
  was recorded as an upper bound, not the KV cost; seat (b)'s
  gauge-corrected reading supersedes it for the latency price:
  KV q8_0 is latency-neutral within drift. V2's agreement verdict
  (delta +0.0020, neutral) is unchanged; the combined reading is
  that KV type is a memory lever only (26-48 MiB at these
  contexts), with f16 the default and q8_0 available where memory
  margin binds.
- Context 16384: seat (b) prices ctx16384 as speed-free on
  <=6.7k-token prompts (rotate 609 vs 643 ms, nonce 0.40 ms/tok
  both, against the adjacent q8-ctx8k block) at +56 MiB (f16) /
  +34 MiB (q8), and recommends `-c 16384 -np 1 --flash-attn on`.
  This seat's V3 agreement arm (in flight) tests the quality side
  of the same choice: prompts are ~5.8k tokens with no truncation
  at either ceiling, so any agreement delta is sampling rerouting;
  the identical-intent rate is the sharp statistic. The serving
  recommendation follows seat (b) on latency/memory; V3 settles
  whether agreement is in fact unchanged.
- Quants: seat (b) prices q4_k_m/q5_k_m latency-neutral vs q4_0
  (q5_k_m at matched decode gauge: rotate +8%, nonce +2.6%, inside
  p90 spread; q4_k_m ratios track gauge) and q8_0 speed unproven
  (window too light) at +982 MiB; GPU footprints q4_0 1,652 /
  q4_k_m 1,716 (+64) / q5_k_m 1,908 (+256) / q8_0 2,634 MiB.
  Their conclusion - the quant decision is a memory/quality
  decision for this seat's evidence to settle - is adopted: the
  quant ladder below reports agreement per quant against these
  memory prices. One seat-(b) flag is carried into the quant
  arms: q4_k_m thinkon completions were shorter (median 262, 2/10
  at cap) than q8_0/q5_k_m (384, 6/10) on identical items/seeds at
  a similar decode gauge. This seat's quant arms run thinking-off,
  so completion-length distributions are directly comparable
  across quants and will confirm or close that flag on the quality
  side.

Signed: seat (a) decision-eval runner.

### Baseline Ollama OpenAI route, seed 0 complete (16:13 UTC)

Conditions: Ollama OpenAI route (`http://127.0.0.1:11434`), model
`neon-brass-gemma` (q4_0 GGUF, gemma4 renderer/parser, runner
ctx16384), items `eval_v2.jsonl` sha256 `ff26cdee...`, temperature
0.7, max_tokens 384, per-item seed `0*100003+idx`, ruleset v2,
match-guarded. Wall 92,451.8 s, of which 86,293.2 s match-guard
waiting; 140/300 items overlapped a match start. Thinking is ON
on this route: the renderer's capability default applies and the
`enable_thinking: false` kwarg is not honoured (probe P3).

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| authors bf16/H100 (3 seeds) | 0.291 | 0.990 | 1.000 | - | - | - |
| ls q4_0 base s0 (thinking off) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| Ollama baseline s0 (thinking on) | 0.039 | 0.9583 | 0.2333 | 0.22 | 0.26 | 7.031 s |

Paired per-item vs ls-base s0 (same items/seeds): agreement delta
-0.214 (SE 0.0231; CI -0.259 to -0.169), identical intent sets
16/300, paired latency ratio median 1.919 (n=129 non-overlapped
pairs). Zero-agreement rate 0.947 vs 0.683 on ls-base.

Mechanism - budget starvation, evidenced four ways:

- Emission failure, not validity failure: 230/300 replies carry
  zero tool calls (n_calls distribution 0:230, 1:51, 2:14, 3:4,
  5:1); of the 230 unparsed replies, 217 have empty content and
  `tool_calls: None`. Only 4 invalid calls in 96 emitted
  (bad_type 2, bad_spot 1, cannot_train_here 1) - when calls
  emerge they are as valid as the ls arm's.
- Truncation signature: 13 unparsed replies carry PLAN text cut
  mid-sentence (e.g. idx 40: "PLAN: Gather the army at"), and 12
  replies carry a PLAN line with no calls - generation reaches
  the visible channel only after hidden reasoning and is cut by
  the 384-token budget before calls are emitted. Unparsed
  replies are not fast failures: median latency 12.456 s vs
  11.471 s parsed - long generations producing nothing visible.
- Prompt-length gradient: parse rate falls monotonically with
  phase as the user prompt grows (median user chars early 2,089
  / mid 3,142 / late 3,543): parse early 0.363 (n=91), mid 0.208
  (n=106), late 0.146 (n=103); empty-content rate 0.626 / 0.736 /
  0.816; agreement 0.068 / 0.052 / 0.000. Longer state draws more
  hidden reasoning and starves emission more completely; late
  items score zero agreement across all 103 items.
- Probe closure: P3 measured the same item/seed at 360
  completion tokens for 98 visible chars + 3 calls on this route
  vs 48 completion tokens thinking-off on llama-server. Rows on
  this route store no usage field, so the per-item reasoning
  count is not directly recorded; the four signatures above plus
  P3 are the evidence. Conditional on emitting calls, agreement
  is 0.167 (n=70) - still below ls-base overall (0.253),
  consistent with reasoning-perturbed sampling on the subset
  where reasoning terminated early enough to emit.

Faction split (faction_split.py): hackers 0.0352 (n=144, CI
0.011-0.060, zero-rate 0.944, valid 0.9535); suits 0.0424 (n=156,
CI 0.012-0.072, zero-rate 0.949, valid 0.9623); diff -0.0072 (CI
-0.046 to +0.032); composition-adjusted residual diff -0.0048
(bootstrap CI -0.039 to +0.030). The collapse is
faction-symmetric: budget starvation hits both factions equally,
and the decisive-test reading is unchanged (candidate (1)
price-blind ordering prior over candidate (2) SFT faction
imbalance). Workers references again 0.000 in both factions,
now mostly empty replies (20 of 28 model intent sets empty).

Verdict: the Ollama OpenAI route as configured (thinking on,
384-token budget) is not a viable serving route for this
checkpoint: -0.214 agreement against thinking-off llama-server
on identical items/seeds, driven by parse collapse (0.233 vs
1.000), not by call validity (0.958 vs 0.970). Against the
authors' bf16 0.291 the seed-0 delta is -0.252, of which the
ls arm attributes -0.038 to quantisation/stack at thinking-off
and this arm attributes the remainder to thinking-on budget
starvation. The queued Ollama-native think:false arm is the
decisive separator (same stack, thinking off): pre-registered
rule - expand it to seeds 1/2 if its s0 agreement differs from
this baseline s0 by >0.01. Gemma s1/s2 continue for per-seed
spread of the collapsed arm (s1 started 16:14Z, 4 rows at last
check). Cross-check: the coordinator verified the league seat
also played thinking-on, but at num_predict 4096 the league is
not budget-starved; the L0 league A/B prices that side, while
this battery prices the eval-route budget interaction.

Signed: seat (a) decision-eval runner.

### Variant V3 context 16384, seed 0 complete (16:15 UTC)

Conditions: llama-server q4_0, ctx16384 (base 8192), flash-attn
on, KV f16, `-np 1`, `--jinja`, thinking off; items sha256
`ff26cdee...`, temperature 0.7, max_tokens 384, per-item seed
`0*100003+idx`. Wall 76,725.7 s, of which 72,176.9 s match-guard
waiting; 124/300 items overlapped a match start (base s0: 76).

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| ls q4_0 base s0 (ctx8192) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| ls q4_0 ctx16k s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 5.852 s |

Paired per-item (same items/seeds): agreement delta exactly
0.0 (max per-item |delta| 0.0); identical intent sets 300/300;
identical replies 300/300 (content + call names/arguments, server
call ids ignored); identical error profile (bad_spot 7,
unknown_unit 2, unknown_arg 1, bad_type 1). Faction split is
therefore the base s0 split by construction: hackers 0.2625 /
suits 0.2440, diff +0.0185 (CI -0.070 to +0.107), residual
+0.0146 (CI -0.065 to +0.089).

Reading: at fixed per-item seeds, llama-server sampling is
deterministic given identical logits, and the context ceiling
does not enter the logits for prompts that fit both ceilings
(eval prompts ~5.8k tokens, max ~6.7k with tools/template).
Context size is thus agreement-identical in the strong sense -
not merely within noise, but generation-identical - while
flash-attn and KV type reroute sampling through numerics
(identical intents 201/300 and 197/300 respectively). The paired
latency ratio (median 1.645, n=144 non-overlapped pairs; non-ovl
p95 48.6 s vs 8.3 s) prices the contention era, not the context:
V3 ran under dual PM-AR/wide matches with 124 overlapped items.
Seat (b)'s gauge-corrected blocks price ctx16384 speed-free at
+56 MiB (f16) and recommend `-c 16384 -np 1 --flash-attn on`;
that recommendation is adopted on the combined evidence (their
latency/memory price + this arm's generation-identity). No seed
expansion: the agreement move is exactly zero with identical
outputs, and extra seeds would replicate the base seeds'
generations under the same determinism; the latency question is
settled by seat (b)'s corrected blocks. Variants chain advanced
to trim T1 at completion (6 rows at 16:16Z); baseline gemma s1
at 25 rows.

Signed: seat (a) decision-eval runner.

### Baseline Ollama OpenAI route, seed 1 complete (19:19 UTC)

Same conditions as seed 0 (Ollama OpenAI route, thinking on,
temperature 0.7, max_tokens 384, per-item seed `1*100003+idx`).
Wall 11,127.0 s, of which 9,183.0 s match-guard waiting; 41/300
items overlapped (seed 0 ran under heavier match load: 140).

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| Ollama baseline s0 | 0.0390 | 0.9583 | 0.2333 | 0.2200 | 0.2600 | 7.031 s |
| Ollama baseline s1 | 0.0404 | 0.9239 | 0.2333 | 0.2100 | 0.2633 | 5.754 s |

The collapse replicates seed-stably: agreement 0.0390 vs 0.0404
(spread 0.0014), parse 0.2333 in both seeds (70/300 parsed, 230
zero-call replies in each seed), parsed-only agreement 0.167
(s0) vs 0.173 (s1). The prompt-length gradient replicates: parse
early 0.341 / mid 0.236 / late 0.136 (s0: 0.363 / 0.208 /
0.146); late agreement 0.0078 (s0: 0.0000). Invalid calls 7/92
(s0: 4/96) - validity remains a non-issue at the floor; emission
is the failure in both seeds.

Faction split s1: hackers 0.0255 (n=144, CI 0.003-0.048) /
suits 0.0543 (n=156, CI 0.020-0.088); diff -0.0288 (CI -0.069 to
+0.012); residual diff -0.0210 (bootstrap CI -0.055 to +0.014).
Pooled s0+s1 (n=600): hackers 0.0303 (n=288) / suits 0.0484
(n=312); diff -0.0180 (CI -0.046 to +0.010); residual diff
-0.0129 (bootstrap CI -0.037 to +0.013). Suits sit nominally
above hackers at the floor in both seeds, driven by the wait
intent (pooled wait agreement suits 0.167, n=42, vs hackers
0.067, n=30) - wait is the intent the starved route still emits
- but every interval includes zero and the composition-adjusted
residual excludes faction effects beyond about +/-0.04 pooled.
The decisive-test reading is unchanged. Workers references:
0.000 in both factions in both seeds (56 pooled rows).

Per-seed headline so far (Ollama thinking-on arm): agreement
0.0390 / 0.0404 (mean 0.0397, spread 0.0014); valid 0.9583 /
0.9239; parse 0.2333 / 0.2333. Seed 2 started 19:19Z (8 rows at
last check); the native think:false arm follows it in the
chain. Trim T1 at 287/300 at last check.

Signed: seat (a) decision-eval runner.

### Trim T1 (history off), seed 0 complete (20:37 UTC)

Conditions: llama-server q4_0 base config (ctx8192, flash-attn
on, KV f16, thinking off), items `trim-t1.jsonl` sha256
`eb944998...` - eval_v2 states with the "Your recent notes:"
history block removed from the user message (median user tokens
1,533 to 1,411, -8%; total prompt -2%). Same states, factions,
reference intents and per-item seeds as base s0; temperature 0.7,
max_tokens 384. Wall 15,634.7 s, of which 13,806.3 s guard
waiting; 50/300 items overlapped.

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| ls q4_0 base s0 (full obs) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| ls trim T1 s0 | 0.1506 | 0.9620 | 1.0000 | 0.9533 | 1.0000 | 5.711 s |

Paired per-item vs base s0: agreement delta -0.1023 (SE 0.0256;
CI -0.153 to -0.052); identical intent sets 60/300 (the prompt
change reroutes sampling on most items, as expected); zero-rate
0.797 vs 0.683. Invalid calls 15/395 (bad_spot 7, unknown_arg 4,
unknown_unit 4) vs base 11/365 - validity holds; the loss is
choice quality, not format.

Where the loss sits: wait -0.389 (0.500 to 0.111), army -0.174,
ability -0.146, build -0.144, research -0.115; train +0.097
(0.208 to 0.306) and workers +0.024 are the only gains. By phase:
early 0.189 (base 0.221), mid 0.138 (0.273), late 0.129 (0.261)
- mid/late agreement halves. Reading: the notes history carries
decision-relevant state (own prior orders and plans, recent
events in compressed form) and its weight grows as the game
progresses; without it the model over-orders (train up, wait
collapses) instead of waiting for production already in train.
The trim also shifts the input away from the SFT training format;
this arm cannot separate information removal from distribution
shift, and does not need to for the serving verdict: both act in
the same direction. One workers-reference item (idx 102, suits)
scored 0.667 with a workers:move:home call - the first
workers:move emission in any arm; 27/28 workers items still
score zero, so the workers blindness stands.

Latency: paired ratio median 1.477 (n=192 non-overlapped pairs)
prices the contention era (T1 ran 16:15-20:37Z under PM-AR
bracket matches), not the trim. Seat (b) prices resident-regime
trimming at ~50 ms per 1k tokens saved; T1 saves 122 user tokens
median, worth ~6 ms/item - negligible against a -0.102 agreement
cost. Faction split: hackers 0.1713 / suits 0.1314, diff +0.0399
(CI -0.031 to +0.111), residual +0.0139 (CI -0.048 to +0.076) -
faction-equal again; the trim cost is faction-symmetric.

Verdict: T1 rejected. Agreement does not hold within 0.01 of
base, so no seed expansion (trim rule). The observation history
is load-bearing for this checkpoint; T2/T3 continue in the chain
to complete the curve and are expected to be clean negatives of
increasing depth. Baseline gemma s2 at 25 rows at last check.

Signed: seat (a) decision-eval runner.

### Baseline Ollama OpenAI route, seed 2 complete; 3-seed headline (22:36 UTC)

Same conditions as seeds 0/1 (Ollama OpenAI route, thinking on,
per-item seed `2*100003+idx`). Wall 11,861.0 s, of which
10,117.7 s guard waiting; 55/300 items overlapped.

| seed | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| baseline s0 | 0.0390 | 0.9583 | 0.2333 | 0.2200 | 0.2600 | 7.031 s |
| baseline s1 | 0.0404 | 0.9239 | 0.2333 | 0.2100 | 0.2633 | 5.754 s |
| baseline s2 | 0.0404 | 0.9485 | 0.2567 | 0.2400 | 0.2767 | 5.688 s |
| **mean (pstdev)** | **0.0399 (0.0007)** | **0.9436 (0.0145)** | **0.2411 (0.0110)** | **0.2233 (0.0125)** | **0.2667 (0.0072)** | - |

Seed 2 replicates the collapse a third time: 223 zero-call
replies, parsed-only agreement 0.158 (s0 0.167, s1 0.173),
prompt-length gradient early 0.363 / mid 0.255 / late 0.165
parse, and late-phase agreement exactly 0.0 on all 103 items
(s0 also 0.0; s1 0.0078). Invalid calls 5/97. The 3-seed
headline for the Ollama thinking-on arm is agreement 0.0399
against the authors' 0.291 (bf16/H100, thinking off) and the
llama-server thinking-off s0 0.2529: a -0.251 total delta, of
which -0.038 is the quant/stack term measured on the ls arm and
the remainder is the thinking-on budget starvation (paired
-0.214 at s0). Seed spread is negligible (pstdev 0.0007) - the
collapse is a property of the route, not of sampling luck.

Faction, pooled 3 seeds (n=900): hackers 0.0341 (n=432) /
suits 0.0453 (n=468); diff -0.0112 (CI -0.035 to +0.012);
composition-adjusted residual -0.0065 (bootstrap CI -0.027 to
+0.014). Faction-specific eval effects beyond about +/-0.03 are
excluded at the collapsed level, consistent with every
thinking-off arm (residuals +0.015 base, -0.028 faoff diff,
+0.007 kvq8 diff, +0.014 T1). The decisive-test reading stands
on all arms: eval agreement is faction-equal; the in-game Suits
collapse is the price-blind ordering prior, and the LoRA
prescription is price-aware rows (plus workers:move rows),
not faction rebalancing. Workers references pooled: 0.000 in
both factions (84 rows).

The chain advances to the Ollama-native think:false arm next -
the decisive separator between "stack" and "thinking" on the
Ollama route. Pre-registered rule stands: expand the native arm
to seeds 1/2 if its s0 agreement differs from baseline s0
(0.0390) by more than 0.01. Process note: Thor door outage 10
at ~22:24-22:25Z (banner grab empty with the 2225 listener up,
4 connections; banner back within a minute; Thor up 4 days, no
reboot, rows intact). Trim T2 at 277/300 at last check.

Signed: seat (a) decision-eval runner.

### Trim T2 (history + economy detail off), seed 0 complete (23:40 UTC)

Conditions: llama-server q4_0 base config, items
`trim-t2.jsonl` sha256 `9283da48...` - T1 plus economy detail
removed (Recent events dropped, brass-node amounts dropped,
bases reduced; median user tokens 1,533 to 1,176, -23%; total
prompt -6%). Same states, seeds and scoring as base s0. Wall
10,995.5 s, of which 9,418.1 s guard waiting; 53/300 items
overlapped.

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| ls q4_0 base s0 (full obs) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| ls trim T1 s0 | 0.1506 | 0.9620 | 1.0000 | 0.9533 | 1.0000 | 5.711 s |
| ls trim T2 s0 | 0.1406 | 0.9577 | 1.0000 | 0.9400 | 1.0000 | 5.637 s |

Paired per-item: T2-base -0.1123 (SE 0.0256; CI -0.162 to
-0.062); T2-T1 incremental -0.0099 (SE 0.0192; CI -0.048 to
+0.028); identical intents 61/300 vs base, 79/300 vs T1.
Invalid calls 18/426 (bad_spot 9, unknown_unit 4, unknown_arg
3, off_map 1, bad_type 1). Zero-rate 0.797, unchanged from T1.

The trim curve is a cliff then a shelf: removing the notes
history costs -0.102; removing economy detail on top costs a
further -0.010, indistinguishable from zero at this n. The
incremental intent movers are train -0.111 (T1's over-ordering
gain partly reverses when node amounts vanish) against small
gains in research, wait and workers. Caveat: T2 nests T1, so
this arm prices economy detail only with history already gone;
it cannot say whether economy detail matters with history
present. By phase, late agreement keeps falling (0.091; T1
0.129, base 0.261). Two workers-reference items scored above
zero (idx 128 hackers, exact workers:move:home, 1.000; idx 278
suits, 0.333) against one in T1 and none in base - trimming
reroutes sampling into rare workers:move emissions; at n=28
this is a curiosity, not a repair of the workers blindness
(26/28 still zero).

Latency: paired ratio 1.434 vs base (n=191) is era, not trim.
T2 saves 357 user tokens median, worth ~18 ms/item at seat
(b)'s resident-regime price - negligible against -0.112.
Faction split: hackers 0.1337 / suits 0.1470, diff -0.0133 (CI
-0.081 to +0.054), residual -0.0197 (CI -0.082 to +0.046) -
faction-equal again.

Verdict: T2 rejected; no seed expansion. The observation
history is the load-bearing component; economy detail is
nearly free to drop once history is gone, which does not make
either trim viable. T3 (spatial detail off) runs next to close
the curve. Process note: Thor door outage 11 at ~23:28-23:31Z
(2225 listener down, autossh restored; one further closed
connection ~23:37Z; Thor up 4 days, rows intact - both runners
burst through the flap). Native think:false arm at 49/300 and
rising fast at last check; its item-0 row already verifies the
mechanism (thinking_chars 0, eval_count 48, prompt 5,824 tok -
matching the llama-server counts, not the OpenAI-route 5,826).

Signed: seat (a) decision-eval runner.

### Ollama-native think:false arm, seed 0 complete (23:50 UTC)

Conditions: Ollama native API (`/api/chat`, think:false,
num_predict 384), model `neon-brass-gemma` q4_0, items
`eval_v2.jsonl` sha256 `ff26cdee...`, temperature 0.7, per-item
seed `0*100003+idx` - identical items, seeds and scoring to the
baseline and ls-base s0 arms; only the serving route and the
thinking flag differ from baseline s0. Wall 4,431.5 s, of which
3,763.2 s guard waiting; 15/300 items overlapped (the run
landed mostly in a match-free burst window).

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| authors bf16/H100 (3 seeds) | 0.291 | 0.990 | 1.000 | - | - | - |
| Ollama OpenAI s0 (thinking on) | 0.0390 | 0.9583 | 0.2333 | 0.2200 | 0.2600 | 7.031 s |
| Ollama native s0 (think:false) | 0.2449 | 0.9599 | 0.9967 | 0.9567 | 1.0000 | 2.116 s |
| ls q4_0 base s0 (thinking off) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |

Paired per-item: native vs baseline (thinking on) +0.2060 (SE
0.0224; CI +0.162 to +0.250), identical intents 19/300; native
vs ls-base (thinking off) -0.0080 (SE 0.0130; CI -0.033 to
+0.017), identical intents 194/300, identical replies 0/300.
Thinking therefore accounts for +0.206 of the +0.214
ls-vs-baseline gap (~96%); the residual stack term (Ollama Go
renderer/parser vs llama-server Jinja) is -0.008 and
indistinguishable from zero at s0. The routes are not
generation-identical: native prompt_eval_count median 6,350
tokens against ~5,900 for the Jinja rendering (item 0 matched
at 5,824 on both, so the gap is item-dependent tool rendering),
which reroutes sampling on about a third of items without
moving agreement. Usage confirms the mechanism directly:
thinking_chars 0 on all 300 rows; eval_count median 49, p95
125, max 173, none at the 384 cap - the budget starvation is
gone. The single unparsed row (idx 41) is a PLAN-only reply at
46 eval tokens, a choice not a truncation. Invalid calls
14/349 (bad_spot 7, unknown_arg 4, site_busy 1, unknown_unit 1,
bad_type 1). Phase profile is flat again (early 0.220 / mid
0.270 / late 0.241; the thinking-on late-phase zero is gone).
Intent profile tracks ls-base (wait 0.500, build 0.400, army
0.391; workers 0.000 - the blindness is in the checkpoint, not
the stack). Latency: paired ratio 0.629 vs ls-base (n=220) is
era-confounded (this arm ran in a match-free window; ls s0 did
not); seat (b) owns clean latency pricing. The native
eval_count median 49 matches the league trace median
completion of 49 tokens.

Faction split: hackers 0.2611 / suits 0.2299, diff +0.0312 (CI
-0.056 to +0.118), residual +0.0303 (CI -0.046 to +0.103) -
includes zero, consistent with every other arm.

Verdict: on the Ollama stack, think:false recovers the
checkpoint to within noise of llama-server (0.2449 vs 0.2529).
The OpenAI route's failure was the renderer's thinking default
consuming the token budget, not Ollama serving per se. The
pre-registered expansion rule fires (delta vs baseline s0
+0.206 > 0.01): native seeds 1/2 are queued behind the battery
marker (`run-native-seeds.sh`, watcher PID 263234 at launch)
to put a 3-seed headline on the recovered arm. For league
serving, this arm plus the ls arm bracket the choice: either
stack with thinking off serves the checkpoint at ~0.25 eval
agreement; the remaining -0.038 vs the authors' 0.291 is the
quantization term, priced by the quant ladder next in the
variants chain.

Signed: seat (a) decision-eval runner.

### Trim T3 (spatial detail off); trim curve closed (23:52 UTC)

Conditions: llama-server q4_0 base config, items
`trim-t3.jsonl` sha256 `4645d73a...` - T2 plus spatial detail
removed (Expansion sites, mast coordinates, enemy-building
coordinates, node coordinates, unit centroids; median user
tokens 1,533 to 795, -48%; total prompt -13%). Same states,
seeds and scoring. The run landed entirely in a match-free
window: wall 663.7 s, guard waiting 4.7 s, 0/300 overlapped -
the cleanest llama-server latency read of the programme
(median 2.104 s, mean 2.178, p95 3.300), still an uncontended-
window figure rather than a serving constant.

| arm | agreement | valid | parse | clean | plan | lat med (non-ovl) |
|---|---|---|---|---|---|---|
| ls q4_0 base s0 (full obs) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |
| ls trim T1 s0 | 0.1506 | 0.9620 | 1.0000 | 0.9533 | 1.0000 | 5.711 s |
| ls trim T2 s0 | 0.1406 | 0.9577 | 1.0000 | 0.9400 | 1.0000 | 5.637 s |
| ls trim T3 s0 | 0.1367 | 0.9161 | 1.0000 | 0.8900 | 1.0000 | 2.104 s |

Paired per-item: T3-base -0.1162 (SE 0.0242; CI -0.164 to
-0.069); T3-T2 incremental -0.0039 (SE 0.0209; CI -0.045 to
+0.037); identical intents 55/300 vs base. Zero-rate 0.817.
The incremental agreement cost of spatial removal is nil, but
validity pays: invalid calls 35/417 (unknown_arg 9, off_map 8,
bad_spot 7, unknown_unit 7, cannot_train_here 3,
unknown_target 1) against T2's 18/426 - off_map is new at T3,
the signature of a model guessing coordinates it can no longer
see (callable ids and build spots survive the trim by design;
the model still emits coordinate arguments from memory of the
format). Intent movers T3-T2: army -0.100 (spatial detail
feeds army positioning), train -0.046, wait +0.083. One
workers item scored 1.000 (idx 76, suits, exact
workers:move:home); 27/28 still zero. Faction split: hackers
0.1509 / suits 0.1237, diff +0.0271 (CI -0.042 to +0.096),
residual +0.0217 (CI -0.041 to +0.085) - faction-equal again.

Trim-curve verdict (seed 0, llama-server q4_0 thinking-off):
base 0.2529, T1 0.1506, T2 0.1406, T3 0.1367. The curve is a
cliff at the notes history (-0.102) and a shelf thereafter
(-0.010, -0.004, both inside noise). Observation trimming is
rejected at every level for this checkpoint: the history block
is load-bearing state, and the deepest trim additionally taxes
validity (-0.054 vs base). The latency case never closes the
gap: T3 saves 738 user tokens median, worth ~37 ms/item at
seat (b)'s resident-regime price (~400 ms cold) against
-0.116 agreement. No trim level holds agreement within 0.01 of
base, so no seed expansions (trim rule). A history-preserving
trim (economy/spatial detail off, notes kept) is the one
untested cell the nesting leaves open; it is not queued - the
shelf increments suggest its ceiling is bounded by the
economy+spatial terms measured here (~-0.014 combined, inside
noise), and the programme's remaining budget is better spent
on the quant ladder and 3-seed headlines. Recorded as a
bounded open cell, not a deficit. The variants chain moves to
the quant ladder (f16 first); the baseline chain is on llama
s0.

Signed: seat (a) decision-eval runner.

### Context arm llama3.2:3b, seed 0 complete (00:05 UTC)

Conditions: Ollama OpenAI route, model `llama3.2:3b`, items
`eval_v2.jsonl` sha256 `ff26cdee...`, temperature 0.7,
max_tokens 384, per-item seed `0*100003+idx` - the baseline
battery's context conditions. Wall 894.3 s, guard waiting
3.0 s, 0/300 overlapped (match-free window).

| arm | agreement | valid | parse | clean | plan | lat med |
|---|---|---|---|---|---|---|
| authors base gemma-4-E2B-it (bf16/HF) | 0.080 | 0.682 | 0.743 | - | - | - |
| llama3.2:3b s0 (Ollama OpenAI) | 0.0033 | 0.0456 | 0.9800 | 0.0500 | 0.0000 | 2.639 s |
| neon-brass-gemma ls s0 (SFT, thinking off) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |

The failure mode is type discipline, not emission or choice.
Parse is 0.980 (294/300 replies carry calls; 283 replies emit
exactly one call) and the tool distribution is sane (move 105,
gather 109, wait 63, use_ability 25), but only 15/329 calls
are valid. Errors: bad_type 294 (bad_type:units, bad_type:ticks
dominant), missing 13, unknown_tool 3, unknown_arg 2. Primary
examples: units emitted as the string "[146, 152, ...]" or as
a list of strings ["82", "85", ...]; coordinates as strings
("56"); wait ticks of 1800 and 36000. Agreement counts valid
calls only, so the headline 0.0033 prices unusable calls, not
wrong choices - the one fully valid early item (idx 0, wait)
scores 1.000. Plan rate 0.000: the PLAN-line convention is
SFT-taught and absent here. Faction split is degenerate at
this floor (hackers 0.0000, suits 0.0064; residual -0.0056, CI
-0.019 to +0.000) and carries no signal beyond the floor
itself.

Reading: a non-SFT 3B on a generic renderer produces
near-zero scorer-valid decisions on this tool schema, a
different failure from both Gemma arms (thinking-on: emission
starved; thinking-off: valid calls, imperfect choices). The
authors' base-model reference (valid 0.682 on their HF route)
shows the gap is partly route/renderer, not purely model
class. Caveat for cross-reads: this scorer is the authors'
strict validator; the league's game-side parser may coerce
some types the scorer rejects, so eval validity here is a
floor on, not a measure of, in-game acceptance (the
coordinator's rejection-taxonomy comparison owns that bridge).
Seeds 1/2 follow in the chain; the 3-seed headline lands with
s2. Trim T3 and the native arm completed in the same window
(sections above); f16 is at 260/300.

Signed: seat (a) decision-eval runner.

### Quant ladder top rung f16, seed 0 complete (00:07 UTC)

Conditions: llama-server serving the strict-conversion f16
GGUF (9.27 GB, from the sha256-verified bf16 shards), ctx8192,
flash-attn on, KV f16, thinking off; items `eval_v2.jsonl`,
temperature 0.7, max_tokens 384, per-item seed `0*100003+idx`
- identical to the q4_0 base s0 arm except weight precision.
Wall 945.2 s, guard waiting 4.1 s, 0/300 overlapped.

| arm | agreement | valid | parse | clean | plan | lat med |
|---|---|---|---|---|---|---|
| authors bf16/H100 (3 seeds) | 0.291 | 0.990 | 1.000 | - | - | - |
| ls f16 s0 (Thor) | 0.2873 | 0.9858 | 1.0000 | 0.9800 | 1.0000 | 2.739 s |
| ls q4_0 base s0 (Thor) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |

Paired per-item f16 vs q4_0: agreement delta +0.0344 (SE
0.0244; CI -0.013 to +0.082); identical intents 104/300,
identical replies 58/300 - quantization reroutes sampling on
most items, so the paired interval is wide. Invalid calls
6/423 (bad_spot 4, unknown_target 1, unknown_unit 1) vs q4_0's
11/365. Intent deltas: research +0.125, train +0.106, gather
+0.070, workers +0.068, build +0.056; wait -0.056, set_rally
-0.043. Three workers items score above zero (idx 128 hackers
exact 1.000 - the same item T2 hit - idx 121 0.400, idx 255
0.500): at full precision the checkpoint does emit
workers:move occasionally; the q4_0 blindness (0/28) is partly
a quantization-suppressed tail behaviour, though 25/28 still
score zero at f16.

Reading: f16 on Thor llama-server lands 0.004 under the
authors' bf16 headline (0.2873 vs 0.291, single seed against
their 3-seed mean) with valid 0.9858 vs their 0.990. The
-0.038 q4_0 delta to the authors is therefore priced as
quantization loss, not serving-stack loss: same stack at f16
recovers it within noise. The paired CI (-0.013 to +0.082)
does not yet exclude a zero quantization effect at s0; the
3-seed quant completion (queued, `run-quant-seeds.sh`)
settles it. Server timings in this uncontended window: decode
42.4 tok/s (23.5 ms/tok), prompt-eval tail 3,990 tok/s -
against seat (b)'s ~90 tok/s clean q4_0 decode, f16 costs
roughly 2.1x decode time and 2.8x the weight footprint
(9.27 GB vs 3.35 GB) for +0.034 agreement. Whether q8_0 or
q5_k_m buys most of that recovery at lower cost is the ladder
question the next three s0 runs answer. Faction split:
hackers 0.2867 / suits 0.2879, diff -0.0013 (CI -0.092 to
+0.089), residual -0.0079 (CI -0.086 to +0.069) - dead even at
full precision; the faction-equal reading now holds at every
precision and on every stack.

Signed: seat (a) decision-eval runner.

### Quant q8_0, seed 0 complete (00:21 UTC)

Conditions: llama-server serving the q8_0 GGUF (4.95 GB),
ctx8192, flash-attn on, KV f16, thinking off; identical items,
seeds and scoring to the f16 and q4_0 base s0 arms. Wall
813.5 s, guard waiting 4.3 s, 0/300 overlapped.

| arm | agreement | valid | parse | clean | plan | lat med |
|---|---|---|---|---|---|---|
| authors bf16/H100 (3 seeds) | 0.291 | 0.990 | 1.000 | - | - | - |
| ls f16 s0 | 0.2873 | 0.9858 | 1.0000 | 0.9800 | 1.0000 | 2.739 s |
| ls q8_0 s0 | 0.2972 | 0.9816 | 1.0000 | 0.9767 | 1.0000 | 2.445 s |
| ls q4_0 base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 3.584 s |

Paired per-item: q8_0-q4_0 +0.0443 (SE 0.0228; CI -0.000 to
+0.089), identical intents 106/300; q8_0-f16 +0.0098 (SE
0.0128; CI -0.015 to +0.035), identical intents 247/300.
q8_0 generations track f16 closely (247/300 identical intent
sets) and land a point estimate above the authors' 3-seed
bf16 mean - read as "full recovery within noise", not as
beating bf16. Invalid calls 8/434 (bad_spot 5, unknown_unit
3). Three workers items score above zero (idx 121 0.400 and
idx 255 0.500, both also hit at f16; idx 230 0.286) - the
workers:move tail behaviour present at f16 survives at q8_0
and is suppressed at q4_0 (0/28).

Server timings (uncontended windows, 300 tasks each): decode
median q8_0 61.3 tok/s (p10 60.5, p90 63.8) against f16 41.8
tok/s; prompt-eval tail median q8_0 3,579 tok/s against f16
4,959 tok/s. Completion lengths are precision-invariant with
thinking off (eval tokens median 55 at both f16 and q8_0; p95
142/150) - seat (b)'s thinkon completion-length flag does not
reproduce on thinking-off arms. Cross-read with seat (b):
q8_0 GPU footprint 2,634 MiB vs q4_0 1,652 MiB (+982 MiB);
their window left q8_0 speed unproven, these server timings
price it at 61 tok/s decode uncontended on the llama-server
stack. Faction split: hackers 0.2857 / suits 0.3077, diff
-0.0220 (CI -0.113 to +0.069), residual -0.0299 (CI -0.106 to
+0.045) - includes zero.

Interim ladder reading (s0): q4_0 0.2529, q8_0 0.2972, f16
0.2873. The quantization loss sits between q4_0 and q8_0;
q8_0 buys the full recovery at 53% of f16's footprint and
1.47x its decode speed. Whether q5_k_m or q4_k_m recovers
part of the delta at q4-class cost is the remaining ladder
question; 3-seed completion is queued for all four quants.
Llama s1 replicated its s0 floor exactly (0.0033, valid
0.055, bad_type 279); its headline lands with s2.

Signed: seat (a) decision-eval runner.

### Context arm llama3.2:3b, 3-seed headline (00:32 UTC)

Seeds 1 and 2 replicate seed 0 exactly (all match-free
windows, 0 overlapped items each):

| seed | agreement | valid | parse | clean | plan | bad_type | lat med |
|---|---|---|---|---|---|---|---|
| llama s0 | 0.0033 | 0.0456 | 0.9800 | 0.0500 | 0.0000 | 294 | 2.639 s |
| llama s1 | 0.0033 | 0.0550 | 0.9700 | 0.0567 | 0.0000 | 279 | 2.463 s |
| llama s2 | 0.0033 | 0.0457 | 0.9767 | 0.0467 | 0.0000 | 306 | 2.354 s |
| **mean (pstdev)** | **0.0033 (0.0000)** | **0.0488 (0.0044)** | **0.9756 (0.0042)** | **0.0511 (0.0042)** | **0.0000** | - | - |

Pooled faction (n=900): hackers 0.0000 (n=432, zero-rate
1.000) / suits 0.0064 (n=468) - the arm's entire agreement is
three suits wait items scoring 1.000, one per seed. The
context arm is closed: without SFT, llama3.2:3b on the Ollama
OpenAI route emits parseable calls (0.976) whose arguments
fail type validation ~95% of the time (879 bad_type errors
pooled), for a usable-decision rate of ~5%. Against the SFT
checkpoint's thinking-off arms (valid 0.96-0.99), the SFT is
worth ~+0.92 valid-call rate and ~+0.25 agreement on this
schema; against the authors' base-model HF reference (valid
0.682), part of the remaining gap is renderer/route. The
baseline chain moves to qwen3.5:9b seeds 0-2.

Signed: seat (a) decision-eval runner.

### Quant q5_k_m, seed 0 complete (00:45 UTC)

Conditions: llama-server serving the q5_k_m GGUF (3.62 GB),
ctx8192, flash-attn on, KV f16, thinking off; identical items,
seeds and scoring. Wall 1,427.0 s, guard waiting 4.9 s,
0/300 overlapped (item latencies include server-side queueing
against the concurrent qwen baseline runner through the
inference lock; median 2.558 s).

| arm | agreement | valid | parse | clean | plan | decode (server) |
|---|---|---|---|---|---|---|
| ls f16 s0 | 0.2873 | 0.9858 | 1.0000 | 0.9800 | 1.0000 | 41.8 tok/s |
| ls q8_0 s0 | 0.2972 | 0.9816 | 1.0000 | 0.9767 | 1.0000 | 61.3 tok/s |
| ls q5_k_m s0 | 0.2976 | 0.9714 | 1.0000 | 0.9567 | 1.0000 | 74.6 tok/s |
| ls q4_0 base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | - |

Paired per-item: q5_k_m-q4_0 +0.0447 (SE 0.0237; CI -0.002 to
+0.091), identical intents 110/300; q5_k_m-q8_0 +0.0005 (SE
0.0196; CI -0.038 to +0.039); q5_k_m-f16 +0.0103 (SE 0.0187;
CI -0.026 to +0.047). Invalid calls 13/454 (bad_spot 6,
unknown_unit 5, off_map 1, doctrine_taken 1). Five workers
items score above zero (0.1131, the strongest workers read of
any arm: idx 76 exact 1.000, idx 121/128 0.667, idx 255
0.500, idx 230 0.333 - the same reachable subset recurs across
f16/q8_0/q5_k_m; at q4_0 none of the 28 is reached). Eval
tokens median 62 (f16/q8_0: 55), p95 150 - completion lengths
stay in family. Faction split: hackers 0.2905 / suits 0.3042,
diff -0.0136 (CI -0.105 to +0.077), residual -0.0140 (CI
-0.094 to +0.066) - includes zero.

Ladder reading (s0): q5_k_m buys the full quantization
recovery at 3.62 GB and 74.6 tok/s decode - seat (b) prices
its GPU footprint at 1,908 MiB (+256 over q4_0) with
latency-neutral serving against q4_0 at matched gauge. On
seed-0 evidence q5_k_m dominates q8_0 (equal agreement,
smaller, faster) and f16 (equal agreement, 39% of the
footprint, 1.8x decode). The remaining ladder question is
q4_k_m: whether K-quant importance weighting at 4 bits
recovers what plain q4_0 loses, at q4-class cost. 3-seed
completion for all quants is queued; single-seed paired CIs
against q4_0 still touch zero (+0.045, CI -0.002 to +0.091),
so the recovery claim is point-estimate-strong and
interval-pending.

Signed: seat (a) decision-eval runner.

### Context arm qwen3.5:9b, seed 0 complete (05:10 UTC)

Conditions: Ollama OpenAI route, identical items, per-item
seeds and scoring to the baseline battery (temperature 0.7,
max_tokens 384). Wall 16,674.1 s, guard waiting 12,095.8 s,
45/300 overlapped; non-overlapped median latency 14.282 s
(mean 14.391 s, p95 15.799 s). The chain has moved to seed 1;
q4_k_m s0 is at 250/300 in parallel.

| arm | agreement | valid | parse | clean | plan | lat med |
|---|---|---|---|---|---|---|
| qwen3.5:9b s0 | 0.0000 | 1.0000 | 0.0067 | 0.0067 | 0.0300 | 14.282 s |

The valid rate is vacuous: only two calls were emitted in
300 replies, both valid `wait` calls (idx 120 and 234), and
neither matched its reference intent. 291 replies have empty
visible content; the nine non-empty replies all begin with a
PLAN line, several truncated mid-sentence (for example idx 11
ends "...Gather brass since only"), and only two reach a tool
call. Phase split is uniformly zero: early parse 0.011
(n=91), mid 0.000 (n=106), late 0.010 (n=103); plan rates
0.033 / 0.038 / 0.019. Faction split is exactly zero on both
sides (hackers n=144, suits n=156; parse 0.0069 / 0.0064),
so this arm carries no faction information beyond confirming
a route-level emission failure.

Reading: this is the gemma thinking-on signature in stronger
form, not the llama type-discipline failure. Qwen is
thinking-capable and the OpenAI route carries no think:false
control, so the 384-token budget is consumed before visible
output on 291/300 items; where visible text appears it is a
truncated PLAN with no following call. Median latency
14.3 s/item - roughly 2x the gemma thinking-on baseline and
5-7x the thinking-off arms - is consistent with full-budget
generation on nearly every item. As configured on this route
the arm is unusable for decision-making (agreement exactly
0.0000); the number prices the route/budget combination, not
the model's ceiling. Seeds 1-2 continue under identical
conditions for the context table; a think:false qwen arm is
not in the programme and would be a coordinator call.

Signed: seat (a) decision-eval runner.

### Quant q4_k_m, seed 0 complete; ladder closed at s0 (06:32 UTC)

Conditions: llama-server serving the q4_k_m GGUF (3.42 GB),
ctx8192, flash-attn on, KV f16, thinking off; identical items,
seeds and scoring. Wall 20,844.0 s, guard waiting 16,623.0 s,
65/300 overlapped. Item latency (non-overlapped median
14.251 s) is not comparable with the other quant arms: the
concurrent qwen baseline runner holds the inference lock
~14 s per item, so q4_k_m items queue behind it. Server-side
decode is the clean measure: median 79.6 tok/s (p10 43.2
under contention, p90 80.8), eval tokens median 55, p95 158,
max 222 - completion lengths in family with f16/q8_0/q5_k_m,
so seat (b)'s thinkon completion-length flag does not
reproduce thinking-off at q4_k_m either.

| arm | agreement | valid | parse | clean | plan | decode (server) |
|---|---|---|---|---|---|---|
| ls f16 s0 | 0.2873 | 0.9858 | 1.0000 | 0.9800 | 1.0000 | 41.8 tok/s |
| ls q8_0 s0 | 0.2972 | 0.9816 | 1.0000 | 0.9767 | 1.0000 | 61.3 tok/s |
| ls q5_k_m s0 | 0.2976 | 0.9714 | 1.0000 | 0.9567 | 1.0000 | 74.6 tok/s |
| ls q4_0 base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | - |
| ls q4_k_m s0 | 0.2317 | 0.9886 | 1.0000 | 0.9833 | 1.0000 | 79.6 tok/s |

Paired per-item: q4_k_m-q4_0 -0.0212 (SE 0.0230; CI -0.066
to +0.024), identical intents 97/300; q4_k_m-q5_k_m -0.0659
(SE 0.0209; CI -0.107 to -0.025); q4_k_m-q8_0 -0.0655 (CI
-0.108 to -0.023); q4_k_m-f16 -0.0556 (CI -0.097 to -0.014).
Invalid calls only 5/437 (bad_spot 4, unknown_arg 1) - the
cleanest validity of any quant arm, paired with the worst
agreement. Intent profile vs q4_0: train +0.098 and workers
+0.036 (two rows above zero: idx 121 at 0.667, idx 230 at
0.333 - both in the reachable subset seen at higher
precision), against army -0.106, ability -0.072, research
-0.070, set_rally -0.054, build -0.046. Faction split:
hackers 0.2457 / suits 0.2188, diff +0.0269 (CI -0.059 to
+0.112), residual +0.0145 (CI -0.062 to +0.089) - includes
zero, as on every completed arm.

Ladder verdict (s0): K-quant importance weighting at 4 bits
does not recover the q4_0 quantization loss - on point
estimate it deepens it (-0.021 vs q4_0, CI includes zero;
-0.066 vs q5_k_m, CI excludes zero). The recovery threshold
sits between 4 and 5 bits for this checkpoint: q5_k_m is the
cheapest arm at full recovery (0.2976, 3.62 GB, 74.6 tok/s),
and q4_k_m's validity edge (0.9886) does not compensate for
agreement 0.066 below it. q4_k_m is rejected as a serving
candidate on s0 evidence; its s1/s2 still run in the queued
quant completion for the 3-seed table.

Process defect found at variants-chain completion (owned):
run-ls-base-seeds.sh and run-faoff-seeds.sh were 0-byte files
(the stdin-write race recorded earlier), so neither watcher
ever ran and the progression/quant-seeds gates behind their
markers would have waited forever. Both scripts were
recreated with the identical server-managed invocation as
the s0 arms and launched 06:37Z (PIDs 513447/513448);
base s1 is now running, faoff waits on BASE-SEEDS-DONE.
VARIANTS-CHAIN-DONE was written 06:32Z. No rows were lost;
the cost is sequencing delay only, since the variants chain
itself serialised port 18080 until now.

Signed: seat (a) decision-eval runner.

### Context arm qwen3.5:9b, seed 1 complete (15:40 UTC)

Identical conditions to seed 0. Wall 37,839.8 s, guard
waiting 32,819.9 s, 93/300 overlapped; non-overlapped median
latency 14.167 s.

| seed | agreement | valid | parse | clean | plan | empty content |
|---|---|---|---|---|---|---|
| qwen s0 | 0.0000 | 1.0000 | 0.0067 | 0.0067 | 0.0300 | 291/300 |
| qwen s1 | 0.0036 | 1.0000 | 0.0167 | 0.0167 | 0.0300 | 291/300 |

Seed 1 replicates the emission failure exactly: 291 empty
replies, nine PLAN lines, five emitted calls (all valid),
two scoring rows (idx 196 gather 0.400, idx 221
build:barracks 0.667). The valid rate remains vacuous. The
chain moves to seed 2, after which the baseline battery
marker releases the native think:false seeds; ls-base s1 is
in flight in parallel.

Signed: seat (a) decision-eval runner.

### ls q4_0 base, seed 1 complete (18:25 UTC)

Identical llama-server arm to seed 0 (ctx8192, flash-attn on,
KV f16, thinking off), run by the recreated base-seeds
watcher. Wall 42,380.1 s, guard waiting 38,192.3 s, 102/300
overlapped; item latency median 14.233 s non-overlapped is
lock-queueing behind the concurrent qwen runner, not serving
speed.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| ls-base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 |
| ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 |

Seed spread is material: s1 lands 0.037 below s0 at
near-identical validity (invalid 12 calls: bad_spot 6,
unknown_unit 2, unknown_arg/tech_done/not_a_worker/
unparsable 1 each; the single unparsed reply is the
unparsable call). Single-seed arm comparisons therefore
carry ~0.02-0.04 seed noise on top of item noise, which is
why the paired same-seed deltas remain the screening
statistic and 3-seed means the headline. Faction split:
hackers 0.2488 / suits 0.1857, diff +0.0632 (CI -0.021 to
+0.148), residual +0.0609 (CI -0.012 to +0.127) - the
largest residual of any arm so far, still including zero;
the pooled 3-seed read at s2 is the decisive one. Workers:
hackers 0.133 (n=5), suits 0.000 (n=23). Base s2 is running;
qwen s2 at 68/300 in parallel.

Signed: seat (a) decision-eval runner.

### ls q4_0 base 3-seed headline; baseline battery complete (03:40 UTC)

Base seed 2 (identical llama-server arm; wall 33,350.2 s,
waiting 30,043.7 s, 78 overlapped) completes the q4_0 base
arm. The baseline battery chain also completed: qwen s2
finished 03:38Z and the chain wrote
DECISION-EVAL-BATTERY-DONE (releasing the drills gate and
the native think:false seed watcher) and
POST-ROUND2-CHAIN-DONE. BASE-SEEDS-DONE followed at 03:40Z,
releasing faoff s1; native s1 and faoff s1 are now running
in parallel.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| ls-base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 |
| ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 |
| ls-base s2 | 0.2284 | 0.9577 | 1.0000 | 0.9567 | 1.0000 |
| **mean (pstdev)** | **0.2324 (0.0153)** | **0.9649 (0.0052)** | **0.9989 (0.0016)** | **0.9611 (0.0031)** | **1.0000** |
| authors bf16/H100 | 0.291 | 0.990 | 1.000 | - | - |

Against the authors' headline the q4_0 llama-server arm
sits -0.059 agreement (3-seed mean), -0.025 valid, -0.001
parse. The s0-only delta recorded earlier (-0.038) was
flattered by seed noise; the ladder s0 point estimates
(f16 0.2873, q8_0 0.2972, q5_k_m 0.2976) must likewise be
read against a base mean of 0.2324, not s0's 0.2529, until
their own s1/s2 land. Invalid calls pooled: bad_spot 20,
unknown_arg 7, unknown_unit 6, and five singletons.

Pooled faction (n=900): hackers 0.2509 (n=432) / suits
0.2155 (n=468), diff +0.0354 (CI -0.015 to +0.085),
composition residual +0.0325 (bootstrap CI -0.010 to
+0.076). This is the tightest faction read on a
thinking-off arm and it still includes zero, while
excluding residuals beyond about +0.08. Intent detail:
train hackers 0.291 vs suits 0.067 and workers hackers
0.089 vs suits 0.000 (69 suits workers rows, none scored)
are the largest faction asymmetries; wait and set_rally
run the other way. The decisive-test reading is unchanged:
no faction-wide agreement deficit of the size that would
explain in-game Suits collapse; the price-blind ordering
prior remains the supported candidate, with workers:move
and suits train as the specific blind spots for LoRA rows.

### Context arm qwen3.5:9b, 3-seed headline (03:38 UTC)

| seed | agreement | valid | parse | clean | plan | empty |
|---|---|---|---|---|---|---|
| qwen s0 | 0.0000 | 1.0000 | 0.0067 | 0.0067 | 0.0300 | 291 |
| qwen s1 | 0.0036 | 1.0000 | 0.0167 | 0.0167 | 0.0300 | 291 |
| qwen s2 | 0.0056 | 1.0000 | 0.0100 | 0.0100 | 0.0300 | 290 |
| **mean (pstdev)** | **0.0031 (0.0023)** | **1.0000** | **0.0111 (0.0042)** | **0.0111** | **0.0300** | - |

Ten calls emitted in 900 replies, all valid; pooled faction
hackers 0.0063 / suits 0.0000. Context arm closed: on the
Ollama OpenAI route at max_tokens 384, qwen3.5:9b is
budget-starved by thinking on ~97% of items and unusable
for decisions as configured. The baseline battery (gemma
thinking-on 0.0399, llama 0.0033, qwen 0.0031, all 3-seed)
is complete.

Signed: seat (a) decision-eval runner.

### Ollama-native think:false, seed 1 complete (04:30 UTC)

Identical native-API arm to seed 0, released by the battery
marker. Match-free window: wall 2,946.5 s, waiting 3.6 s,
0 overlapped (item latency median 12.486 s includes
lock-queueing against the concurrent faoff runner).

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| native s0 | 0.2449 | 0.9599 | 0.9967 | 0.9567 | 1.0000 |
| native s1 | 0.2397 | 0.9780 | 0.9900 | 0.9633 | 1.0000 |
| ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 |

Paired native-base same-seed: s0 -0.0080 (CI -0.033 to
+0.017), s1 +0.0237 (SE 0.0154; CI -0.007 to +0.054),
identical intents 192/300. Two-seed mean paired delta
+0.008, both CIs including zero: the Ollama-native
think:false route and llama-server remain indistinguishable
on agreement, confirming thinking - not stack - as the
whole route effect. Faction: hackers 0.2502 / suits 0.2299,
diff +0.0203 (CI -0.068 to +0.109), residual +0.0236 (CI
-0.049 to +0.093). Invalid 8 calls (bad_spot 5,
unknown_arg 2, tech_done 1); three unparsed replies.
Native s2 running; faoff s1 at 281/300.

Signed: seat (a) decision-eval runner.

### Flash-attn off, seed 1 complete (04:36 UTC)

Identical fa-off arm to seed 0. Match-free window: wall
3,126.5 s, waiting 5.6 s, 0 overlapped.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| faoff s0 | 0.2375 | 0.9485 | 1.0000 | 0.9367 | 1.0000 |
| faoff s1 | 0.2420 | 0.9471 | 1.0000 | 0.9433 | 1.0000 |
| ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 |

Paired faoff-base same-seed: s0 -0.0154 (CI -0.044 to
+0.013), s1 +0.0260 (SE 0.0146; CI -0.003 to +0.055),
identical intents 187/300. The s0 delta that triggered seed
expansion does not replicate in sign; two-seed paired mean
+0.005. Flash-attn off is agreement-neutral within noise
and remains rejected on prefill cost alone (seat (b):
+47% resident-regime prefill; server timings ~5x). Validity
is consistently a little worse fa-off (0.947-0.949 vs base
0.958-0.970; s1 invalid 19, bad_spot 12). Faction: hackers
0.2486 / suits 0.2359, diff +0.0127 (CI -0.076 to +0.102),
residual -0.0046 (CI -0.085 to +0.069). Faoff s2 and native
s2 running in the match-free window.

Signed: seat (a) decision-eval runner.

### Ollama-native think:false 3-seed headline (06:16 UTC)

Seed 2 completes the arm (wall 6,489.7 s, waiting
4,828.2 s, 12 overlapped); NATIVE-SEEDS-DONE written.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| native s0 | 0.2449 | 0.9599 | 0.9967 | 0.9567 | 1.0000 |
| native s1 | 0.2397 | 0.9780 | 0.9900 | 0.9633 | 1.0000 |
| native s2 | 0.2327 | 0.9724 | 0.9833 | 0.9500 | 1.0000 |
| **mean (pstdev)** | **0.2391 (0.0050)** | **0.9701 (0.0076)** | **0.9900 (0.0055)** | **0.9567 (0.0054)** | **1.0000** |
| ls-base mean | 0.2324 (0.0153) | 0.9649 | 0.9989 | 0.9611 | 1.0000 |

Paired native-base pooled over 900 same-seed items:
+0.0066 (SE 0.0086; CI -0.010 to +0.023). Per-seed paired
deltas -0.008 / +0.024 / +0.004. The two thinking-off
stacks are indistinguishable; the residual stack term is
bounded within about +-0.02 and consistent with zero.
Against the thinking-on baseline mean 0.0399, think:false
on Ollama recovers +0.199 agreement - the thinking
mechanism priced at 3 seeds. Pooled faction (n=900):
hackers 0.2438 / suits 0.2348, diff +0.0090 (CI -0.041 to
+0.059), residual +0.0103 (CI -0.033 to +0.052) - the
tightest faction residual of any arm, centred near zero.
Workers pooled: hackers 0.044 (n=15), suits 0.006 (n=69).
Faoff s2 at 266/300.

Signed: seat (a) decision-eval runner.

### Flash-attn off 3-seed headline (06:57 UTC)

Seed 2 completes the arm (wall 8,676.1 s, waiting
7,159.6 s, 18 overlapped); FAOFF-SEEDS-DONE written,
releasing the progression chain (v2d s0 running).

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| faoff s0 | 0.2375 | 0.9485 | 1.0000 | 0.9367 | 1.0000 |
| faoff s1 | 0.2420 | 0.9471 | 1.0000 | 0.9433 | 1.0000 |
| faoff s2 | 0.2294 | 0.9536 | 1.0000 | 0.9500 | 1.0000 |
| **mean (pstdev)** | **0.2363 (0.0052)** | **0.9497 (0.0028)** | **1.0000** | **0.9433 (0.0054)** | **1.0000** |
| ls-base mean | 0.2324 (0.0153) | 0.9649 | 0.9989 | 0.9611 | 1.0000 |

Paired faoff-base pooled over 900 same-seed items:
+0.0039 (SE 0.0087; CI -0.013 to +0.021). Flash-attn off is
agreement-neutral; the expansion trigger was seed noise.
The consistent cost is validity: 0.9497 vs 0.9649 mean
(bad_spot 35 pooled vs base 20), plus the prefill penalty
priced by seat (b). Verdict stands: flash-attn on. Pooled
faction (n=900): hackers 0.2279 / suits 0.2441, diff
-0.0162 (CI -0.066 to +0.034), residual -0.0312 (CI -0.073
to +0.014) - sign opposite to base/native pooled residuals,
all including zero; workers 0.000 both factions (84 rows).

Signed: seat (a) decision-eval runner.

### SFT progression: v2d seed 0 complete (08:22 UTC)

Conditions: llama-server serving the v2d q4_0 GGUF from
downloads/wide-acquire/ (hash-verified by the wide lane;
coordinator-verified sha256 vs HF etag), ctx8192,
flash-attn on, KV f16, thinking off - identical arm to v2g
ls-base. Wall 4,892.6 s, waiting 4,465.2 s, 12 overlapped;
non-overlapped median latency 1.195 s (single runner, no
lock queueing).

| arm | agreement | valid | parse | clean | plan | calls |
|---|---|---|---|---|---|---|
| v2d s0 | 0.2032 | 0.9697 | 1.0000 | 0.9567 | 1.0000 | 462 |
| v2g ls-base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 365 |
| v2g ls-base mean | 0.2324 | 0.9649 | 0.9989 | 0.9611 | 1.0000 | - |

Paired v2d-v2g same-seed: -0.0497 (SE 0.0213; CI -0.091 to
-0.008), identical intents 99/300. Validity is identical;
the difference is choice, not state-tracking validity:
invalid 14 (bad_spot 5, unknown_target 3, unknown_unit 2,
unknown_arg 2, cannot_train_here 2) vs v2g s0 11. V2d
emits 27% more calls per reply (462 vs 365), which dilutes
intent F1. Intent deltas vs v2g s0: army -0.187, ability
-0.127, wait -0.111, build -0.039, research -0.035,
set_rally -0.027, against gather +0.049, workers +0.036
(idx 128 exact 1.000 - a workers:move emission v2g q4_0
never makes), train +0.014. Faction: hackers 0.2154 /
suits 0.1919, diff +0.0235 (CI -0.057 to +0.104), residual
+0.0214 (CI -0.055 to +0.094).

Reading: on identical conditions the DAgger rounds after
v2d bought real agreement (+0.050 paired, CI excludes
zero), concentrated in army/ability/wait choice, at equal
validity. The paired CI excludes zero, so v2d is not
"within noise of v2g" and does not expand to 3 seeds under
the coordinator rule. V2f s0 running (47/300).

Signed: seat (a) decision-eval runner.

### SFT progression: v2f seed 0 complete (10:14 UTC)

Identical llama-server arm to v2d/v2g (v2f-c360 q4_0 GGUF
from downloads/wide-acquire/). Wall 6,904.7 s, waiting
6,506.5 s, 18 overlapped; non-overlapped median latency
1.099 s. PROGRESSION-CHAIN-DONE written; the quant-seeds
watcher gates cleared and f16 s1 has started.

| arm | agreement | valid | parse | clean | plan | calls | invalid |
|---|---|---|---|---|---|---|---|
| v2d s0 | 0.2032 | 0.9697 | 1.0000 | 0.9567 | 1.0000 | 462 | 14 |
| v2f s0 | 0.2261 | 0.9793 | 1.0000 | 0.9767 | 1.0000 | 387 | 8 |
| v2g ls-base s0 | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 | 365 | 11 |
| v2g ls-base mean | 0.2324 | 0.9649 | 0.9989 | 0.9611 | 1.0000 | - | - |

Paired same-seed: v2f-v2g -0.0268 (SE 0.0193; CI -0.065 to
+0.011), identical intents 129/300; v2f-v2d +0.0229 (CI
-0.017 to +0.063). The progression is monotone in point
estimate (0.203 -> 0.226 -> 0.253 at s0) with the v2d->v2g
step significant paired and each single DAgger step inside
noise. Validity improves then holds (invalid 14 -> 8 ->
11); call volume normalises (462 -> 387 -> 365). Intent:
army recovers most (0.313 -> 0.447 -> 0.500), wait
0.389 -> 0.472 -> 0.500, ability 0.140 -> 0.195 -> 0.267;
build dips at v2f (0.287 -> 0.212 -> 0.326); workers
0.036 -> 0.000 -> 0.000 - the workers:move emission seen
at v2d is gone by v2f and never returns at q4_0. Faction:
hackers 0.2319 / suits 0.2207, diff +0.0112 (CI -0.074 to
+0.096), residual -0.0030 (CI -0.078 to +0.068).

Expansion decision: v2f is within noise of v2g (paired CI
includes zero), so under the coordinator rule it expands
to full 3 seeds. A watcher (run-v2f-seeds.sh) queues v2f
s1/s2 behind QUANT-SEEDS-DONE to serialise port-18080
server swaps. V2d does not expand (paired CI vs v2g
excluded zero). Answer to the progression question at s0:
DAgger rounds bought agreement (+0.050 v2d->v2g paired)
and call-volume discipline at equal-or-better validity -
choice improvement, not a state-tracking validity fix,
since invalid rates were already ~3% at v2d.

Signed: seat (a) decision-eval runner.

### Quant f16, seed 1 complete (11:55 UTC)

Identical f16 arm to seed 0. Wall 5,609.1 s, waiting
4,923.2 s, 12 overlapped; non-overlapped median latency
1.801 s.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| f16 s0 | 0.2873 | 0.9858 | 1.0000 | 0.9800 | 1.0000 |
| f16 s1 | 0.3049 | 0.9811 | 1.0000 | 0.9767 | 1.0000 |
| ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 |

Paired f16-q4_0 same-seed: s0 +0.0344 (CI -0.013 to
+0.082), s1 +0.0889 (SE 0.0226; CI +0.045 to +0.133),
identical intents 107/300. The quantization-recovery delta
is seed-variable but the s1 interval excludes zero by a
wide margin; two-seed paired mean +0.062. Invalid 8 calls
(bad_spot 6, unknown_unit 1, tech_done 1). Workers three
rows above zero (idx 128 0.667, 230 0.333, 255 0.333 - the
recurring reachable subset). Faction: hackers 0.3353 /
suits 0.2769, diff +0.0584 (CI -0.033 to +0.150), residual
+0.0463 (CI -0.036 to +0.124) - includes zero. F16 s2
starting; quant completion continues q8_0, q5_k_m, q4_k_m
seeds after it.

Signed: seat (a) decision-eval runner.

### Quant f16 3-seed headline (14:45 UTC)

Seed 2 completes the top ladder rung (wall 10,190.1 s,
waiting 9,485.4 s, 27 overlapped).

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| f16 s0 | 0.2873 | 0.9858 | 1.0000 | 0.9800 | 1.0000 |
| f16 s1 | 0.3049 | 0.9811 | 1.0000 | 0.9767 | 1.0000 |
| f16 s2 | 0.3277 | 0.9837 | 1.0000 | 0.9767 | 1.0000 |
| **mean (pstdev)** | **0.3066 (0.0165)** | **0.9835 (0.0019)** | **1.0000** | **0.9778** | **1.0000** |
| authors bf16/H100 | 0.291 | 0.990 | 1.000 | - | - |
| ls-base q4_0 mean | 0.2324 (0.0153) | 0.9649 | 0.9989 | 0.9611 | 1.0000 |

Paired f16-q4_0 pooled over 900 same-seed items: +0.0742
(SE 0.0130; CI +0.049 to +0.100); per-seed +0.034 / +0.089
/ +0.099. The quantization loss at q4_0 is now interval-
settled, and larger than the s0-only read suggested
because base s1/s2 landed below s0. F16 mean agreement
0.3066 sits +0.016 above the authors' bf16 headline 0.291
(seed pstdev 0.0165, so consistent with full recovery;
not evidence of beating bf16). Valid 0.9835 vs authors
0.990. Workers: 3/28, 3/28, 4/28 rows above zero across
seeds, always within the reachable subset
(idx 76/121/128/230/255). Pooled faction (n=900): hackers
0.3159 / suits 0.2981, diff +0.0178 (CI -0.035 to +0.071),
residual +0.0113 (CI -0.037 to +0.060) - includes zero at
full precision. Quant completion moves to q8_0 s1/s2.

Signed: seat (a) decision-eval runner.

### Quant q8_0, seed 1 complete (16:20 UTC)

Identical q8_0 arm to seed 0. Wall 5,165.6 s, waiting
4,652.3 s, 12 overlapped.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| q8_0 s0 | 0.2972 | 0.9816 | 1.0000 | 0.9767 | 1.0000 |
| q8_0 s1 | 0.2947 | 0.9880 | 1.0000 | 0.9833 | 1.0000 |
| f16 s1 | 0.3049 | 0.9811 | 1.0000 | 0.9767 | 1.0000 |

Paired q8_0-q4_0 s1 +0.0787 (CI +0.034 to +0.124);
q8_0-f16 s1 -0.0102 (SE 0.0112; CI -0.032 to +0.012),
identical intents 246/300 - generations continue to track
f16 closely. Invalid 5 calls. Workers 4/28 above zero
(idx 76/128/230/255). Faction: hackers 0.3145 / suits
0.2765, diff +0.0380 (CI -0.053 to +0.129), residual
+0.0353 (CI -0.041 to +0.114). Q8_0 s2 starting.

Signed: seat (a) decision-eval runner.

### Process defect: q8_0 s2 skipped by quant chain (found 17:50 UTC)

The quant-seeds chain logged "server start failed for
q8_0" at 16:20Z and moved on to q5_k_m s1: the
llama_server_ctl health wait (180 s) timed out while the
q8_0 model was still loading under match contention, and
the chain's run_quant returns without retry. No rows lost
(q8_0 s2 never started), but the 3-seed ladder would have
shipped with a hole. Fix queued: run-q8-retry.sh waits for
QUANT-SEEDS-DONE, then retries the identical q8_0 s2 arm
with up to six server-start attempts; the v2f seed watcher
was re-pointed to wait behind Q8-RETRY-DONE so port-18080
swaps stay serial. Q5_k_m s1 in flight at 109/300.

Signed: seat (a) decision-eval runner.

### Quant q5_k_m, seed 1 complete (18:31 UTC)

Identical q5_k_m arm to seed 0. Wall 7,642.3 s, waiting
7,143.9 s, 18 overlapped.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| q5_k_m s0 | 0.2976 | 0.9714 | 1.0000 | 0.9567 | 1.0000 |
| q5_k_m s1 | 0.2689 | 0.9748 | 1.0000 | 0.9700 | 1.0000 |
| f16 s1 | 0.3049 | 0.9811 | 1.0000 | 0.9767 | 1.0000 |
| q8_0 s1 | 0.2947 | 0.9880 | 1.0000 | 0.9833 | 1.0000 |

Paired q5_k_m-q4_0 s1 +0.0529 (CI +0.009 to +0.097);
q5_k_m-f16 s1 -0.0360 (CI -0.074 to +0.002); q5_k_m-q8_0
s1 -0.0258 (CI -0.061 to +0.009). Seed 1 is less kind to
q5_k_m than seed 0 (where it matched q8_0/f16): it
recovers most but perhaps not all of the quantization
loss, pending s2 and pooled intervals. Invalid 11 calls.
Workers 2/28 above zero (idx 128, 255). Faction: hackers
0.2848 / suits 0.2543, diff +0.0305 (CI -0.057 to +0.118),
residual +0.0282 (CI -0.055 to +0.105). Q5_k_m s2
starting.

Signed: seat (a) decision-eval runner.

### Quant q5_k_m 3-seed headline (19:17 UTC)

Seed 2 completes the arm (wall 2,687.9 s, waiting
2,230.2 s, 5 overlapped).

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| q5_k_m s0 | 0.2976 | 0.9714 | 1.0000 | 0.9567 | 1.0000 |
| q5_k_m s1 | 0.2689 | 0.9748 | 1.0000 | 0.9700 | 1.0000 |
| q5_k_m s2 | 0.2825 | 0.9759 | 1.0000 | 0.9633 | 1.0000 |
| **mean (pstdev)** | **0.2830 (0.0117)** | **0.9740 (0.0019)** | **1.0000** | **0.9633** | **1.0000** |
| f16 mean | 0.3066 (0.0165) | 0.9835 | 1.0000 | 0.9778 | 1.0000 |
| ls-base q4_0 mean | 0.2324 (0.0153) | 0.9649 | 0.9989 | 0.9611 | 1.0000 |

Paired pooled (900 same-seed items): q5_k_m-q4_0 +0.0506
(SE 0.0132; CI +0.025 to +0.076); q5_k_m-f16 -0.0236 (SE
0.0109; CI -0.045 to -0.002). Against q8_0 on the two
shared seeds (600 items, s2 pending retry): -0.0127 (CI
-0.039 to +0.013). Revised ladder reading: q5_k_m recovers
about two-thirds of the q4_0 quantization loss (+0.051 of
f16's +0.074), not all of it - the s0-only dominance claim
is superseded. It remains the cheapest near-recovery arm
(3.62 GB, 74.6 tok/s decode, seat (b) GPU 1,908 MiB), but
f16/q8_0 hold a real ~0.01-0.02 agreement edge. Workers:
5/28, 2/28, 4/28 above zero (idx 126 and 178 appear at s2,
outside the earlier reachable subset). Pooled faction
(n=900): hackers 0.2943 / suits 0.2725, diff +0.0218 (CI
-0.030 to +0.074), residual +0.0189 (CI -0.027 to +0.065)
- includes zero. Quant completion moves to q4_k_m s1
(140/300 already).

Signed: seat (a) decision-eval runner.

### Quant q4_k_m, seed 1 complete (19:22 UTC)

Identical q4_k_m arm to seed 0, entirely match-free
(wall 422.2 s, waiting 4.7 s, 0 overlapped).

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| q4_k_m s0 | 0.2317 | 0.9886 | 1.0000 | 0.9833 | 1.0000 |
| q4_k_m s1 | 0.2264 | 0.9690 | 1.0000 | 0.9567 | 1.0000 |
| ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 |

Paired q4_k_m-q4_0 s1 +0.0104 (CI -0.035 to +0.056);
q4_k_m-q5_k_m s1 -0.0425 (CI -0.081 to -0.004);
q4_k_m-f16 s1 -0.0785 (CI -0.119 to -0.038). Two-seed
paired q4_k_m-q4_0 mean -0.005: K-quant at 4 bits is
agreement-equivalent to plain q4_0, confirming the s0
rejection. Invalid 13 calls. Workers 2/28 above zero
(idx 74, 230). Faction: hackers 0.2343 / suits 0.2192,
diff +0.0150 (CI -0.067 to +0.097), residual -0.0007 (CI
-0.074 to +0.069). Q4_k_m s2 running (63/300), last quant
chain run; q8_0 s2 retry and v2f s1/s2 queue behind it.

Signed: seat (a) decision-eval runner.

### Quant q4_k_m 3-seed headline; quant chain done (19:28 UTC)

Seed 2 completes the arm (match-free, wall 415.2 s);
QUANT-SEEDS-DONE written and the q8_0 s2 retry watcher
fired immediately (154/300 at last check).

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| q4_k_m s0 | 0.2317 | 0.9886 | 1.0000 | 0.9833 | 1.0000 |
| q4_k_m s1 | 0.2264 | 0.9690 | 1.0000 | 0.9567 | 1.0000 |
| q4_k_m s2 | 0.2093 | 0.9833 | 1.0000 | 0.9767 | 1.0000 |
| **mean (pstdev)** | **0.2225 (0.0096)** | **0.9803 (0.0083)** | **1.0000** | **0.9722** | **1.0000** |
| ls-base q4_0 mean | 0.2324 (0.0153) | 0.9649 | 0.9989 | 0.9611 | 1.0000 |
| q5_k_m mean | 0.2830 (0.0117) | 0.9740 | 1.0000 | 0.9633 | 1.0000 |

Paired pooled (900): q4_k_m-q4_0 -0.0100 (SE 0.0134; CI
-0.036 to +0.016); q4_k_m-q5_k_m -0.0605 (CI -0.083 to
-0.038); q4_k_m-f16 -0.0842 (CI -0.108 to -0.060).
Verdict final: q4_k_m is q4_0-equivalent on agreement
(slightly better validity, 0.9803 vs 0.9649) and clearly
below q5_k_m; rejected as a serving candidate. The
recovery threshold between 4 and 5 bits is interval-
settled. Workers 2/28, 2/28, 1/28 above zero. Pooled
faction (n=900): hackers 0.2363 / suits 0.2097, diff
+0.0266 (CI -0.021 to +0.075), residual +0.0116 (CI
-0.031 to +0.052) - includes zero. Remaining runs: q8_0
s2 (retry), then v2f s1/s2.

Signed: seat (a) decision-eval runner.

### Quant q8_0 3-seed headline; ladder final (19:36 UTC)

Seed 2 landed via the retry watcher, match-free (wall
485.2 s, waiting 4.7 s, 0 overlapped); Q8-RETRY-DONE
written, v2f s1 released.

| seed | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| q8_0 s0 | 0.2972 | 0.9816 | 1.0000 | 0.9767 | 1.0000 |
| q8_0 s1 | 0.2947 | 0.9880 | 1.0000 | 0.9833 | 1.0000 |
| q8_0 s2 | 0.3418 | 0.9788 | 1.0000 | 0.9700 | 1.0000 |
| **mean (pstdev)** | **0.3112 (0.0216)** | **0.9828 (0.0039)** | **1.0000** | **0.9767** | **1.0000** |

Paired pooled (900): q8_0-q4_0 +0.0788 (CI +0.054 to
+0.104); q8_0-f16 +0.0046 (SE 0.0065; CI -0.008 to
+0.017); q8_0-q5_k_m +0.0282 (CI +0.007 to +0.049).
Q8_0 is f16-equivalent on agreement and validity at half
the footprint (4.95 GB vs 9.27 GB; decode 61.3 vs
41.8 tok/s s0 server timings; seat (b) GPU 2,634 MiB).
Workers 3/28, 4/28, 4/28 above zero. Pooled faction
(n=900): hackers 0.3146 / suits 0.3081, diff +0.0064 (CI
-0.047 to +0.060), residual +0.0023 (CI -0.046 to +0.049)
- centred on zero.

Final quant ladder (3-seed means, identical arm):
q4_k_m 0.2225, q4_0 0.2324, q5_k_m 0.2830, f16 0.3066,
q8_0 0.3112; authors bf16 0.291. The q4_0 quantization
loss is +0.074 to +0.079 paired pooled; q5_k_m recovers
about two-thirds (+0.051), q8_0 all of it. Serving
recommendation on eval evidence: q8_0 where memory allows
(f16-equivalent, 61 tok/s), q5_k_m where it does not
(-0.028 vs q8_0 paired, 3.62 GB, 74.6 tok/s); q4-class
quants rejected. Remaining runs: v2f s1/s2 only.

Signed: seat (a) decision-eval runner.

### SFT progression: v2f seed 1 complete (19:48 UTC)

Match-free (wall 362.5 s, waiting 4.6 s, 0 overlapped).

| seed | agreement | valid | parse | clean | plan | calls |
|---|---|---|---|---|---|---|
| v2f s0 | 0.2261 | 0.9793 | 1.0000 | 0.9767 | 1.0000 | 387 |
| v2f s1 | 0.2520 | 0.9756 | 1.0000 | 0.9733 | 1.0000 | 369 |
| v2g ls-base s1 | 0.2160 | 0.9671 | 0.9967 | 0.9633 | 1.0000 | - |

Paired v2f-v2g s1 +0.0360 (SE 0.0203; CI -0.004 to
+0.076), identical intents 142/300. Two-seed paired mean
+0.005: v2f and v2g remain indistinguishable, sign
flipping by seed. Invalid 9 calls; workers 0/28 above
zero again.

Faction flag: hackers 0.3100 / suits 0.1985, diff +0.1115
(CI +0.022 to +0.201), composition residual +0.1053
(bootstrap CI +0.028 to +0.176) - the first seed of any
arm whose faction residual interval excludes zero. This
is one seed of a non-final checkpoint; v2f s0 residual was
-0.0030, and every v2g arm pooled includes zero, so the
pooled v2f read at s2 decides whether this is seed noise
or a transient faction imbalance the final DAgger round
removed. V2f s2 running (234/300).

Signed: seat (a) decision-eval runner.

### SFT progression: v2f 3-seed headline (19:50 UTC)

Seed 2 match-free (wall 370.6 s); V2F-SEEDS-DONE. All
programme runs are now complete.

| arm | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| v2d s0 | 0.2032 | 0.9697 | 1.0000 | 0.9567 | 1.0000 |
| v2f mean (pstdev) | 0.2371 (0.0109) | 0.9781 | 1.0000 | 0.9744 | 1.0000 |
| v2g ls-base mean | 0.2324 (0.0153) | 0.9649 | 0.9989 | 0.9611 | 1.0000 |

Paired v2f-v2g pooled (900): +0.0046 (SE 0.0113; CI
-0.017 to +0.027). V2f and v2g are indistinguishable on
this eval; the measured progression gain is v2d->v2f/v2g
(+0.034/+0.029 mean), with the last DAgger round inside
noise. Workers 0/84 pooled at v2f. Pooled faction (n=900):
hackers 0.2680 / suits 0.2086, diff +0.0594 (CI +0.009 to
+0.109), residual +0.0465 (bootstrap CI +0.003 to +0.089)
- excludes zero, driven by seed 1. So the intermediate
checkpoint did carry a measurable faction asymmetry
(~+0.05 residual) that the final v2g arms do not show
(pooled residuals: base +0.033 CI -0.010..+0.076, native
+0.010 CI -0.033..+0.052, faoff -0.031, f16 +0.011,
q8_0 +0.002, q5_k_m +0.019, q4_k_m +0.012 - all including
zero). Whether v2g training removed it or it is a
multiple-comparisons artefact across many arms is for the
coordinator cross-check; either way it does not survive
into the shipped checkpoint at detectable size.

## Programme final table (seat a, 2026-12-23)

All arms: eval_v2.jsonl 300 items (sha256 ff26cdee...),
temperature 0.7, max_tokens 384, per-item seed
seed*100003+idx, authors' scoring unmodified, match guard
on every item. Means are 3-seed unless marked s0.

| arm | agreement | valid | parse | clean | plan |
|---|---|---|---|---|---|
| authors bf16/H100 | 0.291 | 0.990 | 1.000 | - | - |
| gemma Ollama OpenAI (thinking on) | 0.0399 | 0.9436 | 0.2411 | 0.2233 | 0.2667 |
| llama3.2:3b Ollama | 0.0033 | 0.0488 | 0.9756 | 0.0511 | 0.0000 |
| qwen3.5:9b Ollama | 0.0031 | 1.0000* | 0.0111 | 0.0111 | 0.0300 |
| gemma Ollama native think:false | 0.2391 | 0.9701 | 0.9900 | 0.9567 | 1.0000 |
| ls q4_0 base (ctx8192 fa-on) | 0.2324 | 0.9649 | 0.9989 | 0.9611 | 1.0000 |
| ls fa-off | 0.2363 | 0.9497 | 1.0000 | 0.9433 | 1.0000 |
| ls KV q8_0 (s0) | 0.2549 | 0.9491 | 1.0000 | 0.9433 | 1.0000 |
| ls ctx16384 (s0) | 0.2529 | 0.9699 | 1.0000 | 0.9633 | 1.0000 |
| trim T1 history-off (s0) | 0.1506 | 0.9620 | 1.0000 | 0.9533 | 1.0000 |
| trim T2 +economy-off (s0) | 0.1406 | 0.9577 | 1.0000 | 0.9400 | 1.0000 |
| trim T3 +spatial-off (s0) | 0.1367 | 0.9161 | 1.0000 | 0.8900 | 1.0000 |
| quant q4_k_m | 0.2225 | 0.9803 | 1.0000 | 0.9722 | 1.0000 |
| quant q5_k_m | 0.2830 | 0.9740 | 1.0000 | 0.9633 | 1.0000 |
| quant f16 | 0.3066 | 0.9835 | 1.0000 | 0.9778 | 1.0000 |
| quant q8_0 | 0.3112 | 0.9828 | 1.0000 | 0.9767 | 1.0000 |
| SFT v2d (s0) | 0.2032 | 0.9697 | 1.0000 | 0.9567 | 1.0000 |
| SFT v2f | 0.2371 | 0.9781 | 1.0000 | 0.9744 | 1.0000 |

*qwen valid is vacuous (10 calls in 900 replies).

Verdicts:
1. Thinking is the route effect. Ollama OpenAI route
   thinking-on collapses agreement to 0.0399 via 384-token
   budget starvation; native think:false recovers to
   0.2391, paired vs llama-server +0.007 (CI -0.010 to
   +0.023) - stack residual indistinguishable from zero.
2. Quantization is the checkpoint delta. Q4_0 sits -0.059
   under the authors' bf16 headline (3-seed); paired
   pooled recovery f16 +0.074 (CI +0.049..+0.100), q8_0
   +0.079 (CI +0.054..+0.104), q5_k_m +0.051 (CI
   +0.025..+0.076, ~two-thirds), q4_k_m -0.010 (CI
   -0.036..+0.016, q4_0-equivalent). Q8_0 is
   f16-equivalent (paired +0.005, CI -0.008..+0.017) at
   half the footprint; q5_k_m is the cheap near-recovery.
3. Serving variants: flash-attn off agreement-neutral
   (paired +0.004) but validity-worse and prefill-costly
   - rejected. KV q8_0 neutral (s0 paired +0.002), saves
   26-48 MiB (seat b). Context 16384 generation-identical
   to 8192 (300/300 replies) - adopt seat (b) config
   -c 16384 -np 1 --flash-attn on.
4. Observation trimming rejected at every level: cliff at
   notes history (-0.102 paired s0), shelf thereafter
   (T2 -0.010, T3 -0.004 incremental). History is
   load-bearing; token savings (~37 ms/item resident at
   T3) do not pay.
5. Faction decisive test: every v2g arm pooled residual
   includes zero (tightest native +0.010 CI -0.033..+0.052,
   q8_0 +0.002 CI -0.046..+0.049) while in-game Suits play
   collapses - supports seat (d) candidate (1) price-blind
   ordering prior over SFT faction imbalance. LoRA
   prescription: price-aware rows plus workers:move rows
   (0/84 suits workers at q4_0 pooled; reachable only at
   >=q5 precision, stable subset idx 76/121/128/230/255)
   and suits train rows (suits train agreement 0.04-0.20
   vs hackers 0.29-0.43 across arms). Caveat: v2f pooled
   residual +0.047 (CI +0.003..+0.089) excludes zero.
6. Progression: v2d 0.2032 (s0) -> v2f 0.2371 -> v2g
   0.2324; v2f-v2g paired +0.005 (CI -0.017..+0.027).
   DAgger bought agreement and call discipline at equal
   validity; last round inside noise on this eval.
7. Context floors: llama3.2:3b fails type discipline
   (valid 0.049, 879 bad_type pooled); qwen3.5:9b fails
   emission under thinking-on budget (parse 0.011). SFT
   worth ~+0.92 valid / +0.20-0.25 agreement on schema.

Deficits (owned, recorded in body): inherited battery
starvation and orphaned child at takeover; match-gap
yield dominated programme ETA (~1 item per handoff under
sibling match load; whole runs in 6-15 min match-free);
self-inflicted guard faults fixed in runner and
llama_server_ctl.sh; 0-byte base/faoff watcher scripts
found at variants completion and recreated; quant chain
skipped q8_0 s2 on server health timeout, recovered via
retry watcher; s0-only ladder dominance claim for q5_k_m
superseded by 3-seed intervals; history-preserving trim
cell untested (bounded by shelf increments ~-0.014).
Resident services untouched throughout; no competing
downloads run.

Signed: seat (a) decision-eval runner. Programme complete
2026-12-23T19:50Z.
