# Wave 6 design — cross-box series (ready to run, spend-gated)

Lane neon-brass-wide, booked Thor+ProArt 2026-12-24 11:57 UTC (agent-inbox
6f8474b, check-by 13:57). Matrix: docs/wide-experiments.md §8.
Machinery proof + install verdict: docs/wide/wide6-verdict.md.

## Question

Does the Thor league ordering survive a change of box and serving path?
ProArt seat (rendered client design; cloud API model per fleet plan) vs
scripted baselines (comparable to Wave 1) and head-to-head vs the best
Thor locals. Null: ordering is a Thor-serving artefact.

## Spend gate (hard, unchanged)

No API key has been obtained, invented, or spent on. The cloud block below
runs only when Casey (a) chooses the provider/model and key, and (b) gives
explicit go for paid matches (the harness --allow-paid rule; note the
online_cli profile path has no in-code paid gate, so the gate is
procedural: key presence + Casey go, both required).
Profile ready: proart/profiles/sonnet-showcase.md
(model remote:anthropic:claude-sonnet-5-5, api_key_env ANTHROPIC_API_KEY).

### Casey key setup (exact, self-contained)

WSL route (proven machinery, no Windows install needed):
1. On the ProArt, open the WSL terminal (eileen).
2. Run:  export ANTHROPIC_API_KEY=<paste key>   (this session only), or
   add that line to ~/.bashrc for persistence. Never put the key in a
   profile file or repo.
3. Copy the profile into the game userdata profiles folder:
   mkdir -p ~/.local/share/godot/app_userdata/"Neon Brass"/profiles
   cp <repo>/proart/profiles/sonnet-showcase.md ~/.local/share/godot/app_userdata/"Neon Brass"/profiles/
4. Tell Muse the key is set and the paid block may run; Muse drives the
   matches below and reports per-match cost from the trace + invoice check.

Windows rendered route: pending the install-script safety review and
Casey desktop clicks (see verdict); same env var name in PowerShell:
$env:ANTHROPIC_API_KEY=<paste key>  (session) — set before launching.

## Cost model (measured inputs, list-price assumption)

Measured on Wave 5 v2f traces (v2@12000): 264-342 decisions/match
(median ~330), prompt median 6,546 tokens, output median 48 tokens
(local seat; a reasoning cloud seat may emit more).
At Sonnet-class list $3/MTok in, $15/MTok out, uncached:
330 x (6,546x3 + 48x15)/1e6 = ~$6.70/match. Prompt caching of the static
system/tools prefix could cut input cost materially if the client sends
cache markers (unverified); output-heavy thinking could raise it.
Planning range: $4-10/match. This contradicts the original
"well under a dollar" expectation, which assumed 100-200 decisions;
measured cadence is ~330. Hence the pilot tier.

## Series (bounded, tiered)

All matches: v2, 12,000 ticks, speed 1 (realtime, the rendered-seat
condition), LAN match server ws://192.168.0.78:8799 on the Thor,
ProArt creates (seat 0), Thor joins (seat 1), faction order alternates
by seed (odd seed: ProArt hackers; even: ProArt suits — via --faction
swap on both clients). Replay-verify BOTH sides before counting;
hash agreement + server agree flag recorded per match.

Tier 1 pilot (4 matches, ~$16-40): sonnet-showcase vs scripted:normal
seeds 1-2, vs wide-gemma-v2f seeds 1-2. Stop/go on measured
cost/match, decision latency, validity/rejection. No Tier 2 without
Casey seeing Tier 1 actuals.

Tier 2 full (20 more, ~$80-200 at planning range):
- Baselines: vs scripted:hard seeds 1-3, vs scripted:normal seed 3
  (with pilot: hard 3 + normal 3, matrix §8 shape).
- Head-to-head: vs wide-gemma-v2f seed 3; vs wide-qwen35
  (ollama qwen3.5:9b) seeds 1-3; vs wide4-gemma3-sft1 seeds 1-3;
  plus return-fixture seeds 4-6 vs v2f if pilot shows parity.
Total programme cap: 24 cloud matches. One at a time, serial.

## Exact commands (per match)

ProArt (WSL, in ~/neon-brass-wide6, key exported):
  ./tools/Godot_v4.7-stable_linux.x86_64 --headless --path game \
    -s res://runner/online_cli.gd -- \
    --server=ws://192.168.0.78:8799 --create \
    --p=profile:sonnet-showcase --faction=hackers \
    --seed=<N> --speed=1 --max-ticks=12000 --ruleset=v2 \
    --code-file=/home/proart/neon-brass-wide6/out/<tag>.code \
    --out=/home/proart/neon-brass-wide6/out --timeout=900
Read the six-character code from out/<tag>.code, then Thor:
  ~/neon-brass-thor/tools/godot --headless --path ~/neon-brass-thor/neon-brass/game \
    -s res://runner/online_cli.gd -- \
    --server=ws://192.168.0.78:8799 --join=<CODE> \
    --p=profile:wide-gemma-v2f --faction=suits \
    --out=~/neon-brass-thor/system/results/wide6 --timeout=900
(Opponent profile swaps: scripted:normal | scripted:hard |
profile:wide-qwen35 | profile:wide4-gemma3-sft1. Scripted baselines
can also seat on the Thor as shown; faction swap mirrors both flags.)
Verify each side:
  godot --headless --path game -s res://runner/cli_main.gd -- \
    --verify-replay=<replay.json>
Count only if both verifies ok, final hashes identical, server agree.

## Metrics

W-D-L/score vs baselines (Wave 1 comparable), survival, workers@4000,
army_max, rejection/valid rates, decision latency distribution
(cross-box: ProArt API latency vs Thor local), lockstep hash agreement
rate (hash check every 200 ticks per docs/online.md; desync = no
result), cost per match (trace tokens x price, invoice-checked).

## Cloudflare candidates (flagged, nothing built)

Cross-box verdict + per-match hash table as a public plane panel;
replay pair (both sides) in R2 as lockstep evidence; cost-per-match
card. Needs only Thor-posted results.
