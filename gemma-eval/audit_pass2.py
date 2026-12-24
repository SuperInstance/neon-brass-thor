#!/usr/bin/env python3
"""Seat (c) pass 2: refined taxonomy checks + phase/engagement/economy aggregates.
Independent of analyse_gemma.py. Outputs audit_out2.json + plan_sample2.txt."""
import json, pathlib, collections, statistics, random, sys

BASE = pathlib.Path('/home/caseydigennaro/neon-brass-thor/system/results/batches')
DATA = pathlib.Path('/home/caseydigennaro/neon-brass-thor/neon-brass/game/data')
OUTDIR = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path('.')
OUTDIR.mkdir(parents=True, exist_ok=True)

def load_data(rs):
    d = DATA / 'v2' if rs == 'v2' else DATA
    return (json.load(open(d / 'units.json')), json.load(open(d / 'buildings.json')),
            json.load(open(d / 'tech.json')) if (d / 'tech.json').exists() else {})
DC = {rs: load_data(rs) for rs in ('v1', 'v2')}
def ucost(rs, fac, ut): return DC[rs][0].get(ut, {}).get(fac, {}).get('cost')
def upop(rs, fac, ut): return DC[rs][0].get(ut, {}).get(fac, {}).get('pop')
def bcost(rs, fac, bt): return DC[rs][1].get(bt, {}).get(fac, {}).get('cost')
def bsize(rs, bt):
    b = DC[rs][1].get(bt, {}); return (b.get('w'), b.get('h'))
COMBAT = {'infantry', 'tank', 'antiarmor', 'siege', 'raider', 'drone'}

def expand_units(rows, rs, fac):
    out = []
    for u in rows or []:
        if 'id' in u:
            out.append(u)
        else:
            maxhp = DC[rs][0].get(u['type'], {}).get(fac, {}).get('hp', 100)
            hp = round(maxhp * u.get('hp_pct', 100) / 100)
            cx, cy = (u.get('center') or [0, 0])[:2]
            for i in (u.get('ids') or [None] * int(u.get('count', 0))):
                out.append(dict(id=i, type=u['type'], x=cx, y=cy, hp=hp, max_hp=maxhp, state='grouped'))
    return out

def army_value(rs, fac, units):
    return sum(ucost(rs, fac, u['type']) or 0 for u in units if u['type'] in COMBAT)

def phase(t): return 'early' if t < 2000 else ('mid' if t < 5000 else 'late')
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
                            ticks=s['ticks'], end_reason=s['end_reason'], factions=x['factions'],
                            dec={0: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 0],
                                 1: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 1]},
                            end=[r for r in rows if r.get('type') == 'match_end'][0]))
M = {m['mid']: m for m in matches}

def cmd_cost(rs, fac, c):
    t = c.get('tool')
    if t == 'train':
        u = ucost(rs, fac, c.get('unit')); return None if u is None else u * int(c.get('count', 1))
    if t == 'build': return bcost(rs, fac, c.get('building'))
    if t == 'research': return DC[rs][2].get(c.get('tech'), {}).get('cost')
    if t == 'use_ability': return 50 if c.get('ability') == 'sweep' else 0
    return 0

def intent_key(c):
    t = c.get('tool')
    if t == 'train': return ('train', c.get('building'), c.get('unit'))
    if t == 'build': return ('build', c.get('building'), c.get('x'), c.get('y'))
    if t == 'attack': return ('attack', c.get('target'))
    if t in ('attack_move', 'move'): return (t, round(float(c.get('x', 0))), round(float(c.get('y', 0))))
    if t == 'gather': return ('gather', c.get('node'))
    if t == 'research': return ('research', c.get('tech'))
    return (t,)

