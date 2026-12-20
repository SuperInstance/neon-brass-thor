#!/usr/bin/env node
// post-result.mjs — Neon Brass poster for the Thor Plane (Node >= 20, zero deps).
//
// Implements the Thor poster contract (PLANE-CONTRACT.md in thor-arena)
// for the neon-brass tenant:
//   node post-result.mjs <result.json> <replay.json>
//   node post-result.mjs --flush-spool
//   node post-result.mjs --dry-run <result.json> <replay.json>
//
// Behaviour mirrors the Arena poster (thor/post-result.mjs):
//   - SHA-256 over the exact replay bytes; sent as x-replay-sha256 and
//     stamped into the match payload (computed hash is authoritative).
//   - POSTs replay then match to
//       <NB_CF_URL>/api/neon-brass/ingest/replay/<match_id>
//       <NB_CF_URL>/api/neon-brass/ingest/match
//     with `Authorization: Bearer <secret>`.
//   - 3 attempts, exponential backoff, on 5xx/network. 4xx hard-fails,
//     except 409 on the match POST (replay missing/sha disagreement),
//     which triggers one replay re-post + one match retry.
//   - Transient failures spool to
//       ~/.local/state/neon-brass-plane/spool/<match_id>/{result.json,replay.jsonl,error.json}
//     and exit 2. --flush-spool retries and clears on success.
//   - Exit codes: 0 ok · 2 spooled · 1 hard fail.
//
// Secret handling (per-tenant ruling, slice 1b): the Neon Brass ingest
// secret lives in ~/.config/thor-plane/neon-brass-ingest-secret (chmod
// 600, written plane-side during provisioning). It is read from that file
// (or NB_INGEST_SECRET env for tests) and is never printed, logged, or
// written to the spool. The Arena secret does not authorize these posts.
//
// Config (env > defaults):
//   NB_CF_URL            Worker base URL (default production workers.dev)
//   NB_INGEST_SECRET     test override; production reads the secret file
//   NB_SECRET_FILE       secret file path override
//   NB_SPOOL_DIR         spool directory override
//   NB_BACKOFF_MS        base backoff ms (default 500)
//   NB_TIMEOUT_MS        per-request timeout ms (default 15000)

import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const EXIT_OK = 0;
const EXIT_HARD_FAIL = 1;
const EXIT_SPOOLED = 2;
const MAX_ATTEMPTS = 3;
const GAME = 'neon-brass';
const DEFAULT_URL = 'https://thor-plane.casey-digennaro.workers.dev';

export async function loadConfig() {
  const secretFile =
    process.env.NB_SECRET_FILE ||
    join(homedir(), '.config', 'thor-plane', 'neon-brass-ingest-secret');
  let secret = process.env.NB_INGEST_SECRET || '';
  if (!secret && existsSync(secretFile)) {
    secret = (await readFile(secretFile, 'utf8')).trim();
  }
  return {
    baseUrl: (process.env.NB_CF_URL || DEFAULT_URL).replace(/\/+$/, ''),
    secret,
    secretFile,
    spoolDir:
      process.env.NB_SPOOL_DIR ||
      join(homedir(), '.local', 'state', 'neon-brass-plane', 'spool'),
    backoffMs: Number(process.env.NB_BACKOFF_MS || 500),
    timeoutMs: Number(process.env.NB_TIMEOUT_MS || 15000),
  };
}

export function sha256Hex(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function httpPost(cfg, url, { headers, body }) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), cfg.timeoutMs);
  try {
    const res = await fetch(url, { method: 'POST', headers, body, signal: controller.signal });
    const bodyText = await res.text().catch(() => '');
    return { status: res.status, bodyText };
  } finally {
    clearTimeout(timer);
  }
}

function classify(status, stage) {
  if (status >= 200 && status < 300) return 'ok';
  if (status === 409 && stage === 'match') return 'replay-missing';
  if (status >= 500 && status < 600) return 'transient';
  return 'hard';
}

