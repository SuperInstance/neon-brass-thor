#!/usr/bin/env python3
"""Seat (c) pass 4: batch-qualified loss table + targeted forensics (key collisions in earlier passes fixed)."""
import json, pathlib, collections, statistics, sys

BASE = pathlib.Path('/home/caseydigennaro/neon-brass-thor/system/results/batches')
DATA = pathlib.Path('/home/caseydigennaro/neon-brass-thor/neon-brass/game/data')
OUTDIR = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path('.')

def load_data(rs):
    d = DATA / 'v2' if rs == 'v2' else DATA
    return (json.load(open(d / 'units.json')), json.load(open(d / 'buildings.json')),
            json.load(open(d / 'tech.json')) if (d / 'tech.json').exists() else {})
DC = {rs: load_data(rs) for rs in ('v1', 'v2')}
def ucost(rs, fac, ut): return DC[rs][0].get(ut, {}).get(fac, {}).get('cost')
COMBAT = {'infantry', 'tank', 'antiarmor', 'siege', 'raider', 'drone'}
def expand_units(rows, rs, fac):
    out = []
    for u in rows or []:
        if 'id' in u: out.append(u)
        else:
            maxhp = DC[rs][0].get(u['type'], {}).get(fac, {}).get('hp', 100)
            cx, cy = (u.get('center') or [0, 0])[:2]
            for i in (u.get('ids') or [None] * int(u.get('count', 0))):
                out.append(dict(id=i, type=u['type'], x=cx, y=cy, hp=round(maxhp * u.get('hp_pct', 100) / 100), max_hp=maxhp, state='grouped'))
    return out
def army_value(rs, fac, units): return sum(ucost(rs, fac, u['type']) or 0 for u in units if u['type'] in COMBAT)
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

def series(m, player):
    rs, fac = m['ruleset'], m['factions'][player]
    out = []
    gathered = 0
    for r in m['dec'][player]:
        gathered += r.get('reward', {}).get('shaping', {}).get('d_brass_gathered', 0)
        o = r['obs']; units = expand_units(o['own']['units'], rs, fac)
        out.append(dict(tick=r['tick'], workers=sum(1 for u in units if u['type'] == 'worker'),
                        army_v=army_value(rs, fac, units),
                        comp=dict(collections.Counter(u['type'] for u in units if u['type'] in COMBAT)),
                        hq_hp=o['own']['hq']['hp'], hq_max=o['own']['hq'].get('max_hp', 2000),
                        pop=o['resources']['pop'], cap=o['resources']['pop_cap'], brass=o['resources']['brass'],
                        gathered=gathered,
                        bld_done=dict(collections.Counter(b['type'] for b in o['own']['buildings'] if b.get('done', True)))))
    return out

def at(s, t):
    best = None
    for x in s:
        if x['tick'] <= t: best = x
        else: break
    return best or {}

def first_done(m, player, bt):
    for r in m['dec'][player]:
        if any(b['type'] == bt and b.get('done', True) for b in r['obs']['own']['buildings']):
            return r['tick']
    return None