# ---- 1. fixed afford items + multi-constraint masking (train) ----
afford_item = collections.Counter(); afford_tool_item = collections.Counter()
masking = collections.Counter(); masking_ex = []
for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    for r in m['dec'][0]:
        o = r['obs']; brass = o['resources']['brass']; pop = o['resources']['pop']; cap = o['resources']['pop_cap']
        all_bld = {b['id']: b for b in o['own']['buildings']}; all_bld[o['own']['hq']['id']] = o['own']['hq']
        spent = 0; pop_add = 0; q_add = collections.Counter()
        for c, x in zip(r['commands'], r['results']):
            cost = cmd_cost(rs, fac, c)
            if x.get('ok', True):
                if cost: spent += cost
                if c['tool'] == 'train':
                    pop_add += (upop(rs, fac, c.get('unit')) or 0) * int(c.get('count', 1))
                    q_add[c.get('building')] += int(c.get('count', 1))
                continue
            if x.get('error') == 'cant_afford':
                item = c.get('unit') if c['tool'] == 'train' else (c.get('building') if c['tool'] == 'build' else c.get('tech'))
                afford_item[item] += 1; afford_tool_item[f"{c['tool']}:{item}"] += 1
            if c['tool'] == 'train':
                b = all_bld.get(c.get('building'))
                qlen = len(b.get('queue', [])) if b else 0
                viol = []
                if qlen + q_add[c.get('building')] + int(c.get('count', 1)) > 5: viol.append('queue')
                if cost is not None and cost > brass - spent: viol.append('afford')
                if pop + pop_add + (upop(rs, fac, c.get('unit')) or 0) * int(c.get('count', 1)) > cap: viol.append('pop')
                masking[f"{x.get('error')}|violated={'+'.join(viol) if viol else 'none_at_obs'}"] += 1
                if x.get('error') == 'cant_afford' and 'pop' in viol and len(masking_ex) < 5:
                    masking_ex.append(dict(mid=m['mid'], tick=r['tick'], cmd=c, brass=brass, pop=f"{pop}/{cap}"))

# ---- 2. placement deep dive ----
place = collections.Counter(); place_ex = collections.defaultdict(list)
build_attempts = collections.Counter(); build_ok = collections.Counter()
for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    for r in m['dec'][0]:
        o = r['obs']; avail = o.get('available', {})
        hq = o['own']['hq']
        exps = avail.get('expansions', [])
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] != 'build': continue
            bt = c.get('building'); build_attempts[bt] += 1
            if x.get('ok', True):
                build_ok[bt] += 1; continue
            if x.get('error') != 'bad_placement': continue
            w, h = bsize(rs, bt); key = f"{w}x{h}"
            spots_d = avail.get('build_spots') or {}
            if key not in spots_d: sstate = 'key_absent'
            elif not spots_d[key]: sstate = 'empty_list'
            elif [c.get('x'), c.get('y')] in spots_d[key]: sstate = 'chose_offered'
            else: sstate = 'chose_other'
            detail = x.get('detail', '')
            if 'overlaps another build' in detail: dcat = 'overlap_queued'
            elif 'already stands' in detail: dcat = 'occupied_finished'
            elif 'unfinished' in detail: dcat = 'resume_site'
            elif 'enemy' in detail: dcat = 'enemy_stands'
            elif 'must be within' in detail: dcat = 'anchor_rule'
            else: dcat = 'blocked_unexplored'
            dist_hq = round(((c.get('x', 0) - hq['x']) ** 2 + (c.get('y', 0) - hq['y']) ** 2) ** 0.5)
            near_exp = None
            for e in exps:
                d = round(((c.get('x', 0) - e['x']) ** 2 + (c.get('y', 0) - e['y']) ** 2) ** 0.5)
                if near_exp is None or d < near_exp[0]: near_exp = (d, e.get('kind'), e.get('taken'))
            place[f"{bt}|{sstate}|{dcat}"] += 1
            place[f"dist_hq_bucket|{'<=12' if dist_hq <= 12 else ('13-25' if dist_hq <= 25 else '>25')}"] += 1
            if near_exp and near_exp[0] <= 3: place['at_expansion_site'] += 1
            if len(place_ex[(bt, sstate, dcat)]) < 2:
                place_ex[(bt, sstate, dcat)].append(dict(mid=m['mid'], tick=r['tick'], xy=[c.get('x'), c.get('y')],
                    spots=spots_d.get(key), dist_hq=dist_hq, near_exp=near_exp, detail=detail))