async function postWithRetry(cfg, stage, url, headers, body) {
  let last = { kind: 'transient', status: 0, attempts: 0, detail: 'no attempt' };
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
    try {
      const { status, bodyText } = await httpPost(cfg, url, { headers, body });
      const kind = classify(status, stage);
      last = {
        kind,
        status,
        attempts: attempt,
        detail: `HTTP ${status}${bodyText ? `: ${bodyText.slice(0, 200)}` : ''}`,
      };
      if (kind !== 'transient') return last;
    } catch (err) {
      last = {
        kind: 'transient',
        status: 0,
        attempts: attempt,
        detail: `network error: ${err?.message ?? String(err)}`,
      };
    }
    if (attempt < MAX_ATTEMPTS) await sleep(cfg.backoffMs * 2 ** (attempt - 1));
  }
  return last;
}

const replayUrl = (cfg, matchId) =>
  `${cfg.baseUrl}/api/${GAME}/ingest/replay/${encodeURIComponent(matchId)}`;
const matchUrl = (cfg) => `${cfg.baseUrl}/api/${GAME}/ingest/match`;
const authHeaders = (cfg, extra = {}) => ({ Authorization: `Bearer ${cfg.secret}`, ...extra });

export async function postMatch(cfg, result, replayBuf) {
  const replaySha = sha256Hex(replayBuf);
  const matchId = result.match_id;
  const replayOutcome = await postWithRetry(
    cfg,
    'replay',
    replayUrl(cfg, matchId),
    authHeaders(cfg, { 'content-type': 'application/x-ndjson', 'x-replay-sha256': replaySha }),
    replayBuf,
  );
  if (replayOutcome.kind !== 'ok') return { ...replayOutcome, stage: 'replay', replaySha };

  const payload = { ...result, replay_sha256: replaySha };
  const matchBody = JSON.stringify(payload);
  let matchOutcome = await postWithRetry(
    cfg,
    'match',
    matchUrl(cfg),
    authHeaders(cfg, { 'content-type': 'application/json' }),
    matchBody,
  );
  if (matchOutcome.kind === 'replay-missing') {
    const repost = await postWithRetry(
      cfg,
      'replay',
      replayUrl(cfg, matchId),
      authHeaders(cfg, { 'content-type': 'application/x-ndjson', 'x-replay-sha256': replaySha }),
      replayBuf,
    );
    if (repost.kind !== 'ok') return { ...repost, stage: 'replay-repost', replaySha };
    matchOutcome = await postWithRetry(
      cfg,
      'match',
      matchUrl(cfg),
      authHeaders(cfg, { 'content-type': 'application/json' }),
      matchBody,
    );
    if (matchOutcome.kind === 'replay-missing') {
      return { ...matchOutcome, kind: 'hard', stage: 'match', replaySha };
    }
  }
  return { ...matchOutcome, stage: 'match', replaySha };
}

export async function spool(cfg, result, replayBuf, outcome) {
  const dir = join(cfg.spoolDir, result.match_id);
  await mkdir(dir, { recursive: true });
  const payload = { ...result, replay_sha256: outcome.replaySha };
  await writeFile(join(dir, 'result.json'), JSON.stringify(payload, null, 2) + '\n');
  await writeFile(join(dir, 'replay.jsonl'), replayBuf);
  await writeFile(
    join(dir, 'error.json'),
    JSON.stringify(
      {
        match_id: result.match_id,
        stage: outcome.stage,
        status: outcome.status,
        attempts: outcome.attempts,
        detail: outcome.detail,
        replay_sha256: outcome.replaySha,
        spooled_at: new Date().toISOString(),
      },
      null,
      2,
    ) + '\n',
  );
  return dir;
}

function validateResult(result) {
  if (!result || typeof result !== 'object') return 'result JSON is not an object';
  if (!result.match_id || typeof result.match_id !== 'string') return 'result JSON missing string match_id';
  if (!Array.isArray(result.participants) || result.participants.length === 0)
    return 'result JSON missing participants array';
  return null;
}

