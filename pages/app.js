// Neon Brass spectate shell — live data from the Thor Plane via the
// same-origin /api proxy (Pages Function). Read-only; no secrets here.
const PLANE = 'https://thor-plane.casey-digennaro.workers.dev';

const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function getJson(path) {
  const res = await fetch(path, { headers: { accept: 'application/json' } });
  if (!res.ok) throw new Error(`${path} -> HTTP ${res.status}`);
  return res.json();
}

function fmtDate(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? esc(iso) : d.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' });
}

function fmtTime(iso) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleTimeString('en-GB', { timeStyle: 'medium' });
}

async function renderLadder() {
  const tbody = document.querySelector('#ladder-table tbody');
  const seasonLine = document.querySelector('#season-line');
  try {
    const data = await getJson('/api/neon-brass/ladder');
    const season = data.season ?? {};
    seasonLine.textContent = `${season.name ?? season.season_id ?? 'Season'} · ruleset ${season.ruleset_version ?? ''} · ${data.standings?.length ?? 0} bots`;
    tbody.innerHTML = (data.standings ?? [])
      .map(
        (s, i) => `<tr>
          <td>${i + 1}</td>
          <td><a href="${PLANE}/neon-brass/bots/${encodeURIComponent(s.bot_id)}">${esc(s.name)}</a></td>
          <td class="num"><strong>${esc(s.rating)}</strong></td>
          <td class="num">${esc(s.rd)}</td>
          <td class="num">${esc(s.wins)}</td>
          <td class="num">${esc(s.matches)}</td>
          <td class="mono small">${esc(s.version)}</td>
        </tr>`,
      )
      .join('') || '<tr><td colspan="7" class="muted">No standings yet.</td></tr>';
  } catch (e) {
    seasonLine.textContent = 'Ladder unavailable right now.';
    tbody.innerHTML = `<tr><td colspan="7" class="muted">Could not load the ladder (${esc(e.message)}). The plane page has the same data: <a href="${PLANE}/neon-brass/">open it</a>.</td></tr>`;
  }
}

async function renderHighlights() {
  const wrap = document.querySelector('#highlight-cards');
  const meta = document.querySelector('#highlights-meta');
  try {
    const data = await getJson('highlights.json');
    meta.textContent = `${data.highlights.length} highlights from ${data.matches_considered} matches · generated ${fmtDate(data.generated_at)}`;
    wrap.innerHTML = data.highlights
      .map(
        (h) => `<article class="card">
          <h3>${esc(h.title)}</h3>
          <p>${esc(h.blurb)}</p>
          <p class="muted small">${esc(h.season_id)} · ${fmtDate(h.played_at)}${h.ticks ? ` · ${Number(h.ticks).toLocaleString('en-GB')} ticks` : ''}</p>
          <p class="card-links"><a href="${esc(h.match_url)}">Match page</a> · <a href="${esc(h.replay_url)}">Replay ↓</a></p>
          <p class="mono tiny muted">sha256 ${esc(String(h.replay_sha256).slice(0, 16))}…</p>
        </article>`,
      )
      .join('');
  } catch (e) {
    wrap.innerHTML = `<p class="muted">Highlights unavailable (${esc(e.message)}).</p>`;
  }
}

// Recent matches: live from the plane's matches-list API
// (GET /api/<game>/matches, PLANE-CONTRACT maintenance round 1).
// Smoke fixtures are excluded by the API unless explicitly requested.
let recentSeason = '';

function matchRow(m) {
  const parts = [...(m.participants ?? [])].sort((a, b) => (a.placement ?? 99) - (b.placement ?? 99));
  const nameOf = (p) => esc(p.name ?? String(p.bot_id ?? '').replace(/^neon:/, ''));
  const vs =
    parts.map((p) => (p.bot_id === m.winner_bot_id ? `<strong>${nameOf(p)}</strong>` : nameOf(p))).join(' vs ') ||
    esc(m.match_id);
  const winner = m.winner_bot_id ? `winner: ${esc(m.winner_bot_id.replace(/^neon:/, ''))}` : 'draw';
  const ratings = parts
    .filter((p) => p.rating_after != null)
    .map((p) => `${nameOf(p)} ${esc(p.rating_after)}`)
    .join(' · ');
  const replayUrl = m.replay_url ? (m.replay_url.startsWith('http') ? m.replay_url : PLANE + m.replay_url) : '';
  const matchUrl = `${PLANE}/neon-brass/matches/${encodeURIComponent(m.match_id)}`;
  return `<article class="match-row">
    <div class="match-main">
      <p class="match-title">${vs}</p>
      <p class="muted small">${esc(m.map_family ?? '')} · ${esc(m.season_id ?? '')} · ${fmtDate(m.played_at)} · ${winner}${ratings ? ` · ratings ${ratings}` : ''}</p>
      <p class="mono tiny muted hash-line">replay sha256 ${esc(String(m.replay_sha256 ?? '').slice(0, 16))}… · final hash ${esc(m.final_state_hash ?? '')}</p>
    </div>
    <p class="card-links"><a href="${esc(matchUrl)}">Match</a>${replayUrl ? ` · <a href="${esc(replayUrl)}">Replay ↓</a>` : ''}</p>
  </article>`;
}

async function renderRecent() {
  const wrap = document.querySelector('#recent-list');
  const meta = document.querySelector('#recent-meta');
  const q = new URLSearchParams({ limit: '20' });
  if (recentSeason) q.set('season', recentSeason);
  try {
    const data = await getJson(`/api/neon-brass/matches?${q}`);
    const list = data.matches ?? [];
    meta.textContent = `Live from the plane · ${list.length} match${list.length === 1 ? '' : 'es'}${recentSeason ? ` in ${recentSeason}` : ''} · updated ${fmtTime(data.generated_at)}`;
    wrap.innerHTML = list.length
      ? list.map(matchRow).join('')
      : '<p class="muted">No matches in this season yet.</p>';
  } catch (e) {
    meta.textContent = 'Live results unavailable right now.';
    wrap.innerHTML = `<p class="muted">Recent matches unavailable (${esc(e.message)}). See the <a href="${PLANE}/neon-brass/">plane ladder</a>.</p>`;
  }
}

function wireSeasonFilter() {
  const buttons = document.querySelectorAll('.chip[data-season]');
  buttons.forEach((btn) => {
    btn.addEventListener('click', () => {
      recentSeason = btn.dataset.season ?? '';
      buttons.forEach((b) => b.classList.toggle('is-active', b === btn));
      document.querySelector('#recent-list').innerHTML = '<p class="muted">Loading matches…</p>';
      renderRecent();
    });
  });
}

async function renderStats() {
  const el = document.querySelector('#stats-line');
  try {
    const s = await getJson('/api/neon-brass/stats');
    el.textContent = `${s.matches} matches · ${s.replays} replays · ${s.bots} bots on the plane`;
  } catch {
    el.textContent = 'plane stats unavailable';
  }
}

function refreshLive() {
  renderLadder();
  renderRecent();
  renderStats();
}

wireSeasonFilter();
renderHighlights();
refreshLive();
// Spectate surface: keep the live sections current without a reload.
setInterval(refreshLive, 60_000);
