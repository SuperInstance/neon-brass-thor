#!/usr/bin/env python3
"""Seat (c) FAILURE-TRACE AUDITOR — independent analysis of Gemma traces.
Written from scratch from trace schema + game data; does not read analyse_gemma.py outputs.
Outputs audit_out.json + plan_sample.txt next to this script (or --outdir).
"""
import json, pathlib, collections, statistics, random, re, sys

BASE = pathlib.Path('/home/caseydigennaro/neon-brass-thor/system/results/batches')
DATA = pathlib.Path('/home/caseydigennaro/neon-brass-thor/neon-brass/game/data')
OUTDIR = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path('.')
OUTDIR.mkdir(parents=True, exist_ok=True)

def load_data(ruleset):
    d = DATA / 'v2' if ruleset == 'v2' else DATA
    units = json.load(open(d / 'units.json'))
    bld = json.load(open(d / 'buildings.json'))
    tech = json.load(open(d / 'tech.json')) if (d / 'tech.json').exists() else {}
    return units, bld, tech

DATA_CACHE = {rs: load_data(rs) for rs in ('v1', 'v2')}

def ucost(rs, fac, ut):
    u = DATA_CACHE[rs][0].get(ut, {})
    return u.get(fac, {}).get('cost')
def upop(rs, fac, ut):
    u = DATA_CACHE[rs][0].get(ut, {})
    return u.get(fac, {}).get('pop')
def bcost(rs, fac, bt):
    b = DATA_CACHE[rs][1].get(bt, {})
    return b.get(fac, {}).get('cost')
def bsize(rs, bt):
    b = DATA_CACHE[rs][1].get(bt, {})
    return (b.get('w'), b.get('h'))
def tcost(rs, tt):
    return DATA_CACHE[rs][2].get(tt, {}).get('cost')

COMBAT = {'infantry', 'tank', 'antiarmor', 'siege', 'raider', 'drone'}

def expand_units(rows, rs, fac):
    """Obs unit rows are grouped ({type,count,ids,center,hp_pct}) when an army is large; expand to per-id rows."""
    out = []
    for u in rows or []:
        if 'id' in u:
            out.append(u)
        else:
            maxhp = DATA_CACHE[rs][0].get(u['type'], {}).get(fac, {}).get('hp', 100)
            hp = round(maxhp * u.get('hp_pct', 100) / 100)
            cx, cy = (u.get('center') or [0, 0])[:2]
            ids = u.get('ids') or [None] * int(u.get('count', 0))
            for i in ids:
                out.append(dict(id=i, type=u['type'], x=cx, y=cy, hp=hp, max_hp=maxhp, state='grouped'))
    return out



def cmd_cost(rs, fac, c):
    t = c.get('tool')
    if t == 'train':
        u = ucost(rs, fac, c.get('unit'))
        return None if u is None else u * int(c.get('count', 1))
    if t == 'build':
        return bcost(rs, fac, c.get('building'))
    if t == 'research':
        return tcost(rs, c.get('tech'))
    if t == 'use_ability':
        return 50 if c.get('ability') == 'sweep' else 0
    return 0

def intent_key(c, coarse=False):
    t = c.get('tool')
    if t == 'train':
        return ('train', c.get('building'), c.get('unit'))
    if t == 'build':
        return ('build', c.get('building')) if coarse else ('build', c.get('building'), c.get('x'), c.get('y'))
    if t == 'attack':
        return ('attack', c.get('target'))
    if t in ('attack_move', 'move'):
        return (t, round(float(c.get('x', 0))), round(float(c.get('y', 0)))) if not coarse else (t, round(float(c.get('x', 0))) // 10, round(float(c.get('y', 0))) // 10)
    if t == 'gather':
        return ('gather', c.get('node'))
    if t == 'research':
        return ('research', c.get('tech'))
    if t == 'use_ability':
        return ('use_ability', c.get('unit'), c.get('ability'))
    return (t,)

def army_value(rs, fac, units):
    v = 0
    for u in units:
        if u['type'] in COMBAT:
            c = ucost(rs, fac, u['type'])
            if c: v += c
    return v

def phase(tick):
    return 'early' if tick < 2000 else ('mid' if tick < 5000 else 'late')

# ---------- load matches ----------
matches = []
for batch in ('league-20261219-b', 'playtest-20261219'):
    man = json.load(open(BASE / batch / 'manifest.json'))
    for x in man['matches']:
        if 'gemma' not in x['match_id']:
            continue
        rows = [json.loads(l) for l in open(BASE / batch / (x['match_id'] + '.jsonl'))]
        s = x['summary']
        opp_label = [l for l in x['labels'] if 'gemma' not in l][0].replace('profile:', '')
        opp_class = 'scripted' if opp_label.startswith('scripted') else 'llm'
        outcome = 'W' if s['winner'] == 0 else ('L' if s['winner'] == 1 else 'D')
        matches.append(dict(batch=batch, mid=x['match_id'], ruleset=s.get('ruleset', 'v1'),
                            opp=opp_label, opp_class=opp_class, outcome=outcome,
                            ticks=s['ticks'], end_reason=s['end_reason'], returns=s['returns'],
                            factions=x['factions'], rows=rows,
                            dec={0: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 0],
                                 1: [r for r in rows if r.get('type') == 'decision' and r.get('player') == 1]},
                            end=[r for r in rows if r.get('type') == 'match_end'][0]))