loss_table = {}
for m in matches:
    if m['outcome'] != 'L': continue
    g0, g1 = series(m, 0), series(m, 1)
    ratio_first = None
    rs_series = []
    for s in g0:
        o = at(g1, s['tick'])
        if o.get('army_v', 0) > 0:
            rs_series.append((s['tick'], round(s['army_v'] / o['army_v'], 2), s['army_v'], o['army_v']))
    for i, (t, r, gv, ov) in enumerate(rs_series):
        if r < 0.6 and gv > 0:
            fut = [rr for tt, rr, _, _ in rs_series[i:] if tt <= t + 500]
            if fut and all(x < 0.8 for x in fut):
                ratio_first = dict(tick=t, ratio=r, gemma_v=gv, opp_v=ov); break
    decs = m['dec'][0]
    best = (0, None)
    for r in decs:
        v = sum(x.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for x in decs if r['tick'] <= x['tick'] <= r['tick'] + 500)
        if v > best[0]: best = (v, r['tick'])
    gap = None
    for s in g0:
        o = at(g1, s['tick'])
        if o and s['gathered'] - o.get('gathered', 0) <= -500:
            gap = dict(tick=s['tick'], g=s['gathered'], o=o['gathered']); break
    # tank/factory attempts
    att = collections.Counter(); okc = collections.Counter(); fok = {}
    for r in decs:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'train' and c.get('unit') in ('tank', 'siege', 'antiarmor', 'raider'):
                att[c['unit']] += 1
                if x.get('ok', True): okc[c['unit']] += 1; fok.setdefault(c['unit'], r['tick'])
            if c['tool'] == 'build' and c.get('building') == 'factory':
                att['factory_build'] += 1
                if x.get('ok', True): okc['factory_build'] += 1; fok.setdefault('factory_build', r['tick'])
    # infantry production by 1000-tick buckets (attempts/accepted)
    inf = collections.defaultdict(lambda: [0, 0])
    for r in decs:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'train' and c.get('unit') == 'infantry':
                b = r['tick'] // 1000
                inf[b][0] += 1
                if x.get('ok', True): inf[b][1] += 1
    loss_table[m['key']] = dict(
        opp=m['opp'], ruleset=m['ruleset'], ticks=m['ticks'],
        gathered=[m['end']['stats']['0']['resources_gathered'], m['end']['stats']['1']['resources_gathered']],
        value_lost=m['end']['stats']['0']['value_lost'], value_destroyed=m['end']['stats']['0']['value_destroyed'],
        workers_2000=[at(g0, 2000).get('workers'), at(g1, 2000).get('workers')],
        army_4000=[at(g0, 4000).get('army_v'), at(g1, 4000).get('army_v')],
        comp_4000=[at(g0, 4000).get('comp'), at(g1, 4000).get('comp')],
        comp_8000=[at(g0, 8000).get('comp'), at(g1, 8000).get('comp')],
        first_done_g={bt: first_done(m, 0, bt) for bt in ('barracks', 'factory', 'depot', 'lab', 'turret')},
        first_done_o={bt: first_done(m, 1, bt) for bt in ('barracks', 'factory', 'depot', 'lab', 'turret')},
        ratio_below=ratio_first,
        hq_damage=next((s['tick'] for s in g0 if s['hq_hp'] < s['hq_max']), None),
        hq_half=next((s['tick'] for s in g0 if s['hq_hp'] < s['hq_max'] / 2), None),
        worst500=dict(value=best[0], tick=best[1]), gathered_gap=gap,
        attempts=dict(att), attempts_ok=dict(okc), first_ok=fok,
        infantry_by_1000={str(k): v for k, v in sorted(inf.items())},
        pop_at_4000=[at(g0, 4000).get('pop'), at(g0, 4000).get('cap')],
        mast_income=[m['end']['stats']['0'].get('mast_income'), m['end']['stats']['1'].get('mast_income')])

# llama draw forensics: pop/depot/scout timeline
draw_fx = {}
for m in matches:
    if m['key'] != 'league-20261219-b/gemma-sft-balanced_vs_llama32-turtle__sh__s2': continue
    decs = m['dec'][0]
    pop_series = [(r['tick'], r['obs']['resources']['pop'], r['obs']['resources']['pop_cap'],
                   sum(1 for b in r['obs']['own']['buildings'] if b['type'] == 'depot' and b.get('done', True)),
                   sum(1 for b in r['obs']['own']['buildings'] if b['type'] == 'depot')) for r in decs[::12]]
    depot_cmds = []
    for r in decs:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'build' and c.get('building') == 'depot':
                depot_cmds.append(dict(tick=r['tick'], xy=[c['x'], c['y']], ok=x.get('ok'), err=x.get('error')))
    vis_ever = [(r['tick'], len(r['obs'].get('visible_enemies', [])), len(r['obs'].get('known_enemy_buildings', []))) for r in decs if r['obs'].get('visible_enemies') or r['obs'].get('known_enemy_buildings')]
    scouts = []
    for r in decs:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'move' and float(c.get('x', 0)) > 30:
                scouts.append(dict(tick=r['tick'], units=c.get('units'), xy=[c.get('x'), c.get('y')], ok=x.get('ok')))
    draw_fx = dict(pop_series=pop_series, depot_cmds=depot_cmds, vis_ever=vis_ever[:20], n_vis_decisions=len(vis_ever), scouts=scouts)

