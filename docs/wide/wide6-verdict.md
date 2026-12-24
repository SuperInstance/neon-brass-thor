# Wave 6 verdict — cross-box (machinery proven, cloud seat spend-gated)

Run 2026-12-24 11:57-12:36 UTC, lane neon-brass-wide, booked Thor+ProArt
(agent-inbox 6f8474b, heartbeat b09472a). Design: docs/wide/wide6-design.md
(pushed fbe63bc). Runner: wide6_runner.py (36216bc + ssh-launch fix).
4 counted cross-box matches, 4/4 replay-verified on BOTH sides, identical
final hashes both sides, server agree:true every match. No cloud spend,
no API key obtained or used. Dashboard Wave 6 round live (4 matches).
Highlights: wide6-best-frame.png (trace-rendered),
wide6-spectate-xvfb.png (rendered spectate frame from the ProArt).

## Install verdict

- No existing Neon Brass install found on the ProArt: Windows user dirs
  (cacey/casey/ccasey) and WSL home searched, no game, no Godot.
- Windows rendered install NOT run: the install script content returned
  by a tool read did not pass a safety check in this session, so its
  download/install steps were not executed. Casey/parent decision needed
  before running it; remaining human steps are the Windows desktop ones
  (run installer in PowerShell, first-launch SmartScreen approval).
- WSL Linux client staged instead at ~/neon-brass-wide6 on eileen:
  Godot 4.7-stable linux x86_64 single serial download from the official
  Godot GitHub release, sha512 verified against the release sums already
  on the Thor (b639ca9c... OK), version 4.7.stable.official.5b4e0cb0f —
  byte-identical version to the Thor arm64 build. Game tree rsynced from
  the Thor over the LAN (75 MB, .godot excluded), headless import clean.
- ProArt LAN facts: WSL NAT address 172.22.219.126/20; game client
  connects OUT to ws://192.168.0.78:8799 with no NAT problem (status
  endpoint answered from WSL, ping 4.6 ms). Windows session logged in
  (explorer since 2026-12-23) but GPU idle; all work background-safe,
  Windows desktop untouched.

## Rendered-seat proof

Headless --screenshot returns a null image (dummy renderer). Rendered
spectate captured under Xvfb on the ProArt (Mesa llvmpipe OpenGL 4.5,
1600x900, wide6-spectate-xvfb.png, 869 unique sampled colours): the game
renders on the ProArt. NOT proven: a window on the Windows desktop
driven by the RTX 4050 — that needs the Windows install + a human-safe
moment at the desk. The RTX 4050 did run the local model seat
(qwen2.5-coder:7b, 4,780 MiB VRAM).

## Cross-box matches (all v2, LAN server ws://192.168.0.78:8799)

Smoke (not counted): 6B7YEH scripted:normal vs scripted:hard,
speed 16, 3,000 ticks, draw at cap, hash f18b837c both sides, agree.

Headline: 82MX33, speed 1, seed 1. ProArt scripted:normal (hackers)
beat Thor profile:wide-gemma-v2f (suits) by HQ destruction at tick
7,640 of 12,000. Final hash bb0649d2 identical both sides, server
agree:true, drops 0, max lockstep wait 0.12 s (ProArt) / 0.0 s (Thor),
420 actions. Both replays --verify-replay ok, first_divergence -1.
v2f: 239 decisions, median latency 881 ms realtime cross-box.
Consistent with Wave 5 (v2f 0-0-6 vs scripted:normal headless):
the ordering survives the change of box and serving path in this cell.

Bonus mini-series, ProArt-local vs Thor v2f, speed 2, seeds 1-3,
factions hackers/suits/hackers: 3 draws at the 12,000 cap
(9MWJ7M c15e601a, 5RH5YT 50073386, SQMB3Y 43df8247; all agree:true,
both-side replay verify ok). Reading: survival, not parity —
qwen2.5-coder:7b on the RTX 4050 decided at median 5.3-10.0 s
(25-44 decisions/match) vs v2f 0.85-0.95 s (213-254 decisions).
A general coder model at that cadence cannot play the realtime game;
it also did not lose, because v2f does not convert vs a passive base
at speed 2 either.

## Series ready-to-run + cost

docs/wide/wide6-design.md: Tier 1 pilot 4 cloud matches, Tier 2 to a
24-match cap (baselines hard/normal seeds 1-3; head-to-head v2f,
wide-qwen35, wide4-gemma3-sft1), exact commands, Casey key setup
(ANTHROPIC_API_KEY in WSL or PowerShell session, profile copy step).
Cost model from measured Wave 5 cadence (~330 decisions, ~6,546 prompt
tokens): ~$6.70/match at Sonnet-class list uncached, planning range
$4-10 — the original "well under a dollar" expectation does not hold
at measured decision cadence. Pilot first, actuals before Tier 2.

## Cloudflare candidates (flagged, nothing built)

Cross-box verdict + hash table as a public plane panel; both-side replay
pair in R2 as lockstep evidence; cost-per-match card after the pilot.

## Deficits

Windows rendered install not run (safety-check block above, Casey
clicks remain); RTX-4050 desktop window unproven (Xvfb/llvmpipe frame
instead); headline n=1 cell, one faction order; mini-series speed 2
(not the speed-1 rendered condition) and ProArt-local latency makes it
a cadence measurement more than a strength measurement; cloud block
unrun by design (spend gate); dashboard latency medians for online
seats are trace-derived approximations (v2f 930 ms shown).