print(f"matches: {len(matches)}  W={sum(m['outcome']=='W' for m in matches)} L={sum(m['outcome']=='L' for m in matches)} D={sum(m['outcome']=='D' for m in matches)}")

# ---------- 1. rejection taxonomy ----------
# Knowability classes:
#  K1 ignored-visible-state: obs contained the deciding fact and the order contradicted it
#  K2 batch-budgeting: order fine alone vs obs, but the model's own earlier commands in the same batch consumed the budget/slot
#  K3 apply-window change: order was legal vs obs incl. batch; state changed during think/apply window
#  K0 information-absent: deciding fact not present in obs/prompt (e.g. no build_spots for that footprint)
#  KX harness artefact: not_applied at match end
rej_records = []   # one per rejected gemma command
tot = collections.Counter()  # (ruleset, opp_class) -> [cmds, rej]
examples = collections.defaultdict(list)

for m in matches:
    rs, fac = m['ruleset'], m['factions'][0]
    for di, r in enumerate(m['dec'][0]):
        obs = r['obs']; res = obs['resources']
        brass = res['brass']; pop = res['pop']; cap = res['pop_cap']
        own_units = {u['id']: u for u in expand_units(obs['own']['units'], rs, fac) if u.get('id') is not None}
        own_bld = {b['id']: b for b in obs['own']['buildings']}
        hq = obs['own']['hq']
        all_bld = dict(own_bld); all_bld[hq['id']] = hq
        vis_en = {e['id']: e for e in expand_units(obs.get('visible_enemies', []), rs, m['factions'][1]) if e.get('id') is not None}
        known_b = {b['id']: b for b in obs.get('known_enemy_buildings', [])}
        avail = obs.get('available', {})
        spent = 0; pop_added = 0; queue_added = collections.Counter()
        for ci, (c, result) in enumerate(zip(r['commands'], r['results'])):
            tot[(rs, m['opp_class'], 'cmds')] += 1
            cost = cmd_cost(rs, fac, c)
            if result.get('ok', True):
                if cost: spent += cost
                if c.get('tool') == 'train':
                    p = upop(rs, fac, c.get('unit'))
                    if p: pop_added += p * int(c.get('count', 1))
                    queue_added[c.get('building')] += int(c.get('count', 1))
                continue
            tot[(rs, m['opp_class'], 'rej')] += 1
            err = result.get('error'); detail = result.get('detail', '')
            root = 'other'; know = 'K?'; note = ''
            tool = c.get('tool')
            if err == 'not_applied':
                root, know = 'match_ended_in_flight', 'KX'
            elif err == 'cant_afford':
                root = 'affordability'
                if cost is None:
                    know, note = 'K?', 'cost unknown'
                elif cost > brass:
                    know = 'K1'
                elif cost > brass - spent:
                    know = 'K2'
                else:
                    know = 'K3'
                note = f"cost={cost} brass_obs={brass} batch_spent_before={spent} detail={detail}"
            elif err == 'pop_cap':
                root = 'population_cap'
                p = upop(rs, fac, c.get('unit')) or 0
                if pop + p > cap:
                    know = 'K1'
                elif pop + pop_added + p > cap:
                    know = 'K2'
                else:
                    know = 'K3'
                note = f"pop={pop}/{cap} unit_pop={p} batch_pop_before={pop_added} detail={detail}"
            elif err == 'queue_full':
                root = 'production_queue_full'
                b = all_bld.get(c.get('building'))
                qlen = len(b.get('queue', [])) if b else None
                if qlen is not None and qlen >= 5:
                    know = 'K1'
                elif qlen is not None and qlen + queue_added[c.get('building')] >= 5:
                    know = 'K2'
                else:
                    know = 'K3'
                note = f"queue_obs={qlen} batch_added={queue_added[c.get('building')]} detail={detail}"
            elif err == 'bad_placement':
                root = 'placement'
                w, h = bsize(rs, c.get('building'))
                key = f"{w}x{h}"
                spots = (avail.get('build_spots') or {}).get(key)
                if not spots:
                    know, note = 'K0', f"no build_spots[{key}] offered (spots keys={list((avail.get('build_spots') or {}).keys())})"
                elif [c.get('x'), c.get('y')] in spots:
                    know, note = 'K3', f"spot was offered at obs: ({c.get('x')},{c.get('y')})"
                else:
                    know, note = 'K1', f"chose ({c.get('x')},{c.get('y')}) not in offered {spots}"
                note += f" detail={detail}"
            elif err == 'dead':
                root = 'dead_entity'
                ids = c.get('units') or ([c.get('unit')] if c.get('unit') is not None else [])
                states = []
                for i in ids:
                    if i in own_units:
                        u = own_units[i]
                        states.append(f"id{i} hp={u['hp']}/{u.get('max_hp')}")
                    elif i in all_bld:
                        states.append(f"id{i} building hp={all_bld[i]['hp']}")
                    else:
                        states.append(f"id{i} absent_from_obs")
                if any('absent' in s for s in states):
                    know = 'K1'
                else:
                    know = 'K3'
                note = '; '.join(states) + f" detail={detail}"
            elif err == 'not_visible':
                root = 'target_not_visible'
                t = c.get('target')
                if t in vis_en:
                    know, note = 'K3', f"target {t} visible at obs hp={vis_en[t]['hp']}"
                elif t in known_b:
                    know, note = 'K1', f"target {t} only in known_enemy_buildings (fogged)"
                else:
                    know, note = 'K1', f"target {t} absent from obs"
                note += f" detail={detail}"
            elif err == 'not_owner':
                root = 'not_own_entity'
                ids = c.get('units') or ([c.get('unit')] if c.get('unit') is not None else [])
                note = '; '.join(f"id{i} {'visible_enemy' if i in vis_en else ('own' if i in own_units else 'absent')}" for i in ids)
                know = 'K1'
            elif err == 'bad_args':
                root = 'bad_reference'
                know = 'K1'; note = detail
            elif err == 'requires_building':
                root = 'missing_prerequisite'
                in_avail = c.get('building') in (avail.get('build') or [])
                know = 'K3' if in_avail else 'K1'
                note = f"in available.build={in_avail} detail={detail}"
            elif err in ('requires_tech', 'limit_reached'):
                root = 'tech_or_limit'
                know = 'K1'; note = detail
            elif err in ('no_ability', 'on_cooldown', 'no_such_entity'):
                root = 'ability_or_entity'
                know = 'K1' if err != 'on_cooldown' else 'K0'
                note = detail
            else:
                root = f'err:{err}'; note = detail
            rec = dict(mid=m['mid'], batch=m['batch'], ruleset=rs, opp=m['opp'], opp_class=m['opp_class'],
                       outcome=m['outcome'], tick=r['tick'], dec_idx=di, cmd_idx=ci, tool=tool,
                       cmd=c, err=err, root=root, know=know, note=note,
                       brass=brass, pop=pop, cap=cap, phase=phase(r['tick']))
            rej_records.append(rec)
            if len(examples[(err, know)]) < 3:
                examples[(err, know)].append(rec)
            # a rejected command spends nothing; do not add to spent

