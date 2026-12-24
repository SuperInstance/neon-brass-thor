#!/usr/bin/env python3
"""Seat (c) pass 5: construction stalls, barracks idle, W-push triggers, scout outcomes."""
import json, pathlib, collections, statistics, sys

BASE = pathlib.Path('/home/caseydigennaro/neon-brass-thor/system/results/batches')
DATA = pathlib.Path('/home/caseydigennaro/neon-brass-thor/neon-brass/game/data')
OUTDIR = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path('.')
def load_data(rs):
    d = DATA / 'v2' if rs == 'v2' else DATA
    return (json.load(open(d / 'units.json')), json.load(open(d / 'buildings.json')))
DC = {rs: load_data(rs) for rs in ('v1', 'v2')}
def ucost(rs, fac, ut): return DC[rs][0].get(ut, {}).get(fac, {}).get('cost')
COMBAT = {'infantry', 'tank', 'antiarmor', 'siege', 'raider', 'drone'}
def expand_units(rows, rs, fac):
    out = []
    for u in rows or []:
        if 'id' in u: out.append(u)
        else:
            cx, cy = (u.get('center') or [0, 0])[:2]
            for i in (u.get('ids') or [None] * int(u.get('count', 0))):
                out.append(dict(id=i, type=u['type'], x=cx, y=cy, hp=100, max_hp=100, state='grouped'))
    return out
def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None

matches = []
for batch in ('league-20261219-b', 'playtest-20261219'):
    man = json.load(open(BASE / batch / 'manifest.json'))
    for x in man['matches']:
        if 'gemma' not in x['match_id']: continue
        rows = [json.loads(l) for l in open(BASE / batch / (x['match_id'] + '.jsonl'))]
        s = x['summary']
        opp = [l for l in x['labels'] if 'gemma' not in l][0].replace('profile:', '')
        matches.append(dict(batch=batch, mid=x['match_id'], key=f"{batch}/{x['match_id']}", ruleset=s.get('ruleset', 'v1'),
                            opp=opp, opp_class='scripted' if opp.startswith('scripted') else 'llm',
                            outcome='W' if s['winner'] == 0 else ('L' if s['winner'] == 1 else 'D'),
                            ticks=s['ticks'], factions=x['factions'],
                            dec={0: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 0],
                                 1: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 1]},
                            end=[r for r in rows if r.get('type') == 'match_end'][0]))

# construction stalls: track building ids first-seen unfinished -> done tick; expected build_ticks
stalls = []
for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    seen = {}
    for r in m['dec'][0]:
        for b in r['obs']['own']['buildings']:
            if b['id'] not in seen:
                seen[b['id']] = dict(type=b['type'], first=r['tick'], done=None, tile=b.get('tile'))
            if b.get('done', True) and seen[b['id']]['done'] is None:
                seen[b['id']]['done'] = r['tick']
    for bid, v in seen.items():
        exp = DC[rs][1].get(v['type'], {}).get(fac, {}).get('build_ticks')
        dur = (v['done'] - v['first']) if v['done'] is not None else None
        stalls.append(dict(key=m['key'], outcome=m['outcome'], bid=bid, **v, expected=exp, dur=dur,
                           ratio=round(dur / exp, 1) if dur and exp else None))
stall_agg = dict(
    n_buildings=len(stalls), never_done=sum(1 for s in stalls if s['done'] is None),
    dur_ratio_gt2=sum(1 for s in stalls if (s['ratio'] or 0) > 2),
    dur_ratio_gt5=sum(1 for s in stalls if (s['ratio'] or 0) > 5),
    median_ratio=med([s['ratio'] for s in stalls]),
    worst=sorted([s for s in stalls if s['ratio']], key=lambda s: -s['ratio'])[:10],
    never_done_ex=[s for s in stalls if s['done'] is None][:10])

# barracks idle early: decisions <3000 ticks where a done barracks has empty queue and brass>=infantry cost and no accepted infantry train
def barracks_idle(m):
    rs, fac = m['ruleset'], m['factions'][0]
    ic = ucost(rs, fac, 'infantry')
    idle = tot = 0
    for r in m['dec'][0]:
        if r['tick'] >= 3000: continue
        o = r['obs']
        done_b = [b for b in o['own']['buildings'] if b['type'] == 'barracks' and b.get('done', True)]
        if not done_b: continue
        tot += 1
        trained = any(c['tool'] == 'train' and c.get('unit') == 'infantry' and x.get('ok', True) for c, x in zip(r['commands'], r['results']))
        if any(len(b.get('queue', [])) == 0 for b in done_b) and o['resources']['brass'] >= ic and not trained:
            idle += 1
    return idle, tot
