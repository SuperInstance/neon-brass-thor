#!/usr/bin/env python3
"""Patch dashboard/index.html to render per-round standings tables.

Round-2 lane, 2026-12-19. Idempotent.
"""
import pathlib

p = pathlib.Path.home() / "neon-brass-thor/system/dashboard/index.html"
src = p.read_text()
if 'id="rounds"' in src:
    print("already patched")
    raise SystemExit(0)

old_section = """  <section>
    <h2>League standings</h2>
    <div class="scroll"><table id="standings">
      <thead><tr><th>Bot</th><th class="num">Played</th><th class="num">W</th><th class="num">L</th><th class="num">D</th><th class="num">Win rate</th><th class="num">Avg ticks</th><th class="num">Avg decision</th><th class="num">Timeouts</th></tr></thead>
      <tbody></tbody>
    </table></div>
    <p class="empty" id="standings-empty">No league batch yet — the first one is running.</p>
    <p class="sub">Thinking time costs game ticks in Neon Brass, so a slow model is handicapped by design: the avg-decision column is part of the contest, not a footnote.</p>
  </section>"""

new_section = """  <div id="rounds"></div>
  <section id="standings-fallback">
    <h2>League standings</h2>
    <div class="scroll"><table id="standings">
      <thead><tr><th>Bot</th><th class="num">Played</th><th class="num">W</th><th class="num">L</th><th class="num">D</th><th class="num">Win rate</th><th class="num">Avg ticks</th><th class="num">Avg decision</th><th class="num">Timeouts</th></tr></thead>
      <tbody></tbody>
    </table></div>
    <p class="empty" id="standings-empty">No league batch yet — the first one is running.</p>
    <p class="sub">Thinking time costs game ticks in Neon Brass, so a slow model is handicapped by design: the decision-latency columns are part of the contest, not a footnote. Round 1 ran a 6,000-tick cap; round 2 raises it to 15,000 and adds a think-cap A/B.</p>
  </section>"""

assert old_section in src, "standings section not found"
src = src.replace(old_section, new_section, 1)

old_js = """  var tb = document.querySelector("#standings tbody");
  if(d.standings && d.standings.length){"""

new_js = """  function standingsRows(rows){
    return rows.map(function(s){
      return "<tr><td><b>"+esc(s.seat)+"</b></td><td class='num'>"+s.played+"</td><td class='num'>"+s.wins+"</td><td class='num'>"+s.losses+"</td><td class='num'>"+s.draws+"</td><td class='num'>"+(s.win_rate==null?"—":Math.round(s.win_rate*100)+"%")+"</td><td class='num'>"+(s.avg_ticks==null?"—":s.avg_ticks)+"</td><td class='num'>"+fmtLat(s.median_latency_ms!=null?s.median_latency_ms:s.avg_latency_ms)+"</td><td class='num'>"+s.timeouts+"</td></tr>";
    }).join("");
  }
  if(d.rounds && d.rounds.length){
    document.getElementById("standings-fallback").style.display="none";
    document.getElementById("rounds").innerHTML = d.rounds.map(function(r){
      var meta = r.matches+" matches"+(r.draw_rate==null?"":" · "+Math.round(r.draw_rate*100)+"% draws");
      return "<section><h2>"+esc(r.name)+"</h2><p class='sub'>"+esc(meta)+"</p>"+
        "<div class='scroll'><table><thead><tr><th>Bot</th><th class='num'>Played</th><th class='num'>W</th><th class='num'>L</th><th class='num'>D</th><th class='num'>Win rate</th><th class='num'>Avg ticks</th><th class='num'>Median decision</th><th class='num'>Timeouts</th></tr></thead><tbody>"+
        standingsRows(r.standings||[])+"</tbody></table></div></section>";
    }).join("");
  }
  var tb = document.querySelector("#standings tbody");
  if(d.standings && d.standings.length){"""

assert old_js in src, "standings JS not found"
src = src.replace(old_js, new_js, 1)

p.write_text(src)
print("patched index.html")
