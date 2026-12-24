# Neon Brass on iPad — Cloudflare as the back end

_Design note, Neon Brass fleet league lane, 2026-12-19. Casey asked how Cloudflare could back an iPad version. The Cloudflare plane itself is designed in the Thor tank ladder lane; this note is the Neon Brass/iPad view of that shared plane, routed there for incorporation._

## The core insight

Neon Brass is deterministic lockstep: only orders cross the network, and any replay re-simulates to the same hash anywhere. That makes the iPad a thin client by nature — it never needs the heavy machinery locally. It needs three things: a renderer, an orders channel, and model opponents. Cloudflare can supply the second and third from the edge, and the Thor supplies the heavy local models behind it.

The desktop game's own docs say a browser tab "can do none of that" because it cannot reach model servers on your computer. Cloudflare dissolves that limit: model seats move server-side (AI Gateway / Workers AI), keys never touch the device, and the Thor's local models become reachable from anywhere through a relay — "play against my Thor's qwen from the couch" becomes a real mode.

## What the iPad experience is

Three surfaces, in priority order:

1. **Spectate + league (first).** Live standings, bot pages, match pages, live spectating of Thor league matches, replay playback from R2, highlights. This is the iPad as the fleet's window — the thing Casey already asked for with the LAN dashboard, now public and always-on.
2. **Play.** The game itself in the browser: Godot's HTML5/WASM export served from Pages, playable in iPad Safari as a PWA (home-screen install, no App Store). Seats: scripted bots (in-client), cloud models (AI Gateway), or Thor-relayed local models (orders relayed through a Durable Object room to the Thor and back).
3. **Coach + manage.** Voice orders to a coached model (Workers AI Whisper → orders channel), bot profile editing (D1-backed, syncs to the Thor), PM-AR trait/mixture state per bot visible and editable.

Native iOS (Godot iOS export or Swift) is deliberately not first: signing, review, and update friction buy little when the WASM build + PWA covers play, and the deterministic design keeps the client thin either way. Revisit only if WASM performance on iPad Safari proves inadequate (see risks).

## Cloudflare plane mapping (shared with tank ladder)

- **Pages** — the WASM game build, dashboard/spectate front door, bot and match pages. COOP/COEP headers set for Godot's threaded WASM.
- **Workers** — API: standings, profiles, match creation, replay metadata; AI Gateway in front of cloud model seats (Anthropic/OpenAI/Gemini/OpenRouter keys server-side only).
- **Durable Objects** — match rooms: lockstep order relay, live spectate fan-out over WebSockets, per-bot rating state. One DO per live match; the Thor joins as a participant when a local-model seat is in the match.
- **D1** — ladder state: standings, match records, bot profiles, PM-AR trait hypotheses and mixture weights (cross-device bot identity lives here; the Thor syncs its local store against it).
- **R2** — replay files, traces, highlights media (rendered frames/clips), model artifacts too large for git.
- **Queues** — job dispatch to the Thor: league rounds, evals, training runs queued from the web UI, pulled by the Thor, results pushed back to D1/R2. The Thor never accepts inbound connections; Tunnel is outbound-only.
- **Workers AI** — Whisper for voice orders; small hosted models as always-available opponents when the Thor sleeps.
- **KV** — config, feature flags, cached profile reads.
- **Tunnel + Access** — private admin surfaces; the LAN dashboard stays LAN, the public plane is Pages/Workers only.
- **Turnstile** — abuse protection on public match creation.

## Trust and verification properties

- Replay hashes verify identically on iPad, Thor, and Worker — standings on the public plane are only as trustworthy as the replays behind them, and anyone can re-simulate. Publish the hash with every match record.
- API keys exist only in Workers secrets / AI Gateway; the iPad never holds one.
- The Thor's LAN surface (portal, dashboard :8240, match server :8799) is unchanged; the public plane is a separate, read-mostly projection plus the match-room relay.

## Risks and open questions

- **Godot WASM on iPad Safari**: WebGL2 limits, memory ceilings, thread support. Mitigation: prototype the export early and measure on a real iPad before committing to play-in-browser; spectate-first ordering means the plane is useful even if play needs native later.
- **Lockstep latency**: order relay through DO adds a hop; Neon Brass decision cadence (seconds per model decision) makes this negligible for model seats; human-vs-human real-time feel needs a latency measurement.
- **Cost shape**: Workers AI / AI Gateway per-decision costs for cloud seats; keep cloud-seat match counts bounded (showcase matches), Thor locals carry volume — same discipline as the ProArt seat.
- **One plane, two arenas**: tank ladder and Neon Brass share Workers/D1/R2 patterns but keep separate namespaces and rating state; coordinate schema conventions in the tank ladder lane.

## Suggested prototype order

1. Pages-hosted spectate page reading D1 standings + R2 replays (Thor pushes round results up via Queues/Tunnel).
2. DO match room relaying a Thor-vs-Thor match to an iPad spectator live.
3. WASM game build on Pages; play vs scripted bot in iPad Safari; measure.
4. AI Gateway cloud seat in the WASM build; then Thor-relayed local seat.
5. Voice coaching via Workers AI Whisper.