tax = {}
tax['totals'] = {f"{k[0]}|{k[1]}": dict(cmds=tot[(k[0], k[1], 'cmds')], rej=tot[(k[0], k[1], 'rej')],
                                       rate=round(tot[(k[0], k[1], 'rej')] / max(1, tot[(k[0], k[1], 'cmds')]), 4))
                 for k in {(a, b) for a, b, _ in tot}}
tax['by_error'] = collections.Counter(r['err'] for r in rej_records)
tax['by_root'] = collections.Counter(r['root'] for r in rej_records)
tax['by_know'] = collections.Counter(r['know'] for r in rej_records)
tax['error_x_know'] = {f"{e}|{k}": n for (e, k), n in collections.Counter((r['err'], r['know']) for r in rej_records).items()}
tax['by_ruleset_know'] = {f"{a}|{b}": n for (a, b), n in collections.Counter((r['ruleset'], r['know']) for r in rej_records).items()}
tax['by_oppclass_err'] = {f"{a}|{b}": n for (a, b), n in collections.Counter((r['opp_class'], r['err']) for r in rej_records).items()}
tax['by_phase_err'] = {f"{a}|{b}": n for (a, b), n in collections.Counter((r['phase'], r['err']) for r in rej_records).items()}
tax['by_outcome_err'] = {f"{a}|{b}": n for (a, b), n in collections.Counter((r['outcome'], r['err']) for r in rej_records).items()}
tax['cant_afford_by_tool'] = collections.Counter(r['tool'] for r in rej_records if r['err'] == 'cant_afford')
tax['cant_afford_by_item'] = collections.Counter((r['cmd'].get('unit') or r['cmd'].get('building') or r['cmd'].get('tech')) for r in rej_records if r['err'] == 'cant_afford')
tax['bad_placement_by_building'] = collections.Counter(r['cmd'].get('building') for r in rej_records if r['err'] == 'bad_placement')
tax['pop_cap_by_unit'] = collections.Counter(r['cmd'].get('unit') for r in rej_records if r['err'] == 'pop_cap')
tax['queue_full_by_unit'] = collections.Counter(r['cmd'].get('unit') for r in rej_records if r['err'] == 'queue_full')
# per-opponent rejection rates
per_opp = {}
for m in matches:
    cmds = sum(len(r['commands']) for r in m['dec'][0])
    rej = sum(1 for r in m['dec'][0] for x in r['results'] if not x.get('ok', True))
    d = per_opp.setdefault(m['opp'], dict(cmds=0, rej=0, matches=0))
    d['cmds'] += cmds; d['rej'] += rej; d['matches'] += 1
