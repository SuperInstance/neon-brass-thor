#!/usr/bin/env python3
"""Seat (c) pass 3: pushes, draw forensics, saturation economy, tank attempts, danger split."""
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
def bcost(rs, fac, bt): return DC[rs][1].get(bt, {}).get(fac, {}).get('cost')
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
        matches.append(dict(batch=batch, mid=x['match_id'], ruleset=s.get('ruleset', 'v1'), opp=opp,
                            opp_class='scripted' if opp.startswith('scripted') else 'llm',
                            outcome='W' if s['winner'] == 0 else ('L' if s['winner'] == 1 else 'D'),
                            ticks=s['ticks'], factions=x['factions'],
                            dec={0: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 0],
                                 1: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 1]},
                            end=[r for r in rows if r.get('type') == 'match_end'][0]))

# ---- pushes: cluster offensive attack orders (target far from own HQ), gap<=400 ticks same push ----
def pushes(m, player):
    rs, fac, ofac = m['ruleset'], m['factions'][player], m['factions'][1 - player]
    decs = m['dec'][player]
    offs = []
    for r in decs:
        o = r['obs']; hq = o['own']['hq']
        own_v = army_value(rs, fac, expand_units(o['own']['units'], rs, fac))
        vis_v = army_value(rs, ofac, expand_units(o.get('visible_enemies', []), rs, ofac))
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] in ('attack', 'attack_move') and x.get('ok', True):
                tgt = (float(c.get('x', 0)), float(c.get('y', 0))) if c['tool'] == 'attack_move' else None
                if tgt is None:
                    vis = {e['id']: e for e in expand_units(o.get('visible_enemies', []), rs, ofac) if e.get('id') is not None}
                    e = vis.get(c.get('target')); tgt = (e['x'], e['y']) if e else (hq['x'], hq['y'])
                dist = ((tgt[0] - hq['x']) ** 2 + (tgt[1] - hq['y']) ** 2) ** 0.5
                if dist > 25:
                    offs.append(dict(tick=r['tick'], own_v=own_v, vis_v=vis_v, tgt=tgt, n_units=len(c.get('units', []))))
    ps = []
    for a in offs:
        if ps and a['tick'] - ps[-1]['last_tick'] <= 400:
            ps[-1]['last_tick'] = a['tick']; ps[-1]['orders'] += 1
            ps[-1]['max_own_v'] = max(ps[-1]['max_own_v'], a['own_v'])
        else:
            ps.append(dict(mid=m['mid'], outcome=m['outcome'], opp=m['opp'], first_tick=a['tick'], last_tick=a['tick'],
                           orders=1, own_v=a['own_v'], vis_v=a['vis_v'], max_own_v=a['own_v'], tgt=a['tgt']))
    for p in ps:
        p['lost'] = sum(y.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for y in decs if p['first_tick'] <= y['tick'] <= p['last_tick'] + 500)
        p['destr'] = sum(y.get('reward', {}).get('shaping', {}).get('d_enemy_value_destroyed', 0) for y in decs if p['first_tick'] <= y['tick'] <= p['last_tick'] + 500)
        # enemy HQ damage during push: use opp obs hq hp
        ohp = [y['obs']['own']['hq']['hp'] for y in m['dec'][1 - player] if p['first_tick'] - 100 <= y['tick'] <= p['last_tick'] + 800]
        p['opp_hq_min_hp_in_window'] = min(ohp) if ohp else None
        p['ratio'] = round(p['own_v'] / p['vis_v'], 2) if p['vis_v'] else None
    return ps

