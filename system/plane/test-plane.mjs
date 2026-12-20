#!/usr/bin/env node
// test-plane.mjs — Neon Brass plane tooling proof (stub Worker E2E).
//
// Builds a synthetic fixture league store (2 batches, 5 matches incl. a
// draw and one unverified match), then proves:
//   1. exporter emits CONTRACT shapes; unverified matches are skipped;
//      unregistered batches are reported, not exported.
//   2. re-export is byte-identical (idempotency + Glicko determinism).
//   3. poster against a stub Worker implementing PLANE-CONTRACT ingest
//      semantics: happy path, dedup on re-post, wrong secret 401,
//      arena secret 401 (per-tenant isolation), tampered replay 422,
//      unknown season 409, replay-first ordering 409, hash conflict 409.
//   4. driver sync: posts all, state recorded; second sync posts nothing;
//      501 tenant response -> exit 2 pending, not hard fail.
//   5. trait-sync dry-run payload shape from a fixture pmar_state.json.
//
// The stub Worker is test scaffolding implementing the documented
// contract semantics; the live Worker is the authority (playtest vs
// production happens in docs/SLICE-1B.md after the tenant flip).
//
//   node test-plane.mjs            (exit 0 = all pass)

import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { glicko2, runExport, SEASON_REGISTRY } from './nb-exporter.mjs';
import { loadConfig, postFiles } from './post-result.mjs';
import { syncOnce } from './export-and-post.mjs';
import { collectPayloads } from './trait-sync.mjs';

let pass = 0;
let fail = 0;
function check(name, cond, extra = '') {
  if (cond) {
    pass += 1;
    console.log(`  PASS ${name}`);
  } else {
    fail += 1;
    console.log(`  FAIL ${name} ${extra}`);
  }
}

const sha = (buf) => createHash('sha256').update(buf).digest('hex');

// ---------------------------------------------------------------- fixture
function replayJson({ matchId, ruleset, seed, winner, p0, p1, hashHex }) {
  return {
    v: 1,
    config: {
      max_ticks: 12000,
      time_mode: 'fast',
      speed: 1,
      fixed_latency_ticks: 0,
      headless: true,
      ruleset,
      seed,
      match_id: matchId,
      players: [
        { faction: 'hackers', controller: p0 },
        { faction: 'suits', controller: p1 },
      ],
    },
    actions: [{ tick: 30, player: 0, cmd: { type: 'noop' } }],
    final_hash: parseInt(hashHex, 16),
    final_hash_hex: hashHex,
    ticks: 5000,
    winner,
    checkpoints: {},
    map_name: 'district_two',
  };
}

const LLM = (profile, model) => ({
  type: 'llm', backend: 'ollama', model, profile, strategy: 'test', max_think_ms: 20000,
});
const SCRIPTED = (level) => ({ type: 'scripted', level });