for k, v in per_opp.items():
    v['rate'] = round(v['rej'] / max(1, v['cmds']), 4)
tax['per_opponent'] = per_opp
# wasted decisions
wasted = collections.Counter(); dec_tot = collections.Counter()
for m in matches:
    for r in m['dec'][0]:
        dec_tot[m['outcome']] += 1
        nonwait = [(c, x) for c, x in zip(r['commands'], r['results']) if c['tool'] not in ('wait', 'note')]
        if nonwait and all(not x.get('ok', True) for _, x in nonwait):
            wasted[m['outcome']] += 1
        if not nonwait:
            wasted[m['outcome'] + '|wait_only'] += 1
tax['wasted_decisions'] = dict(wasted); tax['decisions_by_outcome'] = dict(dec_tot)
# partial-application events (accepted but silently dropped dead ids)
partial = collections.Counter()
for m in matches:
    seen = set()
    for r in m['dec'][0]:
        for e in r['obs'].get('events', []):
            if 'applied without' in str(e) and (r['tick'], str(e)) not in seen:
                seen.add((r['tick'], str(e))); partial[m['outcome']] += 1
tax['partial_apply_events'] = dict(partial)
tax['examples'] = {f"{e}|{k}": v for (e, k), v in examples.items()}

# ---------- 3. loops + adaptation + feedback verification ----------
loops = []
retry_stats = collections.Counter()
feedback = collections.Counter()
for m in matches:
    decs = m['dec'][0]
    # per-decision rejected intents and attempted intents
    rej_intents = []   # list per decision of intent keys rejected
    att_intents = []
    for r in decs:
        ri, ai = [], []
        for c, x in zip(r['commands'], r['results']):
            ai.append(intent_key(c))
            if not x.get('ok', True) and x.get('error') != 'not_applied':
                ri.append(intent_key(c))
        rej_intents.append(ri); att_intents.append(ai)
    # loops: >=3 rejections of same intent within window of 10 decisions (greedy non-overlap per intent)
    by_intent = collections.defaultdict(list)
    for di, ri in enumerate(rej_intents):
        for k in ri:
            by_intent[k].append(di)
    mloops = 0; mloop_rej = 0
    for k, dis in by_intent.items():
        i = 0
        while i < len(dis):
            j = i
            while j + 1 < len(dis) and dis[j + 1] - dis[i] <= 9:
                j += 1
            if j - i + 1 >= 3:
                mloops += 1; mloop_rej += (j - i + 1)
                loops.append(dict(mid=m['mid'], outcome=m['outcome'], opp=m['opp'], intent=str(k),
                                  n=j - i + 1, dec_from=dis[i], dec_to=dis[j],
                                  tick_from=decs[dis[i]]['tick'], tick_to=decs[dis[j]]['tick']))
                i = j + 1
            else:
                i += 1
    m['_loops'] = mloops; m['_loop_rej'] = mloop_rej
    # retry behaviour
    for di, ri in enumerate(rej_intents):
        for k in set(ri):
            retry_stats['rejections'] += 1
            nxt = att_intents[di + 1] if di + 1 < len(decs) else []
            if k in nxt:
                retry_stats['retried_next_decision'] += 1
                # did the retry succeed?
                r2 = decs[di + 1]
                ok = any(intent_key(c) == k and x.get('ok', True) for c, x in zip(r2['commands'], r2['results']))
                retry_stats['retry_next_succeeded' if ok else 'retry_next_failed'] += 1
            within3 = any(k in att_intents[d] for d in range(di + 1, min(di + 4, len(decs))))
            if within3:
                retry_stats['retried_within_3'] += 1
            # coarse retry (same tool+item, different spot/building)
            coarse = (k[0], k[1]) if len(k) > 1 else k
            within3c = any((intent_key(c)[:2] == coarse) for d in range(di + 1, min(di + 4, len(decs))) for c in decs[d]['commands'])
            if within3c and not within3:
                retry_stats['adapted_variant_within_3'] += 1
    # feedback verification: does user_prompt of decision di+1 carry REJECTED line for di's rejections?
    for di in range(len(decs) - 1):
        if not rej_intents[di]:
            continue
        up = (decs[di + 1].get('prompt_meta') or {}).get('user_prompt', '')
        feedback['decisions_after_rejection'] += 1
        if 'REJECTED' in up:
            feedback['feedback_line_present'] += 1
            # count how many rejected items are named (truncation at 4)
            named = up.count('->')
            if len(rej_intents[di]) > 4:
                feedback['prev_rejections_gt4'] += 1
        else:
            feedback['feedback_line_absent'] += 1