# normal sh s1: HQ defence forensics
hqdef = {}
for m in matches:
    if m['key'] != 'league-20261219-b/gemma-sft-balanced_vs_scripted-normal__sh__s1': continue
    g0 = series(m, 0)
    dmg = next((s['tick'] for s in g0 if s['hq_hp'] < s['hq_max']), None)
    near = []
    for r in m['dec'][0]:
        if dmg and dmg - 600 <= r['tick'] <= dmg + 600:
            o = r['obs']
            cu = [u for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] in COMBAT]
            hq = o['own']['hq']
            cent = round(((statistics.mean([u['x'] for u in cu]) - hq['x']) ** 2 + (statistics.mean([u['y'] for u in cu]) - hq['y']) ** 2) ** 0.5, 1) if cu else None
            near.append(dict(tick=r['tick'], hq_hp=hq['hp'], army_n=len(cu), cent_dist=cent,
                             turrets=sum(1 for b in o['own']['buildings'] if b['type'] == 'turret' and b.get('done', True)),
                             vis=[(e['type'], e['hp']) for e in expand_units(o.get('visible_enemies', []), m['ruleset'], m['factions'][1])],
                             cmds=[c['tool'] for c in r['commands']]))
    hqdef = dict(hq_damage_tick=dmg, window=near)

# hq idle medians (batch-safe)
def hq_idle(m):
    wc = ucost(m['ruleset'], m['factions'][0], 'worker')
    idle = tot = 0
    for r in m['dec'][0]:
        if r['tick'] >= 2000: continue
        o = r['obs']
        workers = sum(1 for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] == 'worker')
        trained = any(c['tool'] == 'train' and c.get('unit') == 'worker' and x.get('ok', True) for c, x in zip(r['commands'], r['results']))
        tot += 1
        if len(o['own']['hq'].get('queue', [])) == 0 and o['resources']['brass'] >= wc and workers < 13 and not trained:
            idle += 1
    return idle, tot
idle_agg = {o: dict(idle=sum(hq_idle(m)[0] for m in matches if m['outcome'] == o),
                    tot=sum(hq_idle(m)[1] for m in matches if m['outcome'] == o)) for o in 'WLD'}

llm_opp = {m['key']: dict(opp=m['opp'], gathered=m['end']['stats']['1']['resources_gathered'],
                          units_built=m['end']['stats']['1']['units_built'],
                          buildings_built=m['end']['stats']['1']['buildings_built'],
                          gemma_gathered=m['end']['stats']['0']['resources_gathered'],
                          outcome=m['outcome']) for m in matches if m['opp_class'] == 'llm'}

json.dump(dict(loss_table=loss_table, draw_fx=draw_fx, hqdef=hqdef, idle_agg=idle_agg, llm_opp=llm_opp),
          open(OUTDIR / 'audit_out4.json', 'w'), indent=1, default=str)
for k, v in loss_table.items():
    print(k, v['opp'], 'ticks', v['ticks'], 'gathered', v['gathered'], 'army4000', v['army_4000'],
          'factory G/O', v['first_done_g']['factory'], v['first_done_o']['factory'], 'ratio', v['ratio_below'],
          'hq_dmg', v['hq_damage'], 'worst500', v['worst500'], 'inf1000', v['infantry_by_1000'])
print('idle', idle_agg)
print('draw vis decisions', draw_fx.get('n_vis_decisions'), 'scouts', len(draw_fx.get('scouts', [])))
print('hqdef dmg', hqdef.get('hq_damage_tick'))
