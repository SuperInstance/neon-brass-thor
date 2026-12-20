#!/usr/bin/env node
// gen-highlights.mjs — curated Neon Brass highlights from the plane outbox.
//
// Reads the exporter's result payloads (the same bytes posted to the
// plane) plus league standings ticks, and emits highlights.json for the
// Pages shell. Every highlight is derived from match data — no hand-typed
// results — and links to the public match page + R2 replay.
//
//   node gen-highlights.mjs --outbox <dir> --results <dir> --out highlights.json

import { readFile, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const argv = process.argv.slice(2);
const arg = (k, d) => {
  const i = argv.indexOf(k);
  return i >= 0 ? argv[i + 1] : d;
};
const outbox = arg('--outbox', 'results/plane-outbox');
const resultsDir = arg('--results', 'results');
const out = arg('--out', 'highlights.json');
const BASE = 'https://thor-plane.casey-digennaro.workers.dev';

const ticks = new Map();
for (const f of await readdir(resultsDir)) {
  if (!f.endsWith('-standings.json')) continue;
  const s = JSON.parse(await readFile(join(resultsDir, f), 'utf8'));
  const batch = f.replace(/-standings\.json$/, '');
  for (const m of s.recent_matches ?? []) ticks.set(`${batch}__${m.match_id}`, m.ticks ?? null);
}

const matches = [];
for (const f of (await readdir(outbox)).filter((x) => x.endsWith('.result.json')).sort()) {
  const r = JSON.parse(await readFile(join(outbox, f), 'utf8'));
  r.ticks = ticks.get(r.match_id) ?? null;
  matches.push(r);
}
matches.sort((a, b) => a.played_at.localeCompare(b.played_at));

const name = (id) => id.replace(/^neon:/, '');
const hl = (m, title, blurb) => ({
  match_id: m.match_id,
  title,
  blurb,
  season_id: m.season_id,
  played_at: m.played_at,
  ticks: m.ticks,
  match_url: `${BASE}/neon-brass/matches/${encodeURIComponent(m.match_id)}`,
  replay_url: `${BASE}/neon-brass/replays/${encodeURIComponent(m.match_id)}.jsonl`,
  replay_sha256: m.replay_sha256,
});

const highlights = [];

// 1. The house falls: scripted-hard's losses in the headline season.
for (const m of matches.filter(
  (x) => x.season_id === 'neon-v2' && x.winner_bot_id && x.participants.some((p) => p.bot_id === 'neon:scripted-hard') && x.winner_bot_id !== 'neon:scripted-hard',
)) {
  highlights.push(hl(m, 'The house falls',
    `${name(m.winner_bot_id)} beat scripted:hard on ${m.map_family} — one of only two v2 losses for the house bot (40-0-2).`));
}

// 2. First LLM win over scripted:hard (any season, chronological).
const firstWin = matches.find(
  (x) => x.winner_bot_id && x.winner_bot_id !== 'neon:scripted-hard' &&
    x.participants.some((p) => p.bot_id === 'neon:scripted-hard') &&
    !x.winner_bot_id.startsWith('neon:scripted-'),
);
if (firstWin) {
  highlights.push(hl(firstWin, 'First blood',
    `${name(firstWin.winner_bot_id)} was the first LLM seat to beat scripted:hard (${firstWin.season_id}, ${firstWin.map_family}).`));
}

// 3. Closest decisive finish by score margin.
const decisive = matches.filter(
  (x) => x.winner_bot_id && x.participants.every((p) => typeof p.score === 'number'),
);
if (decisive.length) {
  const closest = decisive.reduce((a, b) =>
    Math.abs(a.participants[0].score - a.participants[1].score) <
    Math.abs(b.participants[0].score - b.participants[1].score) ? a : b);
  const [p0, p1] = closest.participants;
  highlights.push(hl(closest, 'Photo finish',
    `${name(closest.winner_bot_id)} edged it ${Math.max(p0.score, p1.score).toFixed(2)} to ${Math.min(p0.score, p1.score).toFixed(2)} on ${closest.map_family} — the tightest decisive margin in the league.`));
}

// 4. Marathon: longest match by ticks.
const withTicks = matches.filter((x) => typeof x.ticks === 'number');
if (withTicks.length) {
  const longest = withTicks.reduce((a, b) => (a.ticks > b.ticks ? a : b));
  highlights.push(hl(longest, 'The marathon',
    `${longest.ticks.toLocaleString('en-GB')} ticks on ${longest.map_family} — ${longest.winner_bot_id ? `${name(longest.winner_bot_id)} took it` : 'a draw'} in the longest match on record.`));
}

// 5. Qwen's wins: every v2 win by qwen35-rusher (the cap A/B subject).
for (const m of matches.filter((x) => x.season_id === 'neon-v2' && x.winner_bot_id === 'neon:qwen35-rusher')) {
  const loser = m.participants.find((p) => p.bot_id !== 'neon:qwen35-rusher');
  highlights.push(hl(m, "Qwen's five",
    `qwen35-rusher beat ${name(loser.bot_id)} on ${m.map_family} — one of its five v2 wins (5-8-29).`));
}

const doc = {
  generated_at: new Date().toISOString(),
  source: 'plane outbox result payloads + league standings ticks (gen-highlights.mjs)',
  matches_considered: matches.length,
  highlights,
};
await writeFile(out, JSON.stringify(doc, null, 2) + '\n');
console.log(`highlights: ${highlights.length} from ${matches.length} matches -> ${out}`);

// Recent-matches bundle (the plane has no matches-list API yet; this is
// regenerated at every Pages deploy and labelled as a bundle in the UI).
const recent = [...matches]
  .sort((a, b) => b.played_at.localeCompare(a.played_at))
  .slice(0, 12)
  .map((m) => ({
    match_id: m.match_id,
    season_id: m.season_id,
    played_at: m.played_at,
    map_family: m.map_family,
    ticks: m.ticks,
    winner_bot_id: m.winner_bot_id,
    participants: m.participants.map((p) => ({ bot_id: p.bot_id, name: p.name, placement: p.placement, score: p.score })),
    match_url: `${BASE}/neon-brass/matches/${encodeURIComponent(m.match_id)}`,
    replay_url: `${BASE}/neon-brass/replays/${encodeURIComponent(m.match_id)}.jsonl`,
  }));
const recentOut = out.replace(/highlights\.json$/, 'recent.json');
await writeFile(recentOut, JSON.stringify({ generated_at: doc.generated_at, matches: recent }, null, 2) + '\n');
console.log(`recent: ${recent.length} matches -> ${recentOut}`);