loop_summary = dict(total_loops=len(loops),
                    loops_by_outcome=collections.Counter(l['outcome'] for l in loops),
                    loops_by_oppclass=collections.Counter('scripted' if l['opp'].startswith('scripted') else 'llm' for l in loops),
                    per_match={m['mid']: dict(loops=m['_loops'], loop_rejections=m['_loop_rej'], outcome=m['outcome']) for m in matches},
                    top_intents=collections.Counter(l['intent'] for l in loops).most_common(15),
                    examples=sorted(loops, key=lambda l: -l['n'])[:12])

# ---------- 4. phase / decision-quality metrics ----------
def series_for(m, player):
    """tick-indexed snapshots from a player's own obs stream."""
    rs, fac = m['ruleset'], m['factions'][player]
    out = []
    for r in m['dec'][player]:
        o = r['obs']
        units = expand_units(o['own']['units'], rs, fac)
        out.append(dict(tick=r['tick'], brass=o['resources']['brass'], pop=o['resources']['pop'],
                        cap=o['resources']['pop_cap'],
                        workers=sum(1 for u in units if u['type'] == 'worker'),
                        army_v=army_value(rs, fac, units),
                        army_n=sum(1 for u in units if u['type'] in COMBAT),
                        comp=collections.Counter(u['type'] for u in units if u['type'] in COMBAT),
                        bld_done=collections.Counter(b['type'] for b in o['own']['buildings'] if b.get('done', True)),
                        bld_all=collections.Counter(b['type'] for b in o['own']['buildings']),
                        hq_hp=o['own']['hq']['hp'], hq_max=o['own']['hq'].get('max_hp', 2000),
                        hq_q=len(o['own']['hq'].get('queue', [])),
                        threats=o.get('summary', {}).get('threats_near_hq', 0),
                        vis_en_v=army_value(rs, m['factions'][1 - player], expand_units(o.get('visible_enemies', []), rs, m['factions'][1 - player])),
                        gathered=sum(x.get('reward', {}).get('shaping', {}).get('d_brass_gathered', 0) for x in m['dec'][player] if x['tick'] <= r['tick'])))
    return out

def at_tick(series, t):
    best = None
    for s in series:
        if s['tick'] <= t: best = s
        else: break
    return best

def first_done_tick(series, btype):
    for s in series:
        if s['bld_done'].get(btype, 0) >= 1:
            return s['tick']
    return None

def build_timings(m, player):
    """first accepted build apply_tick per building type + counts."""
    first = {}; counts = collections.Counter()
    for r in m['dec'][player]:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'build' and x.get('ok', True):
                counts[c['building']] += 1
                if c['building'] not in first:
                    first[c['building']] = x.get('apply_tick', r['tick'])
    return first, counts

def train_mix(m, player):
    by_phase = collections.defaultdict(collections.Counter)
    for r in m['dec'][player]:
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] == 'train' and x.get('ok', True):
                by_phase[phase(r['tick'])][c['unit']] += int(c.get('count', 1))
    return {k: dict(v) for k, v in by_phase.items()}

def attack_episodes(m, player):
    """attack/attack_move orders with force ratios at obs."""
    rs, fac, ofac = m['ruleset'], m['factions'][player], m['factions'][1 - player]
    eps = []
    hqpos = None
    for r in m['dec'][player]:
        o = r['obs']
        hqpos = (o['own']['hq']['x'], o['own']['hq']['y'])
        own_v = army_value(rs, fac, o['own']['units'])
        vis_v = army_value(rs, ofac, expand_units(o.get('visible_enemies', []), rs, ofac))
        own_by_id = {u['id']: u for u in expand_units(o['own']['units'], rs, fac) if u.get('id') is not None}
        for c, x in zip(r['commands'], r['results']):
            if c['tool'] in ('attack', 'attack_move') and x.get('ok', True):
                ordered_v = sum(ucost(rs, fac, own_by_id[i]['type']) or 0 for i in c.get('units', []) if i in own_by_id and own_by_id[i]['type'] in COMBAT)
                tgt = None
                if c['tool'] == 'attack_move':
                    tgt = (float(c.get('x', 0)), float(c.get('y', 0)))
                elif c.get('target') in {e['id']: e for e in expand_units(o.get('visible_enemies', []), rs, ofac) if e.get('id') is not None}:
                    e = {e['id']: e for e in expand_units(o.get('visible_enemies', []), rs, ofac) if e.get('id') is not None}[c['target']]
                    tgt = (e['x'], e['y'])
                dist_hq = None
                if tgt and hqpos:
                    dist_hq = round(((tgt[0] - hqpos[0]) ** 2 + (tgt[1] - hqpos[1]) ** 2) ** 0.5, 1)
                eps.append(dict(tick=r['tick'], tool=c['tool'], own_v=own_v, vis_v=vis_v,
                                ratio=(round(own_v / vis_v, 2) if vis_v else None),
                                ordered_v=ordered_v, ordered_ratio=(round(ordered_v / vis_v, 2) if vis_v else None),
                                dist_from_own_hq=dist_hq, phase=phase(r['tick'])))
    return eps

