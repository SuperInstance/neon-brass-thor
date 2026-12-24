#!/usr/bin/env node
// nb-exporter.mjs — Neon Brass league store -> Thor Plane CONTRACT shapes.
//
// Reads the Neon Brass system dir (results/<batch>-standings.json +
// results/batches/<batch>/replays/*.replay.json + traces) and emits one
// PLANE-CONTRACT result JSON per verified match, plus a manifest and an
// export report. The poster (post-result.mjs) consumes the manifest.
//
// Mapping (Neon Brass -> CONTRACT, docs/PLANE-CONTRACT.md in thor-arena):
//   match_id         "<batch_id>__<nb match_id>" (NB ids repeat across batches)
//   season_id        batch registry below (ruleset-era seasons)
//   played_at        replay file mtime (ISO); NB traces carry no wall clock
//   map_family       replay.map_name (the scenario/map name)
//   seed             replay.config.seed
//   sim_version      --sim-version, else DEFAULT_SIM_VERSION (flagged)
//   ruleset_version  replay.config.ruleset ("v1" | "v2")
//   winner_bot_id    replay.winner 0/1 -> neon:<profile>; 2 -> null (draw)
//   final_state_hash replay.final_hash_hex
//   replay_sha256    SHA-256 over the exact .replay.json bytes we publish.
//                    The bytes are a single JSON document (config + actions
//                    + hashes); Godot's --verify-replay consumes them under
//                    any filename, including the contract's .jsonl name
//                    (proven 2026-12-20: verify ok on a .jsonl copy).
//   participants     config.players[]: bot_id neon:<slug>, version =
//                    PM-AR ref (pmar-ledger-<n>) for PM-AR bots, else
//                    sha256(profile .md)[:12] for profile bots, sim tag for
//                    scripted seats; PM-AR participants also carry
//                    trait_hypotheses + mixture_weights (D1 neon_pmar_traits
//                    upsert on ingest); author_model = controller.model;
//                    placement winner 1 / loser 2 / draw 1-1; score =
//                    trace match_end returns[i]; ratings = Glicko-2 computed
//                    here (Thor is the rating authority; the Worker never
//                    recomputes). Constants mirror the Arena exporter:
//                    seed 1200/350/0.06, tau 0.5, rating int / rd 0.1 /
//                    vol 1e-4 rounding, both sides from pre-match snapshots.
//
// Only matches with verified === true and status "ok" in the standings
// file are exported (the league counts a result only after its replay
// re-ran to the same final hash). Everything else is reported, not posted.
//
// Idempotency: --state tracks match_id -> {replay_sha256, result_sha256}.
// Unchanged matches are never rewritten; re-export is byte-identical
// (played_at comes from file mtime, ratings are deterministic).
//
// Exit codes: 0 all exported · 2 partial (skips/errors in report) · 1 hard fail.
//
// Node >= 20, zero dependencies. Read-only against the system dir.