# ---- 3. dead/not_visible subclass + stale ids in accepted orders ----
dead_sub = collections.Counter(); stale = collections.Counter(); stale_ex = []
for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    for r in m['dec'][0]:
        o = r['obs']
        own = {u['id']: u for u in expand_units(o['own']['units'], rs, fac) if u.get('id') is not None}
        for c, x in zip(r['commands'], r['results']):
            ids = c.get('units') or []
            if x.get('ok', True) and c['tool'] in ('attack', 'attack_move', 'move', 'gather'):
                missing = [i for i in ids if i not in own]
                if missing:
                    stale[f"{m['outcome']}|{c['tool']}"] += 1
                    stale[f"missing_ids|{m['outcome']}"] += len(missing)
                    if len(stale_ex) < 6:
                        stale_ex.append(dict(mid=m['mid'], tick=r['tick'], tool=c['tool'], missing=missing, n_ordered=len(ids)))
            if not x.get('ok', True) and x.get('error') == 'dead':
                for i in ids:
                    if i in own:
                        u = own[i]; pct = round(100 * u['hp'] / max(1, u.get('max_hp', u['hp'])))
                        dead_sub['hp<30%' if pct < 30 else ('hp30-70%' if pct < 70 else 'hp>=70%')] += 1
                    else:
                        dead_sub['absent_at_obs'] += 1

# ---- 4. loops v2 ----
loops2 = []
for m in matches:
    decs = m['dec'][0]
    by_intent = collections.defaultdict(list)
    for di, r in enumerate(decs):
        for c, x in zip(r['commands'], r['results']):
            if not x.get('ok', True) and x.get('error') != 'not_applied':
                by_intent[intent_key(c)].append((di, x.get('error'), c))
    for k, lst in by_intent.items():
        i = 0
        while i < len(lst):
            j = i
            while j + 1 < len(lst) and lst[j + 1][0] - lst[i][0] <= 9: j += 1
            if j - i + 1 >= 3:
                seg = lst[i:j + 1]
                errs = collections.Counter(e for _, e, _ in seg)
                r0, r1 = decs[seg[0][0]], decs[seg[-1][0]]
                # state at first/last rejection
                def st(rr):
                    o = rr['obs']; return dict(brass=o['resources']['brass'], pop=o['resources']['pop'], cap=o['resources']['pop_cap'])
                # eventually accepted within 10 decisions after loop end?
                acc = None
                for d in range(seg[-1][0] + 1, min(seg[-1][0] + 11, len(decs))):
                    if any(intent_key(c) == k and x.get('ok', True) for c, x in zip(decs[d]['commands'], decs[d]['results'])):
                        acc = decs[d]['tick']; break
                dom = errs.most_common(1)[0][0]
                if dom == 'bad_placement': cls = 'futile_static_placement'
                elif dom == 'pop_cap': cls = 'futile_until_depot' if acc is None else 'waited_for_depot'
                elif dom == 'cant_afford': cls = 'rational_wait_afford' if acc is not None else 'afford_never_resolved'
                elif dom == 'queue_full': cls = 'queue_wait' if acc is not None else 'queue_never_resolved'
                else: cls = f'other:{dom}'
                loops2.append(dict(mid=m['mid'], outcome=m['outcome'], opp=m['opp'], intent=str(k), n=len(seg),
                                   errs=dict(errs), cls=cls, tick_from=r0['tick'], tick_to=r1['tick'],
                                   state_from=st(r0), state_to=st(r1), accepted_tick=acc))
                i = j + 1
            else:
                i += 1
loop_agg = dict(total=len(loops2), by_cls=collections.Counter(l['cls'] for l in loops2),
                by_cls_outcome={f"{c}|{o}": n for (c, o), n in collections.Counter((l['cls'], l['outcome']) for l in loops2).items()},
                ticks_in_loops=sum(l['tick_to'] - l['tick_from'] for l in loops2),
                examples=sorted(loops2, key=lambda l: -l['n'])[:10])