export async function postFiles(cfg, resultPath, replayPath, { dryRun = false } = {}) {
  const result = JSON.parse(await readFile(resultPath, 'utf8'));
  const problem = validateResult(result);
  if (problem) throw new Error(problem);
  const replayBuf = await readFile(replayPath);
  const replaySha = sha256Hex(replayBuf);
  if (dryRun) {
    const payload = { ...result, replay_sha256: replaySha };
    console.log(
      [
        'DRY RUN — no requests will be sent',
        '',
        `POST ${replayUrl(cfg, result.match_id)}`,
        '  Authorization: Bearer <redacted>',
        '  content-type: application/x-ndjson',
        `  x-replay-sha256: ${replaySha}`,
        `  body: <${replayBuf.length} bytes of replay>`,
        '',
        `POST ${matchUrl(cfg)}`,
        '  Authorization: Bearer <redacted>',
        '  content-type: application/json',
        '  body:',
        JSON.stringify(payload, null, 2).split('\n').map((l) => `  ${l}`).join('\n'),
      ].join('\n'),
    );
    return { kind: 'ok', stage: 'dry-run', replaySha };
  }
  if (!cfg.secret) {
    throw new Error(`ingest secret not available (secret file: ${cfg.secretFile})`);
  }
  const outcome = await postMatch(cfg, result, replayBuf);
  if (outcome.kind === 'transient') {
    const dir = await spool(cfg, result, replayBuf, outcome);
    return { ...outcome, spooledTo: dir };
  }
  return outcome;
}

export async function flushSpool(cfg) {
  if (!existsSync(cfg.spoolDir)) return { flushed: 0, remaining: 0, hard: 0 };
  const entries = await readdir(cfg.spoolDir, { withFileTypes: true });
  let flushed = 0;
  let remaining = 0;
  let hard = 0;
  for (const e of entries) {
    if (!e.isDirectory()) continue;
    const dir = join(cfg.spoolDir, e.name);
    try {
      const result = JSON.parse(await readFile(join(dir, 'result.json'), 'utf8'));
      const replayBuf = await readFile(join(dir, 'replay.jsonl'));
      const outcome = await postMatch(cfg, result, replayBuf);
      if (outcome.kind === 'ok') {
        await rm(dir, { recursive: true, force: true });
        flushed += 1;
      } else if (outcome.kind === 'transient') {
        remaining += 1;
      } else {
        hard += 1;
        console.error(`spool hard fail ${e.name}: ${outcome.detail}`);
      }
    } catch (err) {
      hard += 1;
      console.error(`spool item ${e.name} unreadable: ${err.message}`);
    }
  }
  return { flushed, remaining, hard };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const argv = process.argv.slice(2);
  const dryRun = argv.includes('--dry-run');
  const flush = argv.includes('--flush-spool');
  const positional = argv.filter((a) => !a.startsWith('--'));
  loadConfig()
    .then(async (cfg) => {
      if (flush) {
        const r = await flushSpool(cfg);
        console.log(`spool flush: ${r.flushed} flushed, ${r.remaining} remaining, ${r.hard} hard`);
        process.exit(r.hard ? EXIT_HARD_FAIL : r.remaining ? EXIT_SPOOLED : EXIT_OK);
      }
      if (positional.length !== 2) {
        console.error('usage: post-result.mjs [--dry-run] <result.json> <replay.json> | --flush-spool');
        process.exit(EXIT_HARD_FAIL);
      }
      const outcome = await postFiles(cfg, positional[0], positional[1], { dryRun });
      if (outcome.kind === 'ok') {
        console.log(`posted ${positional[0]} (replay sha256 ${outcome.replaySha})`);
        process.exit(EXIT_OK);
      }
      if (outcome.kind === 'transient') {
        console.error(`spooled ${outcome.spooledTo}: ${outcome.detail}`);
        process.exit(EXIT_SPOOLED);
      }
      console.error(`hard fail at ${outcome.stage}: ${outcome.detail}`);
      process.exit(EXIT_HARD_FAIL);
    })
    .catch((e) => {
      console.error(`poster hard fail: ${e.message}`);
      process.exit(EXIT_HARD_FAIL);
    });
}