bi = {o: dict(idle=sum(barracks_idle(m)[0] for m in matches if m['outcome'] == o),
              tot=sum(barracks_idle(m)[1] for m in matches if m['outcome'] == o)) for o in 'WLD'}
bi_by_faction = {}
for fac in ('hackers', 'suits'):
    ms = [m for m in matches if m['factions'][0] == fac and m['outcome'] == 'L']
    bi_by_faction[fac] = dict(idle=sum(barracks_idle(m)[0] for m in ms), tot=sum(barracks_idle(m)[1] for m in ms))

# W-push triggers: first offensive push decision context (visible enemies/buildings, army_v, plan)
triggers = []
for m in matches:
    if m['outcome'] != 'W': continue
    rs, fac = m['ruleset'], m['factions'][0]
    for r in m['dec'][0]:
        o = r['obs']; hq = o['own']['hq']
        hit = None
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] in ('attack', 'attack_move') and x.get('ok', True):
                tgt = (float(c.get('x', 0)), float(c.get('y', 0))) if c['tool'] == 'attack_move' else None
                if tgt and ((tgt[0] - hq['x']) ** 2 + (tgt[1] - hq['y']) ** 2) ** 0.5 > 25:
                    hit = c; break
        if hit:
            units = expand_units(o['own']['units'], rs, fac)
            triggers.append(dict(key=m['key'], tick=r['tick'], plan=r.get('thinking', '')[:150],
                                 army_v=sum(ucost(rs, fac, u['type']) or 0 for u in units if u['type'] in COMBAT),
                                 vis_enemies=len(o.get('visible_enemies', [])),
                                 known_bld=len(o.get('known_enemy_buildings', [])),
                                 vis_types=[e['type'] for e in o.get('visible_enemies', [])][:6],
                                 tgt=[hit.get('x'), hit.get('y')], enemy_start=o['map']['enemy_start']))
            break

# scout outcomes: move orders to (44,63)-ish: unit type, does unit ever get within 8 tiles of enemy HQ centre?
scout_agg = collections.Counter(); scout_ex = []
for m in matches:
    if m['ruleset'] != 'v2': continue
    rs, fac = m['ruleset'], m['factions'][0]
    decs = m['dec'][0]
    if not decs: continue
    es = decs[0]['obs']['map']['enemy_start']
    scout_ids = set()
    for r in decs:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'move' and x.get('ok', True) and abs(float(c.get('x', 0)) - 44.5) < 3 and abs(float(c.get('y', 0)) - 63.5) < 3:
                scout_ids.update(c.get('units', []))
    if not scout_ids: continue
    scout_agg['matches_with_scout_template'] += 1
    min_dist = None; types = {}
    for r in decs:
        for u in expand_units(r['obs']['own']['units'], rs, fac):
            if u.get('id') in scout_ids:
                types[u['id']] = u['type']
                d = ((u['x'] - es[0]) ** 2 + (u['y'] - es[1]) ** 2) ** 0.5
                if min_dist is None or d < min_dist: min_dist = d
    scout_agg[f"min_dist_{'<=8' if (min_dist or 99) <= 8 else ('9-15' if (min_dist or 99) <= 15 else '>15')}"] += 1
    scout_agg[f"outcome_{m['outcome']}"] += 1
    if len(scout_ex) < 8:
        scout_ex.append(dict(key=m['key'], outcome=m['outcome'], scout_ids=sorted(scout_ids), types=types, min_dist=round(min_dist, 1) if min_dist else None))

json.dump(dict(stalls=stall_agg, barracks_idle=bi, barracks_idle_L_by_faction=bi_by_faction,
               triggers=triggers, scout=dict(scout_agg), scout_ex=scout_ex),
          open(OUTDIR / 'audit_out5.json', 'w'), indent=1, default=str)
print('stalls', {k: v for k, v in stall_agg.items() if not isinstance(v, list)})
print('worst stalls', json.dumps(stall_agg['worst'][:5], indent=1))
print('barracks_idle', bi, bi_by_faction)
print('scout', dict(scout_agg)); print('scout_ex', scout_ex)
print('triggers n', len(triggers))
for t in triggers[:10]: print(t)