# ---- 5. cadence / throughput ----
def throughput(m, player):
    decs = m['dec'][player]
    ticks = [r['tick'] for r in decs]
    gaps = [b - a for a, b in zip(ticks, ticks[1:])]
    cmds = sum(len(r['commands']) for r in decs)
    acc = sum(1 for r in decs for x in r['results'] if x.get('ok', True))
    span = max(1, m['ticks'])
    return dict(decisions=len(decs), dec_per_1000=round(1000 * len(decs) / span, 1),
                cmds_per_1000=round(1000 * cmds / span, 1), accepted_per_1000=round(1000 * acc / span, 1),
                median_gap=med(gaps), mean_cost_ticks=round(statistics.mean([r.get('cost_ticks', 0) for r in decs]), 1) if decs else None,
                mean_latency_ms=round(statistics.mean([r.get('latency_ms', 0) for r in decs]), 0) if decs else None)
tp = {}
for m in matches:
    tp[m['mid']] = dict(gemma=throughput(m, 0), opp=throughput(m, 1), opp_name=m['opp'], outcome=m['outcome'])
tp_agg = dict(
    gemma_dec_per_1000=med([v['gemma']['dec_per_1000'] for v in tp.values()]),
    gemma_cmds_per_1000=med([v['gemma']['cmds_per_1000'] for v in tp.values()]),
    gemma_accepted_per_1000=med([v['gemma']['accepted_per_1000'] for v in tp.values()]),
    gemma_median_gap=med([v['gemma']['median_gap'] for v in tp.values()]),
    gemma_mean_cost=med([v['gemma']['mean_cost_ticks'] for v in tp.values()]),
    scripted_cmds_per_1000=med([v['opp']['cmds_per_1000'] for v in tp.values() if v['opp_name'].startswith('scripted')]),
    scripted_accepted_per_1000=med([v['opp']['accepted_per_1000'] for v in tp.values() if v['opp_name'].startswith('scripted')]),
    scripted_median_gap=med([v['opp']['median_gap'] for v in tp.values() if v['opp_name'].startswith('scripted')]),
    llmopp_cmds_per_1000=med([v['opp']['cmds_per_1000'] for v in tp.values() if not v['opp_name'].startswith('scripted')]))

# ---- 6. economy + production aggregates ----
def snap(m, player, t):
    rs, fac = m['ruleset'], m['factions'][player]
    best = None
    for r in m['dec'][player]:
        if r['tick'] <= t: best = r
        else: break
    if not best: return {}
    o = best['obs']; units = expand_units(o['own']['units'], rs, fac)
    return dict(workers=sum(1 for u in units if u['type'] == 'worker'), army_v=army_value(rs, fac, units),
                comp=dict(collections.Counter(u['type'] for u in units if u['type'] in COMBAT)),
                bld=dict(collections.Counter(b['type'] for b in o['own']['buildings'] if b.get('done', True))))
def first_done(m, player, bt):
    for r in m['dec'][player]:
        if any(b['type'] == bt and b.get('done', True) for b in r['obs']['own']['buildings']):
            return r['tick']
    return None
def time_to_workers(m, player, n):
    rs, fac = m['ruleset'], m['factions'][player]
    for r in m['dec'][player]:
        if sum(1 for u in expand_units(r['obs']['own']['units'], rs, fac) if u['type'] == 'worker') >= n:
            return r['tick']
    return None
def train_totals(m, player):
    c = collections.Counter()
    for r in m['dec'][player]:
        for cmd, x in zip(r['commands'], r['results']):
            if cmd['tool'] == 'train' and x.get('ok', True): c[cmd['unit']] += int(cmd.get('count', 1))
    return c
def build_totals(m, player):
    c = collections.Counter()
    for r in m['dec'][player]:
        for cmd, x in zip(r['commands'], r['results']):
            if cmd['tool'] == 'build' and x.get('ok', True): c[cmd['building']] += 1
    return c

