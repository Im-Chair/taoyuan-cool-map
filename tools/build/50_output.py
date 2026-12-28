# -*- coding: utf-8 -*-
"""步驟 5：由中間表分級、算摘要，輸出 roads.json／parks.json／trees.json／index.json（含步驟 3b 的校園樹木株數）。
換樹蔭來源：在 config 的 extra 加入 CSV（id,新欄位），改 shade_field 與 thresholds，只重跑本步驟。"""
import csv, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

cfg = load_config()
P, rc, pr, pc, wk = cfg['paths'], cfg['road'], cfg['priority'], cfg['park'], cfg['walk']
polys, DI, org = load_districts(cfg)
NOHEAT = set(cfg['no_heat'])
SITE = P['site'] + '/d/'


def extra(kind):
    """額外欄位：CSV 第一欄 id，其餘欄位為數值；空白＝缺值"""
    d = collections.defaultdict(dict)
    for f in cfg['extra'][kind]:
        f = f if os.path.isabs(f) else os.path.join(cfg['_root'], f)
        for g in sorted(glob.glob(f)):
            for r in csv.DictReader(open(g, encoding='utf-8-sig')):
                i = r.pop('id')
                d[i].update({a: float(b) if b not in ('', None) else None for a, b in r.items()})
    return d


xr, xp = extra('road'), extra('park')
roads = {k: list(jlines(P['work'] + '/roads_%s.jsonl' % k)) for k in KEYS}
parks = {k: jload(P['work'] + '/parks_%s.json' % k) for k in KEYS}
for k in KEYS:
    for r in roads[k]:
        r.update(xr.get(r['id'], ()))
    for p in parks[k]:
        p.update(xp.get(p['id'], ()))
allr = [r for k in KEYS for r in roads[k]]
allp = [p for k in KEYS for p in parks[k]]
log('中間表', len(allr), len(allp))

# ---- 道路分級 ----
S, G, H = rc['shade_field'], rc['green_field'], rc['heat_field']
if not any(r.get(S) is not None for r in allr) or not any(p.get(pc['shade_field']) is not None for p in allp):
    sys.exit('找不到樹蔭欄位：%s／%s（請先跑 25_canopy.py）' % (S, pc['shade_field']))
miss = sum(r.get(S) is None for r in allr)
if miss > .01 * len(allr):
    sys.exit('%d 段沒有 %s：中間表已重算但樹冠 CSV 沒有更新，請重跑 25_canopy.py' % (miss, S))
base = metrics.heat_baseline([(r.get(H), r['L']) for r in allr])
for a in ('mean', 'hot_min'):
    if cfg['heat'].get(a) is not None:
        base[a] = cfg['heat'][a]
for k in KEYS:
    for r in roads[k]:
        r['k'] = k
        r['cat'] = None if k in NOHEAT else metrics.classify_road({'tree': r.get(S), 'wcg': r.get(G), 'lst': r.get(H)}, base, rc['thresholds'])
        r['dens'] = 100.0 * r['poi'] / (r['L'] + pr['length_offset_m'])
c4 = [(r['dens'], r['L']) for r in allr if r['cat'] == 4]
dmin = wquant(c4, 1 - pr['top_share'])
for r in allr:
    r['pri'] = int(r['cat'] == 4 and r['dens'] >= dmin)
log('熱度基準', base, '優先門檻(點/百公尺)', round(dmin, 3))

# ---- 公園分級 ----
for p in allp:
    p['cls'] = metrics.classify_park({'tree_land': p.get(pc['shade_field']), 'wcg': p.get(pc['green_field'])}, pc['thresholds'])


def mean(v):
    v = [a for a in v if a is not None]
    return sum(v) / len(v) if v else None


pm = {k: mean(p.get(pc['heat_field']) for p in parks[k] if p['n']) for k in KEYS}
pm_all = mean(p.get(pc['heat_field']) for p in allp if p['n'])

# ---- 住宅街道到公園距離 ----
named = [p for p in allp if p['n']]
far = {}
for tag, L in (('any', named), ('shade', [p for p in named if p['cls'] == 1])):
    gr, pi = SegGrid(500), PolyIndex([p['rings'] for p in L], tol=0)
    for i, p in enumerate(L):
        gr.add_rings(p['rings'], i)
    for r in allr:
        if r['c'] in wk['classes']:
            x, y = r['m']
            h = None if pi.hits(x, y) else gr.nearest(x, y, 60000)
            r['d_' + tag] = h[0] if h else 0.0
log('到公園距離完成')

TA = jload(P['work'] + '/tree_assign.json')


def diff(v, b):
    return None if v is None or b is None else round(v - b, 1) + 0.0