import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, stat, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { basename, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const DEFAULT_SIM_VERSION = 'neon-brass v0.1.2-1-gec6539a (Godot 4.7)';

// Batch -> season registry. Seasons are ruleset eras (Arena precedent:
// one season per rules version). Batches not listed here are reported as
// unregistered and skipped; register deliberately, one line per batch.
export const SEASON_REGISTRY = {
  'league-20261219-a': 'neon-v1',
  'playtest-20261219': 'neon-v1',
  'league-20261219-b': 'neon-v2',
  'league-20261219-b-ab2-cap-gemma': 'neon-v2',
  'league-20261219-b-ab2-cap-hard': 'neon-v2',
  'league-20261219-b-ab2-qwen-gemma': 'neon-v2',
  'league-20261219-b-ab2-qwen-hard': 'neon-v2',
  'league-20261219-b-v1': 'neon-v1',
  'league-20261219-b-ab1-cap-gemma': 'neon-v1',
  'league-20261219-b-ab1-cap-hard': 'neon-v1',
  'league-20261219-b-ab1-qwen-gemma': 'neon-v1',
  'league-20261219-b-ab1-qwen-hard': 'neon-v1',
  // PM-AR adaptive-vs-static A/B (E2). Registered ahead of its standings
  // landing; the ruleset guard below refuses to file a match whose replay
  // ruleset disagrees with its season era, so a wrong registration here
  // fails loudly instead of misfiling.
  'pmar-ab-20261219': 'neon-v2',
  'pmar-bracket-llama-e2': 'neon-v2', // PM-AR league bracket (experiments/league_bracket.py)
  'pmar-bracket-qwen-e2': 'neon-v2', // PM-AR league bracket (experiments/league_bracket.py)
  'pmar-ab-llama-20261220': 'neon-v2', // PM-AR E2 A/B (experiments/e2_standings.py)
};

// Season -> replay ruleset era. A match whose replay.config.ruleset does
// not match its season's era is an error, never a silent misfile.
export const SEASON_RULESET = { 'neon-v1': 'v1', 'neon-v2': 'v2' };

const GLICKO_SEED = { rating: 1200, rd: 350, vol: 0.06 };
const GLICKO_TAU = 0.5;
const SCALE = 173.7178;

// Glicko-2 (Mark Glickman), single-game rating period. Same constants and
// rounding as the Arena exporter so plane ratings are comparable in kind.
export function glicko2(player, opp, score, tau = GLICKO_TAU) {
  const mu = (player.rating - 1500) / SCALE;
  const phi = player.rd / SCALE;
  const g = (p) => 1 / Math.sqrt(1 + (3 * p * p) / (Math.PI * Math.PI));
  const muj = (opp.rating - 1500) / SCALE;
  const phij = opp.rd / SCALE;
  const e = 1 / (1 + Math.exp(-g(phij) * (mu - muj)));
  const v = 1 / (g(phij) ** 2 * e * (1 - e));
  const delta = v * g(phij) * (score - e);
  const a = Math.log(player.vol ** 2);
  const f = (x) => {
    const ex = Math.exp(x);
    return (
      (ex * (delta ** 2 - phi ** 2 - v - ex)) / (2 * (phi ** 2 + v + ex) ** 2) -
      (x - a) / tau ** 2
    );
  };
  let A = a;
  let B;
  if (delta ** 2 > phi ** 2 + v) B = Math.log(delta ** 2 - phi ** 2 - v);
  else {
    let k = 1;
    while (f(a - k * tau) < 0) k++;
    B = a - k * tau;
  }
  let fA = f(A);
  let fB = f(B);
  for (let i = 0; i < 100 && Math.abs(B - A) > 1e-6; i++) {
    const C = A + ((A - B) * fA) / (fB - fA);
    const fC = f(C);
    if (fC * fB <= 0) {
      A = B;
      fA = fB;
    } else fA /= 2;
    B = C;
    fB = fC;
  }
  const vol = Math.exp(A / 2);
  const phiStar = Math.sqrt(phi ** 2 + vol ** 2);
  const phiNew = 1 / Math.sqrt(1 / phiStar ** 2 + 1 / v);
  const muNew = mu + phiNew ** 2 * g(phij) * (score - e);
  return {
    rating: Math.round(muNew * SCALE + 1500),
    rd: Math.round(Math.min(phiNew * SCALE, 350) * 10) / 10,
    vol: Math.round(vol * 10000) / 10000,
  };
}

function sha256Hex(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

function slugify(profile) {
  return profile.replace(/:/g, '-');
}

async function readJson(path) {
  return JSON.parse(await readFile(path, 'utf8'));
}

// Last JSON line of a (possibly large) trace file, without reading it all.
async function readTraceEnd(tracePath) {
  const { open } = await import('node:fs/promises');
  const fh = await open(tracePath, 'r');
  try {
    const st = await fh.stat();
    const chunk = Math.min(st.size, 262144);
    const buf = Buffer.alloc(chunk);
    await fh.read(buf, 0, chunk, st.size - chunk);
    const lines = buf.toString('utf8').trimEnd().split('\n');
    for (let i = lines.length - 1; i >= 0; i--) {
      try {
        const d = JSON.parse(lines[i]);
        if (d && d.type === 'match_end') return d;
      } catch {
        /* partial first line of chunk; keep scanning */
      }
    }
    return null;
  } finally {
    await fh.close();
  }
}

async function profileVersion(systemDir, profile, cache, warnings) {
  if (cache.has(profile)) return cache.get(profile);
  const path = join(systemDir, 'profiles', `${profile}.md`);
  let version;
  if (existsSync(path)) {
    version = sha256Hex(await readFile(path)).slice(0, 12);
  } else {
    version = 'unknown';
    warnings.push(`profile file missing for ${profile}; version=unknown`);
  }
  cache.set(profile, version);
  return version;
}

// PM-AR trait state (plane slice 1b): D1 neon_pmar_traits is authoritative
// cross-device and trait state rides match ingest as participant fields
// (trait_hypotheses / mixture_weights; docs/SLICE1B.md in thor-arena — no
// separate traits endpoint yet). The PM-AR programme writes
// results/batches/<batch>/pmar_state.json; the exporter attaches the
// current trait payload to that bot's participants and stamps its version
// as the PM-AR ref (pmar-ledger-<ledger_version>). opponent_posterior and
// the rest of the state stay Thor-side; D1 carries the two contract fields.
export async function loadPmarTraits(systemDir, warnings = []) {
  const traits = new Map();
  const batchesDir = join(systemDir, 'results', 'batches');
  if (!existsSync(batchesDir)) return traits;
  for (const batch of (await readdir(batchesDir)).sort()) {
    const path = join(batchesDir, batch, 'pmar_state.json');
    if (!existsSync(path)) continue;
    try {
      const s = await readJson(path);
      if (!s.user_id || !Number.isInteger(s.ledger_version)) {
        warnings.push(`pmar_state ${batch}: missing user_id/ledger_version; ignored`);
        continue;
      }
      traits.set(`neon:${slugify(s.user_id)}`, {
        version: `pmar-ledger-${s.ledger_version}`,
        trait_hypotheses: s.traits ?? {},
        mixture_weights: s.weights ?? {},
        updated_at: s.updated ?? null,
        batch_id: batch,
      });
    } catch (e) {
      warnings.push(`pmar_state ${batch}: unreadable (${e.message}); ignored`);
    }
  }
  return traits;
}

function participantFromPlayer(playerCfg, simVersion) {
  const c = playerCfg.controller ?? {};
  if (c.type === 'scripted') {
    const profile = `scripted:${c.level ?? 'unknown'}`;
    return {
      profile,
      bot_id: `neon:${slugify(profile)}`,
      name: profile,
      version: simVersion,
      author_seat: 'upstream',
      author_model: `scripted-${c.level ?? 'unknown'}`,
      artifact_ref: 'statechangelabs/neon-brass (scripted seat)',
      faction: playerCfg.faction ?? null,
    };
  }
  const profile = c.profile ?? 'unknown-profile';
  return {
    profile,
    bot_id: `neon:${slugify(profile)}`,
    name: profile,
    version: null, // filled from profile hash
    author_seat: 'thor-fleet',
    author_model: c.model ?? 'unknown',
    artifact_ref: `SuperInstance/neon-brass-thor:profiles/${profile}.md`,
    faction: playerCfg.faction ?? null,
  };
}

export async function runExport(opts) {
  const {
    systemDir,
    outDir,
    statePath = null,
    onlyUnposted = false,
    simVersion = DEFAULT_SIM_VERSION,
    seasonRegistry = SEASON_REGISTRY,
    reportPath = null,
  } = opts;

  const resultsDir = join(systemDir, 'results');
  const batchesDir = join(resultsDir, 'batches');
  await mkdir(outDir, { recursive: true });

  const state = statePath && existsSync(statePath) ? await readJson(statePath) : {};
  const warnings = [];
  const errors = [];
  const matches = []; // exported match records (pre-rating)
  const skipped = [];
  const unregistered = [];
  const versionCache = new Map();
  const pmarTraits = await loadPmarTraits(systemDir, warnings);

  const standingsFiles = (await readdir(resultsDir))
    .filter((f) => f.endsWith('-standings.json'))
    .sort();

  for (const sf of standingsFiles) {
    const batchId = sf.replace(/-standings\.json$/, '');
    const seasonId = seasonRegistry[batchId];
    const standings = await readJson(join(resultsDir, sf));
    if (!seasonId) {
      unregistered.push(batchId);
      continue;
    }
    const recent = standings.recent_matches ?? [];
    // Per-batch W-D-L cross-check accumulators.
    const batchWdl = new Map();
    const bump = (seat, k) => {
      const e = batchWdl.get(seat) ?? { wins: 0, draws: 0, losses: 0 };
      e[k] += 1;
      batchWdl.set(seat, e);
    };

    for (const m of recent) {
      const planeId = `${batchId}__${m.match_id}`;
      if (m.verified !== true || m.status !== 'ok') {
        skipped.push({ match_id: planeId, reason: `verified=${m.verified} status=${m.status}` });
        continue;
      }
      const replayPath = join(batchesDir, batchId, 'replays', basename(m.replay ?? ''));
      if (!m.replay || !existsSync(replayPath)) {
        errors.push({ match_id: planeId, error: `replay file missing: ${m.replay}` });
        continue;
      }
      const replayBuf = await readFile(replayPath);
      let replay;
      try {
        replay = JSON.parse(replayBuf.toString('utf8'));
      } catch (e) {
        errors.push({ match_id: planeId, error: `replay JSON parse failed: ${e.message}` });
        continue;
      }
      // Cross-checks against the standings entry (the league's own record).
      if (replay.final_hash_hex !== m.final_hash_hex) {
        errors.push({ match_id: planeId, error: 'final_hash_hex mismatch vs standings' });
        continue;
      }
      if (replay.winner !== m.winner) {
        errors.push({ match_id: planeId, error: 'winner mismatch vs standings' });
        continue;
      }
      const tracePath = join(batchesDir, batchId, basename(m.trace ?? ''));
      let returns = [null, null];
      if (m.trace && existsSync(tracePath)) {
        const end = await readTraceEnd(tracePath);
        if (end && Array.isArray(end.returns)) returns = end.returns;
        if (end && end.final_hash_hex && end.final_hash_hex !== replay.final_hash_hex) {
          errors.push({ match_id: planeId, error: 'trace final_hash_hex mismatch vs replay' });
          continue;
        }
      } else {
        warnings.push(`${planeId}: trace missing; score=null`);
      }

      const cfg = replay.config ?? {};
      const era = SEASON_RULESET[seasonId];
      if (era && cfg.ruleset && cfg.ruleset !== era) {
        errors.push({
          match_id: planeId,
          error: `ruleset guard: replay ruleset ${cfg.ruleset} != season ${seasonId} era ${era}; fix the registry, not the data`,
        });
        continue;
      }
      const players = cfg.players ?? [];
      if (players.length !== 2) {
        errors.push({ match_id: planeId, error: `expected 2 players, got ${players.length}` });
        continue;
      }
      const parts = [];
      for (let i = 0; i < 2; i++) {
        const p = participantFromPlayer(players[i], simVersion);
        if (p.version === null) {
          p.version = await profileVersion(systemDir, p.profile, versionCache, warnings);
        }
        const tr = pmarTraits.get(p.bot_id);
        if (tr) {
          p.version = tr.version; // PM-AR ref
          p.trait_hypotheses = tr.trait_hypotheses;
          p.mixture_weights = tr.mixture_weights;
        }
        parts.push(p);
      }
      const winnerIdx = replay.winner;
      const isDraw = winnerIdx !== 0 && winnerIdx !== 1;
      const st = await stat(replayPath);
      const playedAt = st.mtime.toISOString();

      parts.forEach((p, i) => {
        // Standings seat keys: "profile:<name>" for LLM seats, bare
        // "scripted:<level>" for scripted seats.
        const seat = p.profile.startsWith('scripted:') ? p.profile : `profile:${p.profile}`;
        if (isDraw) bump(seat, 'draws');
        else if (winnerIdx === i) bump(seat, 'wins');
        else bump(seat, 'losses');
      });

      matches.push({
        match_id: planeId,
        nb_match_id: m.match_id,
        batch_id: batchId,
        season_id: seasonId,
        played_at: playedAt,
        map_family: replay.map_name ?? 'unknown',
        seed: cfg.seed ?? null,
        sim_version: simVersion,
        ruleset_version: cfg.ruleset ?? standings.ruleset ?? 'unknown',
        winner_bot_id: isDraw ? null : parts[winnerIdx].bot_id,
        winner_idx: isDraw ? null : winnerIdx,
        final_state_hash: replay.final_hash_hex,
        replay_sha256: sha256Hex(replayBuf),
        replay_file: replayPath,
        source: 'thor',
        smoke: false,
        participants: parts.map((p, i) => ({
          bot_id: p.bot_id,
          name: p.name,
          version: p.version,
          author_seat: p.author_seat,
          author_model: p.author_model,
          artifact_ref: p.artifact_ref,
          placement: isDraw ? 1 : winnerIdx === i ? 1 : 2,
          score: returns[i] ?? null,
          ...(p.trait_hypotheses
            ? { trait_hypotheses: p.trait_hypotheses, mixture_weights: p.mixture_weights }
            : {}),
          _idx: i,
        })),
      });
    }

    // Cross-check exported W-D-L vs the standings file's own table.
    const table = new Map((standings.standings ?? []).map((s) => [s.seat, s]));
    for (const [seat, wdl] of batchWdl) {
      const t = table.get(seat);
      if (!t) {
        warnings.push(`${batchId}: seat ${seat} exported but absent from standings table`);
        continue;
      }
      // Standings tables count only verified matches in these batches; if a
      // batch ever mixes, this check will (correctly) complain.
      if (t.wins !== wdl.wins || t.draws !== wdl.draws || t.losses !== wdl.losses) {
        errors.push({
          match_id: batchId,
          error: `W-D-L cross-check failed for ${seat}: exported ${wdl.wins}-${wdl.draws}-${wdl.losses} vs standings ${t.wins}-${t.draws}-${t.losses}`,
        });
      }
    }
  }

  // Glicko-2 per season, chronological (played_at, then match_id).
  matches.sort((a, b) =>
    a.played_at === b.played_at
      ? a.match_id.localeCompare(b.match_id)
      : a.played_at.localeCompare(b.played_at),
  );
  const ratings = new Map(); // `${season}|${bot_id}` -> {rating, rd, vol}
  const getR = (season, bot) => {
    const k = `${season}|${bot}`;
    if (!ratings.has(k)) ratings.set(k, { ...GLICKO_SEED });
    return ratings.get(k);
  };
  for (const m of matches) {
    const [a, b] = m.participants;
    const ra = getR(m.season_id, a.bot_id);
    const rb = getR(m.season_id, b.bot_id);
    const scoreA = m.winner_idx === null ? 0.5 : m.winner_idx === 0 ? 1 : 0;
    const na = glicko2(ra, rb, scoreA);
    const nb = glicko2(rb, ra, 1 - scoreA);
    a.rating_before = ra.rating;
    a.rating_after = na.rating;
    a.rd_after = na.rd;
    a.vol_after = na.vol;
    b.rating_before = rb.rating;
    b.rating_after = nb.rating;
    b.rd_after = nb.rd;
    b.vol_after = nb.vol;
    ratings.set(`${m.season_id}|${a.bot_id}`, na);
    ratings.set(`${m.season_id}|${b.bot_id}`, nb);
  }

  // Emit result files + manifest, honouring state idempotency.
  const manifest = [];
  let written = 0;
  let unchanged = 0;
  for (const m of matches) {
    const payload = {
      match_id: m.match_id,
      season_id: m.season_id,
      played_at: m.played_at,
      map_family: m.map_family,
      seed: m.seed,
      sim_version: m.sim_version,
      ruleset_version: m.ruleset_version,
      winner_bot_id: m.winner_bot_id,
      final_state_hash: m.final_state_hash,
      replay_sha256: m.replay_sha256,
      source: m.source,
      smoke: m.smoke,
      participants: m.participants.map((p) => ({
        bot_id: p.bot_id,
        name: p.name,
        version: p.version,
        author_seat: p.author_seat,
        author_model: p.author_model,
        artifact_ref: p.artifact_ref,
        placement: p.placement,
        score: p.score,
        rating_before: p.rating_before,
        rating_after: p.rating_after,
        rd_after: p.rd_after,
        vol_after: p.vol_after,
        ...(p.trait_hypotheses
          ? { trait_hypotheses: p.trait_hypotheses, mixture_weights: p.mixture_weights }
          : {}),
      })),
    };
    const text = JSON.stringify(payload, null, 2) + '\n';
    const resultSha = sha256Hex(Buffer.from(text));
    const prev = state[m.match_id];
    const resultFile = join(outDir, `${m.match_id}.result.json`);
    if (prev && prev.replay_sha256 === m.replay_sha256 && prev.result_sha256 === resultSha) {
      unchanged += 1;
      if (!onlyUnposted) {
        manifest.push({ match_id: m.match_id, result_file: resultFile, replay_file: m.replay_file, replay_sha256: m.replay_sha256, already_posted: true });
      }
      continue;
    }
    await writeFile(resultFile, text);
    written += 1;
    manifest.push({ match_id: m.match_id, result_file: resultFile, replay_file: m.replay_file, replay_sha256: m.replay_sha256, result_sha256: resultSha });
  }
  await writeFile(join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');

  const seasonSummary = {};
  for (const m of matches) {
    seasonSummary[m.season_id] = (seasonSummary[m.season_id] ?? 0) + 1;
  }
  const report = {
    generated_at: new Date().toISOString(),
    system_dir: systemDir,
    sim_version: simVersion,
    exported: matches.length,
    written,
    unchanged,
    skipped_unverified: skipped.length,
    unregistered_batches: unregistered,
    seasons: seasonSummary,
    final_ratings: Object.fromEntries(
      [...ratings.entries()].map(([k, v]) => [k, v]),
    ),
    warnings,
    errors,
    skipped,
  };
  if (reportPath) await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
  return { report, manifest, matches };
}

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--only-unposted') out.onlyUnposted = true;
    else if (a.startsWith('--')) out[a.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = argv[++i];
  }
  return out;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = parseArgs(process.argv.slice(2));
  if (!args.systemDir || !args.out) {
    console.error('usage: nb-exporter.mjs --system-dir <dir> --out <outbox> [--state <posted.json>] [--only-unposted] [--sim-version <v>] [--report <file>]');
    process.exit(1);
  }
  runExport({
    systemDir: args.systemDir,
    outDir: args.out,
    statePath: args.state ?? null,
    onlyUnposted: !!args.onlyUnposted,
    simVersion: args.simVersion ?? DEFAULT_SIM_VERSION,
    ...(args.seasonMap ? { seasonRegistry: JSON.parse(await readFile(args.seasonMap, 'utf8')) } : {}),
    reportPath: args.report ?? join(args.out, 'export-report.json'),
  })
    .then(({ report }) => {
      console.log(
        `exported ${report.exported} matches (${report.written} written, ${report.unchanged} unchanged), ` +
          `skipped ${report.skipped_unverified} unverified, unregistered batches: ${report.unregistered_batches.join(', ') || 'none'}, ` +
          `errors ${report.errors.length}, warnings ${report.warnings.length}`,
      );
      process.exit(report.errors.length ? 2 : 0);
    })
    .catch((e) => {
      console.error(`exporter hard fail: ${e.message}`);
      process.exit(1);
    });
}