econ = {}
for label, ms in [('W', [m for m in matches if m['outcome'] == 'W']), ('L', [m for m in matches if m['outcome'] == 'L']),
                  ('D', [m for m in matches if m['outcome'] == 'D'])]:
    econ[label] = dict(
        workers_1000=med([snap(m, 0, 1000).get('workers') for m in ms]),
        workers_2000=med([snap(m, 0, 2000).get('workers') for m in ms]),
        workers_4000=med([snap(m, 0, 4000).get('workers') for m in ms]),
        time_to_10w=med([time_to_workers(m, 0, 10) for m in ms]),
        time_to_13w=med([time_to_workers(m, 0, 13) for m in ms]),
        barracks_done=med([first_done(m, 0, 'barracks') for m in ms]),
        factory_done=med([first_done(m, 0, 'factory') for m in ms]),
        depot_done=med([first_done(m, 0, 'depot') for m in ms]),
        lab_done=med([first_done(m, 0, 'lab') for m in ms]),
        factory_done_share=round(sum(1 for m in ms if first_done(m, 0, 'factory') is not None) / max(1, len(ms)), 2),
        gathered_ratio=med([round(m['end']['stats']['0']['resources_gathered'] / max(1, m['end']['stats']['1']['resources_gathered']), 2) for m in ms]),
        trains=dict(sum((train_totals(m, 0) for m in ms), collections.Counter())),
        builds=dict(sum((build_totals(m, 0) for m in ms), collections.Counter())))
scripted_ms = [m for m in matches if m['opp_class'] == 'scripted']
econ['scripted_ref'] = dict(
    workers_1000=med([snap(m, 1, 1000).get('workers') for m in scripted_ms]),
    workers_2000=med([snap(m, 1, 2000).get('workers') for m in scripted_ms]),
    workers_4000=med([snap(m, 1, 4000).get('workers') for m in scripted_ms]),
    time_to_10w=med([time_to_workers(m, 1, 10) for m in scripted_ms]),
    time_to_13w=med([time_to_workers(m, 1, 13) for m in scripted_ms]),
    barracks_done=med([first_done(m, 1, 'barracks') for m in scripted_ms]),
    factory_done=med([first_done(m, 1, 'factory') for m in scripted_ms]),
    depot_done=med([first_done(m, 1, 'depot') for m in scripted_ms]),
    trains=dict(sum((train_totals(m, 1) for m in scripted_ms), collections.Counter())),
    builds=dict(sum((build_totals(m, 1) for m in scripted_ms), collections.Counter())))
# army composition shares at 4000/8000
def comp_shares(ms, player, t):
    tot = collections.Counter(); val = collections.Counter()
    for m in ms:
        rs, fac = m['ruleset'], m['factions'][player]
        s = snap(m, player, t)
        for k, v in (s.get('comp') or {}).items():
            tot[k] += v; val[k] += v * (ucost(rs, fac, k) or 0)
    tv = sum(val.values())
    return dict(counts=dict(tot), value_share={k: round(v / tv, 3) for k, v in val.items()} if tv else {})
econ['comp_4000'] = dict(W=comp_shares([m for m in matches if m['outcome'] == 'W'], 0, 4000),
                         L=comp_shares([m for m in matches if m['outcome'] == 'L'], 0, 4000),
                         scripted=comp_shares(scripted_ms, 1, 4000))
econ['comp_8000'] = dict(W=comp_shares([m for m in matches if m['outcome'] == 'W'], 0, 8000),
                         L=comp_shares([m for m in matches if m['outcome'] == 'L'], 0, 8000),
                         scripted=comp_shares(scripted_ms, 1, 8000))