def contact_windows(m, player, window=400):
    """First contact + value exchange in following window; orders issued in window."""
    rs, fac, ofac = m['ruleset'], m['factions'][player], m['factions'][1 - player]
    decs = m['dec'][player]
    contact = None
    for r in decs:
        o = r['obs']
        vis_c = [e for e in expand_units(o.get('visible_enemies', []), rs, ofac) if e['type'] in COMBAT]
        if vis_c or o.get('summary', {}).get('threats_near_hq', 0) > 0:
            contact = r['tick']; break
    if contact is None:
        return dict(contact=None)
    lost = sum(r.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for r in decs if contact <= r['tick'] <= contact + window)
    destr = sum(r.get('reward', {}).get('shaping', {}).get('d_enemy_value_destroyed', 0) for r in decs if contact <= r['tick'] <= contact + window)
    orders = collections.Counter()
    for r in decs:
        if contact <= r['tick'] <= contact + window:
            for c, x in zip(r['commands'], r['results']):
                if x.get('ok', True):
                    orders[c['tool']] += 1
    s0 = at_tick(series_for(m, player), contact)
    return dict(contact=contact, own_v_at_contact=s0['army_v'] if s0 else None,
                vis_v_at_contact=s0['vis_en_v'] if s0 else None,
                value_lost_400=lost, value_destroyed_400=destr, orders_400=dict(orders))

per_match = {}
for m in matches:
    g0, g1 = series_for(m, 0), series_for(m, 1)
    bf0, bc0 = build_timings(m, 0)
    bf1, bc1 = build_timings(m, 1)
    atk0 = attack_episodes(m, 0)
    atk1 = attack_episodes(m, 1)
    # hq idle: decisions where hq queue empty, brass>=worker cost, workers<13, no accepted worker train that decision
    wc = ucost(m['ruleset'], m['factions'][0], 'worker')
    idle = collections.Counter(); idle_tot = collections.Counter()
    for r in m['dec'][0]:
        o = r['obs']; ph = phase(r['tick'])
        workers = sum(1 for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] == 'worker')
        trained_w = any(c['tool'] == 'train' and c.get('unit') == 'worker' and x.get('ok', True) for c, x in zip(r['commands'], r['results']))
        idle_tot[ph] += 1
        if len(o['own']['hq'].get('queue', [])) == 0 and o['resources']['brass'] >= wc and workers < 13 and not trained_w:
            idle[ph] += 1
    # decision cadence
    ticks0 = [r['tick'] for r in m['dec'][0]]
    gaps = [b - a for a, b in zip(ticks0, ticks0[1:])]
    ticks1 = [r['tick'] for r in m['dec'][1]]
    gaps1 = [b - a for a, b in zip(ticks1, ticks1[1:])]
    per_match[m['mid']] = dict(
        outcome=m['outcome'], opp=m['opp'], opp_class=m['opp_class'], ruleset=m['ruleset'], ticks=m['ticks'],
        end_reason=m['end_reason'],
        gemma=dict(workers_at={t: (at_tick(g0, t) or {}).get('workers') for t in (1000, 2000, 4000, 6000, 9000)},
                   army_v_at={t: (at_tick(g0, t) or {}).get('army_v') for t in (2000, 4000, 6000, 9000)},
                   comp_at={t: dict((at_tick(g0, t) or {}).get('comp', {})) for t in (4000, 8000)},
                   first_build=bf0, build_counts=dict(bc0),
                   first_done={bt: first_done_tick(g0, bt) for bt in ('barracks', 'factory', 'depot', 'lab', 'turret', 'refinery', 'bastion')},
                   train_mix=train_mix(m, 0), hq_idle=dict(idle), hq_idle_tot=dict(idle_tot),
                   cadence_median=statistics.median(gaps) if gaps else None,
                   attacks=atk0, contact=contact_windows(m, 0),
                   gathered_end=m['end']['stats']['0']['resources_gathered'],
                   value_lost_end=m['end']['stats']['0']['value_lost'],
                   value_destroyed_end=m['end']['stats']['0']['value_destroyed'],
                   units_built=m['end']['stats']['0']['units_built'], units_lost=m['end']['stats']['0']['units_lost'],
                   mast_income=m['end']['stats']['0'].get('mast_income')),
        opp_stats=dict(workers_at={t: (at_tick(g1, t) or {}).get('workers') for t in (1000, 2000, 4000, 6000, 9000)},
                 army_v_at={t: (at_tick(g1, t) or {}).get('army_v') for t in (2000, 4000, 6000, 9000)},
                 comp_at={t: dict((at_tick(g1, t) or {}).get('comp', {})) for t in (4000, 8000)},
                 first_build=bf1, build_counts=dict(bc1),
                 first_done={bt: first_done_tick(g1, bt) for bt in ('barracks', 'factory', 'depot', 'lab', 'turret', 'refinery', 'bastion')},
                 train_mix=train_mix(m, 1), cadence_median=statistics.median(gaps1) if gaps1 else None,
                 attacks_n=len(atk1), contact=contact_windows(m, 1),
                 gathered_end=m['end']['stats']['1']['resources_gathered'],
                 value_lost_end=m['end']['stats']['1']['value_lost'],
                 units_built=m['end']['stats']['1']['units_built'], units_lost=m['end']['stats']['1']['units_lost'],
                 mast_income=m['end']['stats']['1'].get('mast_income')))