g_push = [p for m in matches for p in pushes(m, 0)]
s_push = [p for m in matches if m['opp_class'] == 'scripted' for p in pushes(m, 1)]
push_agg = dict(
    gemma_pushes=len(g_push), gemma_pushes_W=sum(1 for p in g_push if p['outcome'] == 'W'),
    gemma_pushes_L=sum(1 for p in g_push if p['outcome'] == 'L'), gemma_pushes_D=sum(1 for p in g_push if p['outcome'] == 'D'),
    gemma_first_push_tick_W=med([min((p['first_tick'] for p in g_push if p['mid'] == m['mid']), default=None) for m in matches if m['outcome'] == 'W']),
    gemma_first_push_tick_L=med([min((p['first_tick'] for p in g_push if p['mid'] == m['mid']), default=None) for m in matches if m['outcome'] == 'L']),
    gemma_push_own_v_L=med([p['own_v'] for p in g_push if p['outcome'] == 'L']),
    gemma_push_own_v_W=med([p['own_v'] for p in g_push if p['outcome'] == 'W']),
    scripted_push_own_v=med([p['own_v'] for p in s_push]),
    gemma_push_exchange_L=med([round(p['destr'] / max(1, p['lost']), 2) for p in g_push if p['outcome'] == 'L']),
    scripted_push_exchange=med([round(p['destr'] / max(1, p['lost']), 2) for p in s_push]),
    pushes_per_match_L=med([sum(1 for p in g_push if p['mid'] == m['mid']) for m in matches if m['outcome'] == 'L']),
    all_gemma_pushes_L=[p for p in g_push if p['outcome'] == 'L'],
    draw_pushes=[p for p in g_push if p['outcome'] == 'D'])