# ---- 7. attacks split + blind pushes + scripted reference ----
def attacks(m, player):
    rs, fac, ofac = m['ruleset'], m['factions'][player], m['factions'][1 - player]
    decs = m['dec'][player]; out = []
    for r in decs:
        o = r['obs']; hq = o['own']['hq']
        own_v = army_value(rs, fac, expand_units(o['own']['units'], rs, fac))
        vis_v = army_value(rs, ofac, expand_units(o.get('visible_enemies', []), rs, ofac))
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] in ('attack', 'attack_move') and x.get('ok', True):
                tgt = (float(c.get('x', 0)), float(c.get('y', 0))) if c['tool'] == 'attack_move' else None
                if tgt is None:
                    vis = {e['id']: e for e in expand_units(o.get('visible_enemies', []), rs, ofac) if e.get('id') is not None}
                    e = vis.get(c.get('target'))
                    tgt = (e['x'], e['y']) if e else (hq['x'], hq['y'])
                dist = round(((tgt[0] - hq['x']) ** 2 + (tgt[1] - hq['y']) ** 2) ** 0.5, 1)
                lost500 = sum(y.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for y in decs if r['tick'] <= y['tick'] <= r['tick'] + 500)
                destr500 = sum(y.get('reward', {}).get('shaping', {}).get('d_enemy_value_destroyed', 0) for y in decs if r['tick'] <= y['tick'] <= r['tick'] + 500)
                out.append(dict(mid=m['mid'], outcome=m['outcome'], opp_class=m['opp_class'], tick=r['tick'], tool=c['tool'],
                                own_v=own_v, vis_v=vis_v, ratio=round(own_v / vis_v, 2) if vis_v else None,
                                dist=dist, kind='offensive' if dist > 25 else 'defensive',
                                lost500=lost500, destr500=destr500, phase=phase(r['tick'])))
    return out
g_atk = [a for m in matches for a in attacks(m, 0)]
s_atk = [a for m in scripted_ms for a in attacks(m, 1)]
def atk_bucket(lst):
    out = collections.Counter()
    for a in lst:
        r = a['ratio']
        out['blind' if r is None else ('<0.5' if r < 0.5 else ('0.5-0.8' if r < 0.8 else ('0.8-1.2' if r < 1.2 else ('1.2-2.0' if r < 2 else '>2'))))] += 1
    return dict(out)
atk_agg = dict(
    gemma_offensive=atk_bucket([a for a in g_atk if a['kind'] == 'offensive']),
    gemma_defensive=atk_bucket([a for a in g_atk if a['kind'] == 'defensive']),
    gemma_offensive_L=atk_bucket([a for a in g_atk if a['kind'] == 'offensive' and a['outcome'] == 'L']),
    gemma_offensive_W=atk_bucket([a for a in g_atk if a['kind'] == 'offensive' and a['outcome'] == 'W']),
    scripted_offensive=atk_bucket([a for a in s_atk if a['kind'] == 'offensive']),
    scripted_defensive=atk_bucket([a for a in s_atk if a['kind'] == 'defensive']),
    blind_offensive_own_v=med([a['own_v'] for a in g_atk if a['kind'] == 'offensive' and a['ratio'] is None]),
    blind_offensive_L_own_v=med([a['own_v'] for a in g_atk if a['kind'] == 'offensive' and a['ratio'] is None and a['outcome'] == 'L']),
    blind_offensive_W_own_v=med([a['own_v'] for a in g_atk if a['kind'] == 'offensive' and a['ratio'] is None and a['outcome'] == 'W']),
    outnumbered_offensive=[a for a in g_atk if a['kind'] == 'offensive' and a['ratio'] is not None and a['ratio'] < 0.8][:20],
    scripted_outnumbered_offensive=[a for a in s_atk if a['kind'] == 'offensive' and a['ratio'] is not None and a['ratio'] < 0.8][:10],
    blind_push_cost_L=med([a['lost500'] for a in g_atk if a['kind'] == 'offensive' and a['ratio'] is None and a['outcome'] == 'L']),
    blind_push_cost_W=med([a['lost500'] for a in g_atk if a['kind'] == 'offensive' and a['ratio'] is None and a['outcome'] == 'W']))