async function buildFixture(root) {
  const sys = join(root, 'system');
  const batches = join(sys, 'results', 'batches');
  await mkdir(join(sys, 'profiles'), { recursive: true });
  await writeFile(join(sys, 'profiles', 'alpha-bot.md'), '---\nname: alpha-bot\n---\nRush.\n');
  await writeFile(join(sys, 'profiles', 'beta-bot.md'), '---\nname: beta-bot\n---\nTurtle.\n');

  const mk = async (batch, m) => {
    const dir = join(batches, batch, 'replays');
    await mkdir(dir, { recursive: true });
    const replay = replayJson(m);
    const replayPath = join(dir, `${m.matchId}.replay.json`);
    await writeFile(replayPath, JSON.stringify(replay));
    const tracePath = join(batches, batch, `${m.matchId}.jsonl`);
    await writeFile(
      tracePath,
      JSON.stringify({ type: 'match_start', match_id: m.matchId }) + '\n' +
        JSON.stringify({ type: 'match_end', winner: m.winner, final_hash_hex: m.hashHex, returns: m.returns }) + '\n',
    );
    return {
      match_id: m.matchId,
      seats: m.seats,
      winner: m.winner,
      ticks: 5000,
      status: 'ok',
      final_hash_hex: m.hashHex,
      trace: tracePath,
      replay: replayPath,
      verified: m.verified,
    };
  };

  const b1 = 'league-20261219-a';
  const m1 = await mk(b1, { matchId: 'alpha-bot_vs_beta-bot__hs__s1', ruleset: 'v1', seed: 1, winner: 0, p0: LLM('alpha-bot', 'model-a'), p1: LLM('beta-bot', 'model-b'), hashHex: '00000000000000a1', returns: [2.5, -1.0], seats: ['profile:alpha-bot', 'profile:beta-bot'], verified: true });
  const m2 = await mk(b1, { matchId: 'alpha-bot_vs_scripted-hard__sh__s1', ruleset: 'v1', seed: 1, winner: 2, p0: LLM('alpha-bot', 'model-a'), p1: SCRIPTED('hard'), hashHex: '00000000000000a2', returns: [0.1, 0.1], seats: ['profile:alpha-bot', 'scripted:hard'], verified: true });
  const m3 = await mk(b1, { matchId: 'beta-bot_vs_scripted-hard__hs__s1', ruleset: 'v1', seed: 1, winner: 1, p0: LLM('beta-bot', 'model-b'), p1: SCRIPTED('hard'), hashHex: '00000000000000a3', returns: [-2.0, 3.0], seats: ['profile:beta-bot', 'scripted:hard'], verified: false });

  const b2 = 'league-20261219-b';
  const m4 = await mk(b2, { matchId: 'alpha-bot_vs_beta-bot__hs__s1', ruleset: 'v2', seed: 1, winner: 1, p0: LLM('alpha-bot', 'model-a'), p1: LLM('beta-bot', 'model-b'), hashHex: '00000000000000b1', returns: [-1.5, 2.0], seats: ['profile:alpha-bot', 'profile:beta-bot'], verified: true });
  const m5 = await mk(b2, { matchId: 'beta-bot_vs_alpha-bot__sh__s2', ruleset: 'v2', seed: 2, winner: 0, p0: LLM('beta-bot', 'model-b'), p1: LLM('alpha-bot', 'model-a'), hashHex: '00000000000000b2', returns: [1.0, -0.5], seats: ['profile:beta-bot', 'profile:alpha-bot'], verified: true });

  const standings = (batchId, ruleset, matches, table) => ({
    standings: table,
    recent_matches: matches,
    verify: { checked: matches.length, passed: matches.filter((m) => m.verified).length },
    batch_id: batchId,
    ruleset,
    max_ticks: 12000,
  });
  await writeFile(
    join(sys, 'results', `${b1}-standings.json`),
    JSON.stringify(standings(b1, 'v1', [m1, m2, m3], [
      { seat: 'profile:alpha-bot', wins: 1, draws: 1, losses: 0 },
      { seat: 'profile:beta-bot', wins: 0, draws: 0, losses: 1 },
      { seat: 'scripted:hard', wins: 0, draws: 1, losses: 0 },
    ])),
  );
  await writeFile(
    join(sys, 'results', `${b2}-standings.json`),
    JSON.stringify(standings(b2, 'v2', [m4, m5], [
      { seat: 'profile:alpha-bot', wins: 0, draws: 0, losses: 2 },
      { seat: 'profile:beta-bot', wins: 2, draws: 0, losses: 0 },
    ])),
  );
  // Unregistered batch: must be reported, not exported.
  await writeFile(
    join(sys, 'results', 'mystery-standings.json'),
    JSON.stringify(standings('mystery', 'v2', [], [])),
  );
  // PM-AR fixture: one match with the adaptive bot + its state file.
  const pm = await mk('pmar-fixture', { matchId: 'pmar-alpha-adaptive_vs_beta-bot__hs__s1', ruleset: 'v2', seed: 7, winner: 0, p0: LLM('pmar-alpha-adaptive', 'model-a'), p1: LLM('beta-bot', 'model-b'), hashHex: '00000000000000c1', returns: [3.0, -2.0], seats: ['profile:pmar-alpha-adaptive', 'profile:beta-bot'], verified: true });
  await writeFile(
    join(sys, 'results', 'pmar-fixture-standings.json'),
    JSON.stringify(standings('pmar-fixture', 'v2', [pm], [
      { seat: 'profile:pmar-alpha-adaptive', wins: 1, draws: 0, losses: 0 },
      { seat: 'profile:beta-bot', wins: 0, draws: 0, losses: 1 },
    ])),
  );
  const pmarDir = join(batches, 'pmar-fixture');
  await mkdir(pmarDir, { recursive: true });
  await writeFile(
    join(pmarDir, 'pmar_state.json'),
    JSON.stringify({
      user_id: 'pmar-alpha-adaptive',
      ledger_version: 3,
      weights: { rusher: 0.5, turtle: 0.5 },
      traits: { 'opp-rushes': { posterior_weight: 0.8 } },
      opponent_posterior: { rusher: 0.8 },
      budget: { max_kl_from_prior: 0.3 },
      degraded: false,
      updated: '2026-12-20T00:00:00Z',
    }),
  );
  return sys;
}