# ---- draw forensics: late PLANs + attack targets vs enemy start ----
draw_forensics = {}
for m in matches:
    if m['outcome'] != 'D': continue
    decs = m['dec'][0]
    enemy_start = decs[0]['obs']['map']['enemy_start']
    atk = []
    plans_late = []
    for r in decs:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] in ('attack', 'attack_move'):
                atk.append(dict(tick=r['tick'], cmd=c, ok=x.get('ok'), err=x.get('error'),
                                plan=r.get('thinking', '')[:140]))
        if r['tick'] >= 8000 and len(plans_late) < 14 and r['tick'] % 3 == 0:
            plans_late.append(dict(tick=r['tick'], plan=r.get('thinking', '')[:160],
                                   cmds=[c['tool'] for c in r['commands']]))
    # army position late: centroid of combat units at end obs
    last = decs[-1]['obs']
    cu = [u for u in expand_units(last['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] in COMBAT]
    cent = [round(statistics.mean([u['x'] for u in cu]), 1), round(statistics.mean([u['y'] for u in cu]), 1)] if cu else None
    draw_forensics[m['mid']] = dict(enemy_start=enemy_start, attacks=atk, late_plans=plans_late,
                                    end_army_centroid=cent, end_army_n=len(cu),
                                    own_hq=[last['own']['hq']['x'], last['own']['hq']['y']])

# ---- tank/factory attempts ----
tank = {}
for m in matches:
    att = collections.Counter(); ok = collections.Counter(); first_att = {}; first_ok = {}
    for r in m['dec'][0]:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'train' and c.get('unit') in ('tank', 'siege', 'antiarmor', 'raider', 'drone'):
                att[c['unit']] += 1
                if x.get('ok', True):
                    ok[c['unit']] += 1
                    first_ok.setdefault(c['unit'], r['tick'])
                first_att.setdefault(c['unit'], r['tick'])
            if c['tool'] == 'build' and c.get('building') == 'factory':
                att['factory_build'] += 1
                if x.get('ok', True):
                    ok['factory_build'] += 1; first_ok.setdefault('factory_build', r['tick'])
                first_att.setdefault('factory_build', r['tick'])
    tank[m['mid']] = dict(outcome=m['outcome'], attempts=dict(att), ok=dict(ok), first_attempt=first_att, first_ok=first_ok)

# ---- saturation economy (v2): waiting workers, miners per base, worker overshoot, expansion depots ----
sat = {}
for m in matches:
    if m['ruleset'] != 'v2': continue
    waits = []; miners = []; wcounts = []; idle_frac = []
    for r in m['dec'][0]:
        o = r['obs']
        waits.append(len(o.get('summary', {}).get('waiting_workers', [])))
        miners.append(sum(b.get('miners', 0) for b in o.get('bases', [])))
        units = expand_units(o['own']['units'], 'v2', m['factions'][0])
        wcounts.append(sum(1 for u in units if u['type'] == 'worker'))
        idle_frac.append(len(o.get('summary', {}).get('idle_workers', [])))
    # expansion depots: accepted depot builds >18 tiles from HQ
    hq = m['dec'][0][0]['obs']['own']['hq']
    dep_home = dep_exp = 0
    for r in m['dec'][0]:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'build' and c.get('building') == 'depot' and x.get('ok', True):
                d = ((c['x'] - hq['x']) ** 2 + (c['y'] - hq['y']) ** 2) ** 0.5
                if d > 18: dep_exp += 1
                else: dep_home += 1
    sat[m['mid']] = dict(outcome=m['outcome'], opp=m['opp'],
                         median_waiting=med(waits), p90_waiting=sorted(waits)[int(0.9 * len(waits))] if waits else None,
                         median_miners=med(miners), median_workers=med(wcounts), max_workers=max(wcounts) if wcounts else None,
                         median_idle_workers=med(idle_frac), depots_home=dep_home, depots_expansion=dep_exp,
                         bases_end=len(m['dec'][0][-1]['obs'].get('bases', [])))
sat_agg = dict(median_waiting_W=med([v['median_waiting'] for v in sat.values() if v['outcome'] == 'W']),
               median_waiting_L=med([v['median_waiting'] for v in sat.values() if v['outcome'] == 'L']),
               max_workers_L=med([v['max_workers'] for v in sat.values() if v['outcome'] == 'L']),
               max_workers_W=med([v['max_workers'] for v in sat.values() if v['outcome'] == 'W']),
               expansion_depots_L=sum(v['depots_expansion'] for v in sat.values() if v['outcome'] == 'L'),
               expansion_depots_W=sum(v['depots_expansion'] for v in sat.values() if v['outcome'] == 'W'),
               home_depots_L=sum(v['depots_home'] for v in sat.values() if v['outcome'] == 'L'),
               home_depots_W=sum(v['depots_home'] for v in sat.values() if v['outcome'] == 'W'))

# ---- cant_afford shortfall distribution + pop_cap context ----
shortfall = collections.Counter(); popctx = collections.Counter(); short_ex = []
for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    for r in m['dec'][0]:
        o = r['obs']; brass = o['resources']['brass']
        for c, x in zip(r['commands'], r['results']):
            if x.get('ok', True): continue
            if x.get('error') == 'cant_afford':
                cost = (ucost(rs, fac, c.get('unit')) if c['tool'] == 'train' else bcost(rs, fac, c.get('building'))) or 0
                gap = cost - brass
                shortfall['gap<=20' if gap <= 20 else ('gap21-60' if gap <= 60 else ('gap61-120' if gap <= 120 else 'gap>120'))] += 1
                if gap > 120 and len(short_ex) < 6:
                    short_ex.append(dict(mid=m['mid'], tick=r['tick'], cmd=c, brass=brass, cost=cost))
            if x.get('error') == 'pop_cap':
                cap = o['resources']['pop_cap']
                depot_building = any(b['type'] == 'depot' and not b.get('done', True) for b in o['own']['buildings'])
                popctx[f"cap={cap}|depot_under_construction={depot_building}"] += 1

# ---- partial trim: ordered ids missing at next obs ----
trim = collections.Counter(); trim_ex = []
for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    decs = m['dec'][0]
    for i, r in enumerate(decs[:-1]):
        own_next = {u['id'] for u in expand_units(decs[i + 1]['obs']['own']['units'], rs, fac) if u.get('id') is not None}
        for c, x in zip(r['commands'], r['results']):
            if x.get('ok', True) and c['tool'] in ('attack', 'attack_move', 'move') and c.get('units'):
                missing = [u for u in c['units'] if u not in own_next]
                trim[f"{m['outcome']}|orders"] += 1
                if missing:
                    trim[f"{m['outcome']}|orders_with_missing_next_obs"] += 1
                    trim[f"{m['outcome']}|missing_ids"] += len(missing)
                    if len(trim_ex) < 6:
                        trim_ex.append(dict(mid=m['mid'], tick=r['tick'], tool=c['tool'], missing=missing, n=len(c['units'])))

# ---- danger split: field vs base ----
def danger_split(m, player):
    rs, fac, ofac = m['ruleset'], m['factions'][player], m['factions'][1 - player]
    decs = m['dec'][player]; eps = []; last = -10 ** 9
    for r in decs:
        o = r['obs']; hq = o['own']['hq']
        units = expand_units(o['own']['units'], rs, fac)
        own_v = army_value(rs, fac, units)
        vis_v = army_value(rs, ofac, expand_units(o.get('visible_enemies', []), rs, ofac))
        if vis_v > 0 and own_v > 0 and vis_v > own_v * 1.2 and r['tick'] - last > 600:
            last = r['tick']
            cu = [u for u in units if u['type'] in COMBAT]
            cent_dist = round(((statistics.mean([u['x'] for u in cu]) - hq['x']) ** 2 + (statistics.mean([u['y'] for u in cu]) - hq['y']) ** 2) ** 0.5, 1) if cu else None
            threats = o.get('summary', {}).get('threats_near_hq', 0)
            kind = 'base_defence' if (threats > 0 or (cent_dist is not None and cent_dist < 15)) else 'field'
            orders = collections.Counter()
            for y in decs:
                if r['tick'] <= y['tick'] <= r['tick'] + 300:
                    for c, x in zip(y['commands'], y['results']):
                        if not x.get('ok', True): continue
                        if c['tool'] in ('move', 'attack_move'):
                            d = ((float(c.get('x', 0)) - hq['x']) ** 2 + (float(c.get('y', 0)) - hq['y']) ** 2) ** 0.5
                            orders['toward_home' if d < 12 else 'away_or_hold'] += 1
                        elif c['tool'] == 'attack': orders['attack'] += 1
            lost = sum(y.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for y in decs if r['tick'] <= y['tick'] <= r['tick'] + 500)
            destr = sum(y.get('reward', {}).get('shaping', {}).get('d_enemy_value_destroyed', 0) for y in decs if r['tick'] <= y['tick'] <= r['tick'] + 500)
            eps.append(dict(mid=m['mid'], outcome=m['outcome'], tick=r['tick'], kind=kind, cent_dist=cent_dist,
                            threats=threats, own_v=own_v, vis_v=vis_v, orders=dict(orders), lost500=lost, destr500=destr))
    return eps
gd = [e for m in matches for e in danger_split(m, 0)]
sd = [e for m in matches if m['opp_class'] == 'scripted' for e in danger_split(m, 1)]
danger3 = dict(
    gemma_field=[e for e in gd if e['kind'] == 'field'], gemma_base=[e for e in gd if e['kind'] == 'base_defence'],
    gemma_field_orders=collections.Counter(k for e in gd if e['kind'] == 'field' for k, v in e['orders'].items() for _ in range(v)),
    gemma_base_orders=collections.Counter(k for e in gd if e['kind'] == 'base_defence' for k, v in e['orders'].items() for _ in range(v)),
    gemma_field_lost=med([e['lost500'] for e in gd if e['kind'] == 'field']),
    gemma_field_destr=med([e['destr500'] for e in gd if e['kind'] == 'field']),
    gemma_base_lost=med([e['lost500'] for e in gd if e['kind'] == 'base_defence']),
    gemma_base_destr=med([e['destr500'] for e in gd if e['kind'] == 'base_defence']),
    scripted=sd)

# ---- LLM opponent weakness ----
llm_opp = {}
for m in matches:
    if m['opp_class'] != 'llm': continue
    st = m['end']['stats']['1']
    llm_opp[m['mid']] = dict(opp=m['opp'], gathered=st['resources_gathered'], units_built=st['units_built'],
                             buildings_built=st['buildings_built'], value_destroyed=st['value_destroyed'],
                             gemma_gathered=m['end']['stats']['0']['resources_gathered'])

out = dict(pushes=push_agg, draw_forensics=draw_forensics, tank=tank, saturation=sat, saturation_agg=sat_agg,
           shortfall=dict(shortfall), shortfall_ex=short_ex, pop_context=dict(popctx),
           trim=dict(trim), trim_ex=trim_ex, danger=danger3, llm_opp=llm_opp)
json.dump(out, open(OUTDIR / 'audit_out3.json', 'w'), indent=1, default=str)
print('pushes', {k: v for k, v in push_agg.items() if not isinstance(v, list)})
print('sat_agg', sat_agg)
print('shortfall', dict(shortfall)); print('popctx', dict(popctx))
print('trim', dict(trim))
print('danger field/base', len(danger3['gemma_field']), len(danger3['gemma_base']), danger3['gemma_field_orders'], danger3['gemma_base_orders'])
print('draw attacks', {k: len(v['attacks']) for k, v in draw_forensics.items()})