# ---- 8. danger / retreat episodes ----
def danger(m, player):
    rs, fac, ofac = m['ruleset'], m['factions'][player], m['factions'][1 - player]
    decs = m['dec'][player]; eps = []; last = -10 ** 9
    for r in decs:
        o = r['obs']
        own_v = army_value(rs, fac, expand_units(o['own']['units'], rs, fac))
        vis_v = army_value(rs, ofac, expand_units(o.get('visible_enemies', []), rs, ofac))
        if vis_v > 0 and own_v > 0 and vis_v > own_v * 1.2 and r['tick'] - last > 600:
            last = r['tick']
            hq = o['own']['hq']
            orders = collections.Counter()
            for y in decs:
                if r['tick'] <= y['tick'] <= r['tick'] + 300:
                    for c, x in zip(y['commands'], y['results']):
                        if not x.get('ok', True): continue
                        if c['tool'] in ('move', 'attack_move'):
                            d = ((float(c.get('x', 0)) - hq['x']) ** 2 + (float(c.get('y', 0)) - hq['y']) ** 2) ** 0.5
                            orders['toward_home' if d < 12 else 'away_or_hold'] += 1
                        elif c['tool'] == 'attack': orders['attack'] += 1
                        elif c['tool'] in ('train', 'build'): orders['produce'] += 1
            lost = sum(y.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for y in decs if r['tick'] <= y['tick'] <= r['tick'] + 500)
            destr = sum(y.get('reward', {}).get('shaping', {}).get('d_enemy_value_destroyed', 0) for y in decs if r['tick'] <= y['tick'] <= r['tick'] + 500)
            eps.append(dict(mid=m['mid'], outcome=m['outcome'], tick=r['tick'], own_v=own_v, vis_v=vis_v,
                            ratio=round(own_v / vis_v, 2), orders=dict(orders), lost500=lost, destr500=destr))
    return eps
g_danger = [e for m in matches for e in danger(m, 0)]
s_danger = [e for m in scripted_ms for e in danger(m, 1)]
danger_agg = dict(
    gemma_episodes=len(g_danger), scripted_episodes=len(s_danger),
    gemma_orders=collections.Counter(k for e in g_danger for k, v in e['orders'].items() for _ in range(v)),
    scripted_orders=collections.Counter(k for e in s_danger for k, v in e['orders'].items() for _ in range(v)),
    gemma_median_lost500=med([e['lost500'] for e in g_danger]), gemma_median_destr500=med([e['destr500'] for e in g_danger]),
    scripted_median_lost500=med([e['lost500'] for e in s_danger]), scripted_median_destr500=med([e['destr500'] for e in s_danger]),
    gemma_examples=g_danger[:10])

# ---- 9. masts (v2) ----
mast = {}
for m in matches:
    if m['ruleset'] != 'v2': continue
    first_cap = None; end_owned = 0
    for r in m['dec'][0]:
        ms = r['obs'].get('masts', [])
        owned = sum(1 for x in ms if x.get('owner') in (0, 'you') or str(x.get('owner')) == '0')
        # owner field: check values
        if first_cap is None and any(str(x.get('owner')) not in ('none', '1') for x in ms):
            first_cap = r['tick']
        end_owned = owned
    mast[m['mid']] = dict(outcome=m['outcome'], opp=m['opp'], gemma_income=m['end']['stats']['0'].get('mast_income'),
                          opp_income=m['end']['stats']['1'].get('mast_income'), first_cap_tick=first_cap,
                          mast_owners_end=[x.get('owner') for x in (m['dec'][0][-1]['obs'].get('masts', []) if m['dec'][0] else [])])

# ---- 10. draws ----
draws = {}
for m in matches:
    if m['outcome'] != 'D': continue
    draws[m['mid']] = dict(opp=m['opp'], ticks=m['ticks'],
                           gemma_hq_hp=m['end']['stats']['0']['hq_hp'], opp_hq_hp=m['end']['stats']['1']['hq_hp'],
                           gemma_army_8000=snap(m, 0, 8000), opp_army_8000=snap(m, 1, 8000),
                           gemma_army_end=snap(m, 0, 10 ** 9), opp_army_end=snap(m, 1, 10 ** 9),
                           attacks_gemma=len(attacks(m, 0)), gathered=[m['end']['stats']['0']['resources_gathered'], m['end']['stats']['1']['resources_gathered']],
                           value_destroyed=[m['end']['stats']['0']['value_destroyed'], m['end']['stats']['1']['value_destroyed']])

