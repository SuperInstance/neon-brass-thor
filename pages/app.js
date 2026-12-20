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

async function renderRecent() {
  const wrap = document.querySelector('#recent-list');
  try {
    // Bundled at deploy (the plane exposes no matches-list API yet);
    // the ladder above is live.
    const data = await getJson('recent.json');
    const list = data.matches ?? [];
    if (!list.length) {
      wrap.innerHTML = '<p class="muted">No matches yet.</p>';
      return;
    }
    wrap.innerHTML = list
      .map((m) => {
        const parts = m.participants ?? [];
        const vs = parts.map((p) => esc(p.name ?? p.bot_id)).join(' vs ');
        const winner = m.winner_bot_id ? `winner: ${esc(m.winner_bot_id.replace(/^neon:/, ''))}` : 'draw';
        return `<article class="match-row">
          <div>
            <p class="match-title">${vs}</p>
            <p class="muted small">${esc(m.map_family ?? '')} · ${fmtDate(m.played_at)} · ${winner}</p>
          </div>
          <p class="card-links"><a href="${esc(m.match_url)}">Match</a> · <a href="${esc(m.replay_url)}">Replay ↓</a></p>
        </article>`;
      })
      .join('');
  } catch (e) {
    wrap.innerHTML = `<p class="muted">Recent matches unavailable (${esc(e.message)}). See the <a href="${PLANE}/neon-brass/">plane ladder</a>.</p>`;
  }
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

renderLadder();
renderHighlights();
renderRecent();
renderStats();
