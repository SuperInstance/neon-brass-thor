# Neon Brass — Thor league + ProArt rendered seat

A two-box system around [Neon Brass](https://github.com/statechangelabs/neon-brass)
(MIT, by Akshay Rakheja and Ray Deck): an RTS where language models play
through tool calls, and thinking time costs game ticks.

**The split:**

- **Thor (Jetson AGX Thor) — the league factory.** Headless matches and
  drills on local models, free inference, bulk volume. Results land on a
  LAN dashboard any device on the home Wi-Fi can open.
- **ProArt (Windows laptop, RTX 4050) — the rendered seat.** The actual
  game window, watchable, with a remote-API model in its seat. API seats
  spend per decision, so the ProArt plays single showcase matches, not
  league volume.

**The headline demo** is the cross-box match: ProArt (rendered, cloud
model) vs Thor (headless, local model) over the LAN, through the game's
own lockstep online mode with a local match server. Commands are in
`proart/install-proart.ps1` and below.

## Dashboard

Open on any device on the home Wi-Fi (iPad included):

- **http://thor.local/neon-brass** (through the Thor portal), or
- **http://thor.local:8240** (fallback: http://192.168.0.78:8240)

League standings, recent matches with replay-verification status, drill
scores, the bot roster with each strategy in plain words, and how to
watch a match. The header shows when the data was generated; while a
batch is running the table is partial and says so. Regenerate any time
with `python3 league.py dashboard`.

## Setup from scratch (Thor)

The runner expects this layout; a fresh clone of this repo alone is not
enough. From `~/neon-brass-thor/`:

```sh
# 1. The game itself (MIT, upstream — never modified)
git clone https://github.com/statechangelabs/neon-brass neon-brass

# 2. Godot 4.7 (ARM64 on the Thor; use your platform's build elsewhere)
mkdir -p tools downloads && cd downloads
curl -LO https://github.com/godotengine/godot/releases/download/4.7-stable/Godot_v4.7-stable_linux.arm64.zip
curl -LO https://github.com/godotengine/godot/releases/download/4.7-stable/SHA512-SUMS.txt
sha512sum -c SHA512-SUMS.txt --ignore-missing
cd ../tools && unzip -o ../downloads/Godot_v4.7-stable_linux.arm64.zip
mv Godot_v4.7-stable_linux.arm64 godot && chmod +x godot && cd ..

# 3. Import the game project once
tools/godot --headless --path neon-brass/game --import

# 4. Local models (Ollama)
ollama pull qwen3.5:9b
ollama pull llama3.2:3b
ollama pull nemotron-3-nano:30b

# 5. The authors' fine-tuned specialist (GGUF, ~3.3 GB)
curl -L -o downloads/neon-brass-e2b-sft-v2g-c610_q4_0.gguf \
  https://huggingface.co/akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610-gguf/resolve/main/neon-brass-e2b-sft-v2g-c610_q4_0.gguf
sha256sum downloads/neon-brass-e2b-sft-v2g-c610_q4_0.gguf
# must print 82c8dd64be015c1fa2a48a899bc16c13d3e89fb3bc072b0cc65f422a6149640a
printf 'FROM %s/downloads/neon-brass-e2b-sft-v2g-c610_q4_0.gguf\n' "$PWD" > downloads/Modelfile.gemma
ollama create neon-brass-gemma -f downloads/Modelfile.gemma

# 6. This repo, beside the game clone
git clone https://github.com/SuperInstance/neon-brass-thor system
mkdir -p ~/.local/share/godot/app_userdata/"Neon Brass"/profiles
cp system/profiles/*.md ~/.local/share/godot/app_userdata/"Neon Brass"/profiles/

# 7. Dashboard service (or just run dashboard_server.py by hand)
cd system && python3 dashboard_server.py   # http://<thor>:8240
```

Notes a stranger needs: harness commands want the Godot path
(`export GODOT=$PWD/tools/godot` from `~/neon-brass-thor/`); the first
decision from a cold Ollama model can take a minute, which is why
`league.py` warms every model before a batch; profiles must also live
in the game's user profiles folder (step 6) or the game will not list
them.

## The bots

| Profile | Model | Strategy |
|---|---|---|
| `gemma-sft-balanced` | Gemma 4 E2B, fine-tuned by the game's authors to play Neon Brass (GGUF, served via Ollama) | Balanced |
| `qwen35-rusher` | Qwen3.5 9B (Ollama) | Rush |
| `llama32-turtle` | Llama 3.2 3B (Ollama) | Defend first, win late |
| `nemotron30-balanced` | Nemotron-3-Nano 30B (Ollama) | Balanced with tech; slow thinker — latency is its handicap |
| `sonnet-showcase` | Claude Sonnet 5.5 (remote API, ProArt only) | Balanced |

Scripted baselines (`scripted:easy|normal|hard`) round out the league.
Profiles live in `profiles/` (Thor) and `proart/profiles/` (the API seat).
Every profile's strategy prompt is capped at 600 characters by the game,
so comparisons stay fair.

## Running it (Thor)

```sh
cd ~/neon-brass-thor/system
python3 league.py drills    # four tactical drills per bot, replay-verified
python3 league.py league    # round-robin league, standings + dashboard refresh
python3 league.py all       # both
```

`league.py` wraps the upstream harness (`harness/profiles.py league`,
`harness/scenarios.py`), warms every Ollama model before a batch (a cold
load can eat the game's decision timeout), aggregates standings with
average decision latency as a first-class column, and regenerates
`dashboard/data.json`. A match result counts only after its replay
re-runs to the same final hash — the game is deterministic, and the
dashboard shows the verification status per match.

Watch a match:

```sh
cd ~/neon-brass-thor/neon-brass
scripts/play.sh --spectate --p0=profile:qwen35-rusher --p1=profile:gemma-sft-balanced
godot --path game -- --replay=recordings/<match>.replay.json
```

## Cross-box match (ProArt vs Thor)

```sh
# Thor: local match server on the LAN
HOST=0.0.0.0 scripts/online_server.sh        # ws://192.168.0.78:8799

# ProArt (rendered, cloud seat): create the match, read the code
"Neon Brass.exe" -- --online=create --online-server=ws://192.168.0.78:8799 --p0=profile:sonnet-showcase

# Thor (headless, local seat): join with the code
godot --headless --path game -- --online=join:<CODE> --online-server=ws://192.168.0.78:8799 --p0=profile:gemma-sft-balanced --f0=suits
```

Both machines run the whole simulation in lockstep; only orders cross
the network, so API keys and prompts never leave the ProArt. Model seats
play in realtime mode online: a slow model costs its own side time and
never holds the other player up.

Cost discipline for the API seat: one showcase match is roughly
100–200 decisions. Keep cloud-seat match counts at single matches, and
check the first invoice rather than trusting any estimate here.

## Layout

```
system/
  league.py            league + drills runner, standings, dashboard data
  dashboard/           index.html (iPad-friendly, no frameworks) + data.json
  dashboard_server.py  stdlib server on :8240 (systemd: neon-brass-dashboard)
  profiles/            Thor bot profiles
  proart/              ProArt install script + API-seat profile
  results/             batches, standings, drill scores
  docs/PROCESS.md      the process record, written as the work happened
```

The upstream game clone lives beside this at `~/neon-brass-thor/neon-brass`
and is not modified; profiles are copied into the game's user profiles
folder so the clone stays clean.

## PM-AR adaptation R&D

[SuperInstance/pm-ar](https://github.com/SuperInstance/pm-ar) builds a
precision-mapped agentic runtime on this simulator: opponent-archetype
identification from traces, entropy-gated trait learning between
matches, and a divergence-budgeted strategy mixture — A/B-tested
against static twins in the league batches here. The dashboard's
PM-AR panel (`/pmar.html`) shows live adaptation state.

## Licence

This system (profiles, runner, dashboard, docs) is MIT. Neon Brass
itself is MIT for code, with its own asset licences — see the upstream
repo's CREDITS.md.