# ---- 11. PLAN sample v2 (54: 18/18/18, cap 6 per match) ----
rng = random.Random(11)
sample = []
for outcome in ('W', 'L', 'D'):
    pool = []
    for m in matches:
        if m['outcome'] != outcome: continue
        for di, r in enumerate(m['dec'][0]):
            if any(c['tool'] not in ('wait', 'note') for c in r['commands']):
                pool.append((m, di, r))
    rng.shuffle(pool)
    cap = collections.Counter(); chosen = []
    for m, di, r in pool:
        if cap[m['mid']] >= 6: continue
        chosen.append((m, di, r)); cap[m['mid']] += 1
        if len(chosen) >= 18: break
    sample.extend(chosen)
with open(OUTDIR / 'plan_sample2.txt', 'w') as f:
    for m, di, r in sample:
        o = r['obs']
        f.write(f"=== {m['mid']} [{m['batch']}] outcome={m['outcome']} opp={m['opp']} dec#{di} tick={r['tick']} phase={phase(r['tick'])}\n")
        f.write(f"PLAN: {r.get('thinking', '')}\n")
        f.write(f"OBS: brass={o['resources']['brass']} pop={o['resources']['pop']}/{o['resources']['pop_cap']} "
                f"workers={sum(1 for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] == 'worker')} "
                f"army={dict(collections.Counter(u['type'] for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] in COMBAT))} "
                f"bld_done={dict(collections.Counter(b['type'] for b in o['own']['buildings'] if b.get('done', True)))} "
                f"bld_all={dict(collections.Counter(b['type'] for b in o['own']['buildings']))} "
                f"vis_enemies={[(e['id'], e['type'], e['hp']) for e in expand_units(o.get('visible_enemies', []), m['ruleset'], m['factions'][1])]} "
                f"threats_hq={o.get('summary', {}).get('threats_near_hq')} hq_hp={o['own']['hq']['hp']}\n")
        f.write(f"AVAIL: build={o.get('available', {}).get('build')} train={o.get('available', {}).get('train')} spots={o.get('available', {}).get('build_spots')}\n")
        for c, x in zip(r['commands'], r['results']):
            f.write(f"  CMD {json.dumps(c)} -> {json.dumps(x)}\n")
        up = (r.get('prompt_meta') or {}).get('user_prompt', '')
        rejline = [ln for ln in up.splitlines() if 'REJECTED' in ln or 'Last turn' in ln]
        if rejline: f.write(f"FEEDBACK_SHOWN: {rejline[0][:320]}\n")
        f.write("\n")

out = dict(afford_item=dict(afford_item), afford_tool_item=dict(afford_tool_item),
           masking=dict(masking), masking_ex=masking_ex,
           placement=dict(place), placement_ex={str(k): v for k, v in place_ex.items()},
           build_attempts=dict(build_attempts), build_ok=dict(build_ok),
           dead_sub=dict(dead_sub), stale=dict(stale), stale_ex=stale_ex,
           loops=loop_agg, throughput=tp, throughput_agg=tp_agg, econ=econ,
           attacks=atk_agg, danger=danger_agg, mast=mast, draws=draws,
           sample_index=[dict(mid=m['mid'], dec=di, tick=r['tick'], outcome=m['outcome']) for m, di, r in sample])
json.dump(out, open(OUTDIR / 'audit_out2.json', 'w'), indent=1, default=str)
print('afford_item', dict(afford_item))
print('masking', dict(masking))
print('placement', dict(place))
print('build_ok/attempts', {k: f"{build_ok[k]}/{build_attempts[k]}" for k in build_attempts})
print('loops', loop_agg['by_cls'])
print('tp_agg', tp_agg)
print('sample', len(sample))