// ------------------------------------------------------------- stub Worker
function startStub({ secrets, seasons, tenantEnabled = true }) {
  const db = { replays: new Map(), matches: new Map(), log: [] };
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, 'http://stub');
    const parts = url.pathname.split('/').filter(Boolean);
    const send = (status, obj) => {
      res.writeHead(status, { 'content-type': 'application/json' });
      res.end(JSON.stringify(obj));
    };
    if (!tenantEnabled) return send(501, { ok: false, error: 'tenant_not_onboarded' });
    const game = parts[1];
    const authed = req.headers.authorization === `Bearer ${secrets[game]}`;
    const body = await new Promise((resolve) => {
      const chunks = [];
      req.on('data', (c) => chunks.push(c));
      req.on('end', () => resolve(Buffer.concat(chunks)));
    });
    if (parts[2] === 'ingest' && parts[3] === 'replay') {
      if (!authed) return send(401, { ok: false, error: 'unauthorized' });
      const matchId = decodeURIComponent(parts[4]);
      const claimed = req.headers['x-replay-sha256'];
      const actual = sha(body);
      if (claimed !== actual) return send(422, { ok: false, error: 'sha256 mismatch' });
      const prev = db.replays.get(matchId);
      if (prev && prev.sha256 !== actual) return send(409, { ok: false, error: 'conflict' });
      if (prev) return send(200, { ok: true, dedup: true });
      db.replays.set(matchId, { sha256: actual, bytes: body.length });
      return send(200, { ok: true, dedup: false });
    }
    if (parts[2] === 'ingest' && parts[3] === 'match') {
      if (!authed) return send(401, { ok: false, error: 'unauthorized' });
      const p = JSON.parse(body.toString('utf8'));
      const prev = db.matches.get(p.match_id);
      if (prev) {
        return prev.replay_sha256 === p.replay_sha256 && prev.final_state_hash === p.final_state_hash
          ? send(200, { ok: true, dedup: true })
          : send(409, { ok: false, error: 'different hashes' });
      }
      if (!seasons.has(p.season_id)) return send(409, { ok: false, error: 'unknown season_id' });
      const replay = db.replays.get(p.match_id);
      if (!replay) return send(409, { ok: false, error: 'replay not ingested yet' });
      if (replay.sha256 !== p.replay_sha256) return send(409, { ok: false, error: 'sha mismatch' });
      db.matches.set(p.match_id, p);
      return send(200, { ok: true, dedup: false });
    }
    if (parts[2] === 'stats') {
      return send(200, { ok: true, matches: db.matches.size, replays: db.replays.size });
    }
    return send(404, { ok: false, error: 'not found' });
  });
  return new Promise((resolve) => {
    server.listen(0, '127.0.0.1', () => resolve({ server, db, port: server.address().port }));
  });
}

// ------------------------------------------------------------------- tests
const root = await mkdtemp(join(tmpdir(), 'nb-plane-test-'));
const sys = await buildFixture(root);
const outbox = join(root, 'outbox');
const statePath = join(outbox, 'posted.json');

console.log('exporter:');
const { report, manifest } = await runExport({ systemDir: sys, outDir: outbox, statePath, reportPath: join(outbox, 'export-report.json') });
check('exports 4 verified matches', report.exported === 4, `got ${report.exported}`);
check('skips 1 unverified', report.skipped_unverified === 1);
check('unregistered batch reported', report.unregistered_batches.includes('mystery'));
check('no export errors (W-D-L cross-check clean)', report.errors.length === 0, JSON.stringify(report.errors));
check('seasons split v1=2 v2=2', report.seasons['neon-v1'] === 2 && report.seasons['neon-v2'] === 2, JSON.stringify(report.seasons));