# attack ratio aggregates (gemma, where vis_v>0 i.e. enemy actually seen)
atk_all = [(m['mid'], m['outcome'], m['opp_class'], a) for m in matches for a in per_match[m['mid']]['gemma']['attacks']]
def ratio_bucket(rs_):
    out = collections.Counter()
    for r in rs_:
        if r is None: out['no_visible_enemy'] += 1
        elif r < 0.5: out['<0.5'] += 1
        elif r < 0.8: out['0.5-0.8'] += 1
        elif r < 1.2: out['0.8-1.2'] += 1
        elif r < 2.0: out['1.2-2.0'] += 1
        else: out['>2.0'] += 1
    return dict(out)
atk_agg = dict(
    total=len(atk_all),
    by_outcome={o: ratio_bucket([a['ratio'] for _, oo, _, a in atk_all if oo == o]) for o in 'WLD'},
    by_oppclass={o: ratio_bucket([a['ratio'] for _, _, oo, a in atk_all if oo == o]) for o in ('scripted', 'llm')},
    by_phase={o: ratio_bucket([a['ratio'] for _, _, _, a in atk_all if a['phase'] == o]) for o in ('early', 'mid', 'late')},
    ordered_ratio_by_outcome={o: ratio_bucket([a['ordered_ratio'] for _, oo, _, a in atk_all if oo == o]) for o in 'WLD'},
    outnumbered_examples=[dict(mid=mid, outcome=o, **a) for mid, o, _, a in atk_all if a['ratio'] is not None and a['ratio'] < 0.8][:15],
    far_attacks=[dict(mid=mid, outcome=o, **a) for mid, o, _, a in atk_all if (a['dist_from_own_hq'] or 0) > 40 and a['ratio'] is not None and a['ratio'] < 1.2][:15])

# ---------- 5. loss autopsy turning points ----------
def turning_points(m):
    g0, g1 = series_for(m, 0), series_for(m, 1)
    # army ratio series on gemma ticks
    ratio_series = []
    for s in g0:
        o = at_tick(g1, s['tick'])
        if o and o['army_v'] > 0:
            ratio_series.append((s['tick'], round(s['army_v'] / o['army_v'], 2), s['army_v'], o['army_v']))
    first_below = None
    for i, (t, r, gv, ov) in enumerate(ratio_series):
        if r < 0.6:
            # sustained: all ratios in next 500 ticks <0.8
            fut = [rr for tt, rr, _, _ in ratio_series[i:] if tt <= t + 500]
            if fut and all(x < 0.8 for x in fut):
                first_below = dict(tick=t, ratio=r, gemma_v=gv, opp_v=ov); break
    hq_dmg = next((s['tick'] for s in g0 if s['hq_hp'] < s['hq_max']), None)
    hq_half = next((s['tick'] for s in g0 if s['hq_hp'] < s['hq_max'] / 2), None)
    # biggest 500-tick value-lost window (gemma shaping)
    decs = m['dec'][0]
    best = (0, None)
    for r in decs:
        v = sum(x.get('reward', {}).get('shaping', {}).get('d_own_value_lost', 0) for x in decs if r['tick'] <= x['tick'] <= r['tick'] + 500)
        if v > best[0]: best = (v, r['tick'])
    # gathered gap
    gap_tick = None
    for s in g0:
        o = at_tick(g1, s['tick'])
        if o and s['gathered'] - o['gathered'] <= -500:
            gap_tick = dict(tick=s['tick'], gemma_gathered=s['gathered'], opp_gathered=o['gathered']); break
    # first attack orders
    fa0 = next((a['tick'] for a in per_match[m['mid']]['gemma']['attacks'] if (a['dist_from_own_hq'] or 0) > 25), None)
    fa1 = None
    for r in m['dec'][1]:
        if any(c['tool'] in ('attack', 'attack_move') and x.get('ok', True) for c, x in zip(r['commands'], r['results'])):
            fa1 = r['tick']; break
    return dict(first_army_ratio_below_0p6_sustained=first_below, first_hq_damage=hq_dmg, hq_below_half=hq_half,
                worst_500t_value_lost=dict(value=best[0], tick=best[1]),
                gathered_gap_minus500=gap_tick, gemma_first_far_attack=fa0, opp_first_attack_order=fa1,
                workers_2000=dict(gemma=(at_tick(g0, 2000) or {}).get('workers'), opp=(at_tick(g1, 2000) or {}).get('workers')),
                army_v_4000=dict(gemma=(at_tick(g0, 4000) or {}).get('army_v'), opp=(at_tick(g1, 4000) or {}).get('army_v')))