def wavg(L, f):
    v = [(r.get(f), r['L']) for r in L if r.get(f) is not None]
    w = sum(b for _, b in v)
    return sum(a * b for a, b in v) / w if w else None


def toplist(L, cat, city):
    g = collections.defaultdict(list)
    for r in L:
        if r['n']:
            g[(r['k'], r['n'])].append(r)
    out = []
    for (k, n), q in g.items():
        m = sum(r['L'] for r in q if r['cat'] == cat)
        if m > 0:
            out.append((-m, n, k, q))
    out.sort(key=lambda a: a[:3])
    return [[n, ri(-m), ri(sum(r['L'] for r in q)), ri(wavg(q, S)), diff(wavg(q, H), base['mean'])] + ([k] if city else []) for m, n, k, q in out[:10]]


def summary(R, Q, ks):
    tot = sum(r['L'] for r in R)
    cm = [sum(r['L'] for r in R if r['cat'] == c) for c in range(5)]
    cl = sum(cm)
    walk = [r for r in R if r['c'] in wk['classes']]
    wl = sum(r['L'] for r in walk)
    nm = [p for p in Q if p['n']]
    gt = collections.Counter(t[2] for k in ks for t in PT[k])
    heat = wavg(R, H)
    d = {'roads': len(R), 'road_m': ri(tot), 'cat_m': [ri(v) for v in cm] if cl else None, 'none_m': ri(tot - cl),
         'cat_pct': [round(100 * v / cl, 1) for v in cm] if cl else None,
         'pri_m': ri(sum(r['L'] for r in R if r['pri'])) if cl else None,
         'shade': r1(wavg(R, S)), 'green': r1(wavg(R, G)), 'heat': r1(heat, 2),
         'need_top': toplist(R, 4, len(ks) > 1), 'cool_top': toplist(R, 1, len(ks) > 1),
         'parks': len(Q), 'parks_named': len(nm), 'park_m2': ri(sum(p['area'] for p in Q)),
         'park_cls': [sum(p['cls'] == c for p in nm) for c in (1, 2, 3, 4)], 'park_none': sum(p['cls'] is None for p in nm),
         'park_heat': r1(mean(p.get(pc['heat_field']) for p in nm), 2),
         'walk_m': ri(wl), 'd_any': ri(wquant([(r['d_any'], r['L']) for r in walk], .5)),
         'd_shade': ri(wquant([(r['d_shade'], r['L']) for r in walk], .5)),
         'in500_any': round(100 * sum(r['L'] for r in walk if r['d_any'] <= wk['within_m']) / wl, 1) if wl else None,
         'in500_shade': round(100 * sum(r['L'] for r in walk if r['d_shade'] <= wk['within_m']) / wl, 1) if wl else None,
         'trees': sum(len(PT[k]) for k in ks), 'trees_gt': [gt[i] for i in range(1, 6)],
         'trees_road': sum(sum(TA['road'].get(r['id'], {}).values()) for r in R),
         'trees_park': sum(sum(TA['park'][p['id']][0].values()) for p in Q if p['id'] in TA['park']),
         'cool_out': sum(c[3] for k in ks for c in CO[k]), 'cool_in': sum(1 - c[3] for k in ks for c in CO[k]),
         'cool_water': sum(c[5] for k in ks for c in CO[k]),
         'school_trees': sum(SA['n'][k] for k in ks),
         'school_trees_schools': len({s for k in ks for s in SA['schools'][k]})}
    d.update({layer: sum(n[k] for k in ks) for layer, n in list(PL['n'].items()) + list(PL['points'].items())})
    for layer, n in FL['n'].items():                      # 森林面圖層：圖徵數與面積（公頃）
        d[layer] = sum(n[k] for k in ks)
        d[layer + '_ha'] = round(sum(FL['ha'][layer][k] for k in ks), 1)
    by = collections.Counter()
    for k in ks:
        by.update(FL['types'][k])
    d['forest_type_by'] = {t: round(v, 1) for t, v in sorted(by.items(), key=lambda a: (-a[1], a[0]))}
    return d