const sample = JSON.parse(await readFile(manifest[0].result_file, 'utf8'));
check('match_id namespaced by batch', sample.match_id.startsWith('league-20261219-'));
check('bot ids neon:-prefixed', sample.participants.every((p) => p.bot_id.startsWith('neon:')));
check('ratings present', sample.participants.every((p) => typeof p.rating_after === 'number' && typeof p.rd_after === 'number'));
const draw = JSON.parse(await readFile(manifest.find((m) => m.match_id.includes('scripted-hard__sh')).result_file, 'utf8'));
check('draw -> winner null, placements 1/1', draw.winner_bot_id === null && draw.participants.every((p) => p.placement === 1));
check('scripted bot slug', draw.participants.some((p) => p.bot_id === 'neon:scripted-hard'));

console.log('idempotency + glicko determinism:');
const before = await readFile(manifest[0].result_file, 'utf8');
const again = await runExport({ systemDir: sys, outDir: outbox, statePath });
const after = await readFile(manifest[0].result_file, 'utf8');
check('re-export byte-identical', before === after);
const g1 = glicko2({ rating: 1200, rd: 350, vol: 0.06 }, { rating: 1200, rd: 350, vol: 0.06 }, 1);
const g2 = glicko2({ rating: 1200, rd: 350, vol: 0.06 }, { rating: 1200, rd: 350, vol: 0.06 }, 1);
check('glicko deterministic + winner gains', JSON.stringify(g1) === JSON.stringify(g2) && g1.rating > 1200, JSON.stringify(g1));

console.log('poster vs stub Worker:');
const stub = await startStub({
  secrets: { 'neon-brass': 'nb-test-secret', arena: 'arena-test-secret' },
  seasons: new Set(['neon-v1', 'neon-v2', 'neon-s0-smoke']),
});
process.env.NB_CF_URL = `http://127.0.0.1:${stub.port}`;
process.env.NB_INGEST_SECRET = 'nb-test-secret';
process.env.NB_SPOOL_DIR = join(root, 'spool');
process.env.NB_BACKOFF_MS = '10';
const cfg = await loadConfig();

const one = manifest[0];
const okPost = await postFiles(cfg, one.result_file, one.replay_file);
check('happy path post ok', okPost.kind === 'ok', JSON.stringify(okPost));
const dedupPost = await postFiles(cfg, one.result_file, one.replay_file);
check('re-post dedups ok', dedupPost.kind === 'ok');

const wrongCfg = { ...cfg, secret: 'wrong' };
const wrong = await postFiles(wrongCfg, manifest[1].result_file, manifest[1].replay_file);
check('wrong secret -> hard 401', wrong.kind === 'hard' && wrong.status === 401, JSON.stringify(wrong));
const arenaCfg = { ...cfg, secret: 'arena-test-secret' };
const arenaTry = await postFiles(arenaCfg, manifest[1].result_file, manifest[1].replay_file);
check('arena secret does NOT authorize neon-brass (per-tenant)', arenaTry.kind === 'hard' && arenaTry.status === 401, JSON.stringify(arenaTry));

// Tampered replay: flip bytes after export; poster recomputes sha so the
// Worker sees a self-consistent but different replay -> match sha conflict
// path: first post tampered replay under a fresh match id via raw fetch.
const tampered = Buffer.from(await readFile(one.replay_file));
tampered[tampered.length - 5] ^= 0xff;
const tamperRes = await fetch(`${cfg.baseUrl}/api/neon-brass/ingest/replay/${encodeURIComponent(one.match_id)}`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${cfg.secret}`, 'x-replay-sha256': 'f'.repeat(64) },
  body: tampered,
});
check('sha header mismatch -> 422', tamperRes.status === 422, `got ${tamperRes.status}`);
const conflictRes = await fetch(`${cfg.baseUrl}/api/neon-brass/ingest/replay/${encodeURIComponent(one.match_id)}`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${cfg.secret}`, 'x-replay-sha256': sha(tampered) },
  body: tampered,
});
check('different replay same id -> 409', conflictRes.status === 409, `got ${conflictRes.status}`);