losses = {m['mid']: turning_points(m) for m in matches if m['outcome'] == 'L'}
draws = {m['mid']: turning_points(m) for m in matches if m['outcome'] == 'D'}

# ---------- 2. PLAN sample (stratified, for manual scoring) ----------
rng = random.Random(7)
sample = []
for outcome in ('W', 'L', 'D'):
    pool = []
    for m in matches:
        if m['outcome'] != outcome: continue
        for di, r in enumerate(m['dec'][0]):
            nonwait = [c for c in r['commands'] if c['tool'] not in ('wait', 'note')]
            if not nonwait: continue
            pool.append((m, di, r))
    rng.shuffle(pool)
    per_match_cap = collections.Counter(); chosen = []
    for m, di, r in pool:
        if per_match_cap[m['mid']] >= 3: continue
        # phase spread: prefer mixing
        chosen.append((m, di, r)); per_match_cap[m['mid']] += 1
        if len(chosen) >= 18: break
    sample.extend(chosen)

with open(OUTDIR / 'plan_sample.txt', 'w') as f:
    for m, di, r in sample:
        o = r['obs']
        f.write(f"=== {m['mid']} [{m['batch']}] outcome={m['outcome']} opp={m['opp']} dec#{di} tick={r['tick']} phase={phase(r['tick'])}\n")
        f.write(f"PLAN: {r.get('thinking','')}\n")
        f.write(f"OBS: brass={o['resources']['brass']} pop={o['resources']['pop']}/{o['resources']['pop_cap']} "
                f"workers={sum(1 for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type']=='worker')} "
                f"army={dict(collections.Counter(u['type'] for u in expand_units(o['own']['units'], m['ruleset'], m['factions'][0]) if u['type'] in COMBAT))} "
                f"bld_done={dict(collections.Counter(b['type'] for b in o['own']['buildings'] if b.get('done',True)))} "
                f"bld_all={dict(collections.Counter(b['type'] for b in o['own']['buildings']))} "
                f"vis_enemies={[(e['id'],e['type'],e['hp']) for e in expand_units(o.get('visible_enemies',[]), m['ruleset'], m['factions'][1])]} "
                f"threats_hq={o.get('summary',{}).get('threats_near_hq')} hq_hp={o['own']['hq']['hp']}\n")
        f.write(f"AVAIL: build={o.get('available',{}).get('build')} train={o.get('available',{}).get('train')} spots={o.get('available',{}).get('build_spots')}\n")
        for c, x in zip(r['commands'], r['results']):
            f.write(f"  CMD {json.dumps(c)} -> {json.dumps(x)}\n")
        up = (r.get('prompt_meta') or {}).get('user_prompt', '')
        rejline = [ln for ln in up.splitlines() if 'REJECTED' in ln or 'Last turn' in ln]
        if rejline: f.write(f"FEEDBACK_SHOWN: {rejline[0][:300]}\n")
        f.write("\n")

out = dict(taxonomy={k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in tax.items()},
           loops=loop_summary, retry=dict(retry_stats), feedback=dict(feedback),
           per_match=per_match, attacks=atk_agg, losses=losses, draws=draws,
           sample_index=[dict(mid=m['mid'], dec=di, tick=r['tick'], outcome=m['outcome']) for m, di, r in sample])
json.dump(out, open(OUTDIR / 'audit_out.json', 'w'), indent=1, default=str)
print(json.dumps(tax['totals'], indent=1))
print('by_error', dict(tax['by_error']))
print('by_know', dict(tax['by_know']))
print('loops', loop_summary['total_loops'], 'retry', dict(retry_stats), 'feedback', dict(feedback))
print('sample n=', len(sample))