PT = {k: jload(P['work'] + '/trees_%s.json' % k) for k in KEYS}
CO = {k: jload(SITE + k + '/cool.json') for k in KEYS}
SA = jload(P['work'] + '/school_trees_assign.json')
PL = jload(P['work'] + '/point_layers.json')
FL = jload(P['work'] + '/forest_layers.json')
meta = {'source': '桃園市政府養護工程處 桃園市樹木普查資料庫 https://itree.oram.gov.tw', 'fetched': cfg['dates']['trees']}
ds = []
for k in KEYS:
    o = org[k]
    R, Q = roads[k], parks[k]
    noh = k in NOHEAT
    # 樹種索引（該區樹點、路段、公園用到的全部樹種，依株數遞減）
    sc = collections.Counter(t[3] for t in PT[k])
    for r in R:
        for s in TA['road'].get(r['id'], ()):
            sc[s] += 0
    for p in Q:
        for s in TA['park'].get(p['id'], ((),))[0]:
            sc[s] += 0
    sp = sorted(sc, key=lambda s: (-sc[s], s))
    ix = {s: i for i, s in enumerate(sp)}

    def top(c, n):
        return [[ix[s], v] for s, v in sorted(c.items(), key=lambda a: (-a[1], ix[a[0]]))[:n]]
    rr, rt = [], []
    for r in R:
        c = TA['road'].get(r['id'])
        n = sum(c.values()) if c else 0
        per = round(100.0 * n / r['L'], 1) if n else 0
        g = to_local(simplify([tuple(q) for q in r['g']], rc['simplify_m']), o)
        if len(g) < 2:
            g = to_local([r['g'][0], r['g'][-1]], o)
            if len(g) < 2:
                g = [g[0], (g[0][0] + 1, g[0][1])]
        rr.append([r['n'], r['c'], r['cat'], r['pri'], ri(r.get(S)), ri(r.get(G)), None if noh else diff(r.get(H), base['mean']),
                   ri(r['L']), r['poi'], flat(g), per])
        rt.append([n, per, top(c, 3)] if n else 0)
    pp, pt = [], []
    for p in Q:
        rings = [to_local(simplify_ring([tuple(q) for q in g], pc['simplify_m']), o) for g in p['rings']]
        rings = [flat(g + [g[0]]) for g in rings if len(g) > 2]
        x, y = to_local([p['pt']], o)[0]
        h = p.get(pc['heat_field'])
        pp.append([p['n'], p['cls'], ri(p['area']), ri(p.get(pc['shade_field'])), ri(p.get(pc['green_field'])), diff(h, pm[k]), ri(p['water']),
                   p['wc'], p['wca'], p['outc'], ri(p['din']), ri(p['dwd']), p['play'], p['court'], x, y, rings, p['info'], r1(h), diff(h, pm_all)])
        c = TA['park'].get(p['id'])
        pt.append([sum(c[0].values()), len(c[0]), c[2], top(c[0], 5), c[1]] if c else 0)
    pts = [list(to_local([(t[0], t[1])], o)[0]) + [t[2]] for t in PT[k]]
    sz = {'roads': jdump(rr, SITE + k + '/roads.json'), 'parks': jdump(pp, SITE + k + '/parks.json'),
          'trees': jdump({'meta': dict(meta, n=len(pts)), 'species': sp, 'pts': pts, 'road': rt, 'park': pt}, SITE + k + '/trees.json')}
    for f in ['base.json', 'cool.json', 'school_trees.json', 'veg.png'] + [layer + '.json' for layer in list(PL['n']) + list(FL['n'])]:
        sz[f.split('.')[0]] = os.path.getsize(SITE + k + '/' + f)
    b = DI.bb[k]
    ds.append({'key': k, 'name': NAME[k], 'origin': list(o), 'bounds': [math.floor(b[0] - o[0]), math.floor(o[1] - b[3]), math.ceil(b[2] - o[0]), math.ceil(o[1] - b[1])],
               'veg': dict(map(tuple, jload(SITE + k + '/base.json')))['veg'], 'noHeat': noh, 'bytes': sz, 'sum': summary(R, Q, [k])})
    log(k, sz)
index = {
    'version': 1, 'crs': 'EPSG:3826', 'districts': ds, 'city': summary(allr, allp, KEYS),
    'rules': {'road': {'shade_field': S, 'green_field': G, 'buffer_m': rc['buffer_m'], 'thresholds': rc['thresholds']},
              'heat': {'mean': round(base['mean'], 4), 'hot_min': round(base['hot_min'], 4), 'p667': round(base['p667'], 4),
                       'basis': '市府 5 公里範圍基準（固定值）' if cfg['heat'].get('mean') is not None else '全市可步行道路，依長度加權'},
              'priority': dict(pr, density_min=round(dmin, 3), basis='全市「需要涼」路段，依長度加權'),
              'park': {a: pc[a] for a in ('shade_field', 'green_field', 'thresholds', 'min_area_m2', 'toilet_m', 'outdoor_cool_m', 'tree_tol_m')},
              'walk': wk},
    'display': cfg['display'], 'dates': cfg['dates']}
log('index.json', jdump(index, P['site'] + '/index.json'))
c = index['city']
log('全市', {a: c[a] for a in ('roads', 'road_m', 'cat_pct', 'none_m', 'pri_m', 'parks', 'parks_named', 'park_cls', 'trees', 'cool_out', 'cool_in', 'd_any', 'd_shade', 'in500_any', 'in500_shade')})