// Match before replay -> 409 replay-missing handled by poster re-post path:
// post a match whose replay was never sent, via raw fetch.
const orphan = JSON.parse(await readFile(manifest[2].result_file, 'utf8'));
const orphanRes = await fetch(`${cfg.baseUrl}/api/neon-brass/ingest/match`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${cfg.secret}`, 'content-type': 'application/json' },
  body: JSON.stringify(orphan),
});
check('match before replay -> 409', orphanRes.status === 409, `got ${orphanRes.status}`);
const badSeason = { ...orphan, season_id: 'neon-nope' };
await postFiles(cfg, manifest[2].result_file, manifest[2].replay_file); // now replay exists; match posts ok
const badSeasonRes = await fetch(`${cfg.baseUrl}/api/neon-brass/ingest/match`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${cfg.secret}`, 'content-type': 'application/json' },
  body: JSON.stringify({ ...badSeason, match_id: 'league-20261219-b__ghost' }),
});
check('unknown season -> 409', badSeasonRes.status === 409, `got ${badSeasonRes.status}`);

console.log('driver sync:');
const sync1 = await syncOnce({ systemDir: sys, outDir: outbox, statePath, log: () => {} });
check('sync posts remaining, exit 0', sync1.exit === 0, JSON.stringify(sync1));
const stats = await (await fetch(`${cfg.baseUrl}/api/neon-brass/stats`)).json();
check('stub holds 4 matches + 4 replays', stats.matches === 4 && stats.replays === 4, JSON.stringify(stats));
const sync2 = await syncOnce({ systemDir: sys, outDir: outbox, statePath, log: () => {} });
check('second sync posts nothing, exit 0', sync2.exit === 0);
const stats2 = await (await fetch(`${cfg.baseUrl}/api/neon-brass/stats`)).json();
check('no duplicates after re-sync', stats2.matches === 4);

console.log('tenant-not-live handling:');
const stub501 = await startStub({ secrets: {}, seasons: new Set(), tenantEnabled: false });
process.env.NB_CF_URL = `http://127.0.0.1:${stub501.port}`;
const outbox2 = join(root, 'outbox2');
const sync501 = await syncOnce({ systemDir: sys, outDir: outbox2, statePath: join(outbox2, 'posted.json'), log: () => {} });
check('501 -> exit 2 pending (not hard)', sync501.exit === 2, JSON.stringify(sync501));
stub501.server.close();

console.log('trait-sync payload:');
const { payloads } = await collectPayloads(sys);
check('one trait payload collected', payloads.length === 1, JSON.stringify(payloads));
check('payload shape', payloads[0]?.bot_id === 'neon:pmar-alpha-adaptive' && payloads[0]?.version === 'pmar-ledger-3' && payloads[0]?.mixture_weights?.rusher === 0.5);

console.log('PM-AR trait attachment + ruleset guard:');
const pmarOut = join(root, 'outbox-pmar');
const pmarExport = await runExport({
  systemDir: sys,
  outDir: pmarOut,
  seasonRegistry: { ...SEASON_REGISTRY, 'pmar-fixture': 'neon-v2' },
});
const pmarEntry = pmarExport.manifest.find((e) => e.match_id.startsWith('pmar-fixture__'));
const pmarMatch = pmarEntry ? JSON.parse(await readFile(pmarEntry.result_file, 'utf8')) : null;
const pmarPart = pmarMatch?.participants.find((p) => p.bot_id === 'neon:pmar-alpha-adaptive');
check('PM-AR participant carries traits + PM-AR ref version',
  pmarPart?.version === 'pmar-ledger-3' &&
    pmarPart?.trait_hypotheses?.['opp-rushes']?.posterior_weight === 0.8 &&
    pmarPart?.mixture_weights?.rusher === 0.5,
  JSON.stringify(pmarPart));
const betaPart = pmarMatch?.participants.find((p) => p.bot_id === 'neon:beta-bot');
check('non-PM-AR participant carries no trait fields', betaPart && !('trait_hypotheses' in betaPart));
const guardExport = await runExport({
  systemDir: sys,
  outDir: join(root, 'outbox-guard'),
  seasonRegistry: { 'pmar-fixture': 'neon-v1' },
});
check('ruleset guard refuses v2 replay in v1 season',
  guardExport.report.exported === 0 &&
    guardExport.report.errors.some((e) => e.error.includes('ruleset guard')),
  JSON.stringify(guardExport.report.errors));

stub.server.close();
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
