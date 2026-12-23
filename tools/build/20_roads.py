# -*- coding: utf-8 -*-
"""步驟 2：可步行道路切段、歸區、算原始指標與店家機構數 → work/roads_<區>.jsonl。不做任何分級。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

cfg = load_config()
P, rc, pr = cfg['paths'], cfg['road'], cfg['priority']
polys, DI, _ = load_districts(cfg)
M = metrics.Metrics(P['g10'])
pois = PointGrid(50)
for r in jlines(P['overture'] + '/places.jsonl'):
    if (r['confidence'] or 0) >= pr['poi_min_confidence']:
        pois.add(*wgs84_to_twd97(r['lon'], r['lat']))
log('店家機構點', pois.n)
NP = [p for k in KEYS for p in jload(P['work'] + '/parks_%s.json' % k) if p['n']]
PI = PolyIndex([p['rings'] for p in NP], tol=0)


def clean(n):
    n = re.sub(r'\s*\([^()一-鿿]*\)', '', re.sub(r'\s+', ' ', n or '')).strip()
    m = re.search(r'name:zh=(\S+)', n)
    return m.group(1) if m else n


ok, alley = set(rc['classes']), tuple(rc['alley_from'])
files = {k: open(P['work'] + '/roads_%s.jsonl.tmp' % k, 'w', encoding='utf-8', newline='') for k in KEYS}
st = collections.Counter()
cnt = collections.Counter()
for r in jlines(P['overture'] + '/roads.jsonl'):
    c = 'alley' if (r['class'], r['subclass']) == alley else r['class'] if r['class'] in ok else None
    if c is None:
        continue
    g = [wgs84_to_twd97(*q[:2]) for q in r['geom']]
    L = polylen(g)
    if r['subclass'] in rc['exclude_subclass'] or (rc['exclude_private'] and r.get('private')) or (rc['exclude_tunnel'] and r.get('is_tunnel')):
        if DI.at(*point_at(g, L / 2)):
            why = r['subclass'] if r['subclass'] in rc['exclude_subclass'] else 'private' if r.get('private') else 'tunnel'
            st['剔除 %s km' % why] += L / 1000
        continue
    if L < rc['min_len_m']:
        st['過短段數'] += 1
        continue
    n = max(1, int(math.floor(L / rc['piece_m'] + 0.5)))
    name = clean(r['name'])
    for i, p in enumerate(split_line(g, n)):
        l = polylen(p)
        m = point_at(p, l / 2)
        k = DI.at(*m)
        if k is None:
            st['市界外小段'] += 1
            continue
        nm = name
        if not nm and c in ('footway', 'path', 'pedestrian'):
            h = PI.hits(*m)
            if h:
                nm = min((NP[j] for j in h), key=lambda q: q['area'])['n'] + ' 步道'
        o = {'id': '%s#%d' % (r['id'], i), 'n': nm, 'c': c, 'L': round(l, 1), 'm': [round(m[0], 1), round(m[1], 1)],
             'g': [[round(x, 1), round(y, 1)] for x, y in p], 'poi': len(pois.near_line(p, pr['poi_buffer_m']))}
        for a, b in M.line_metrics(p, rc['buffer_m']).items():
            o['px' if a == 'n' else a] = round(b, 3) if isinstance(b, float) else b
        files[k].write(json.dumps(o, ensure_ascii=False, separators=(',', ':')) + '\n')
        cnt[k] += 1
for k, f in files.items():
    f.close()
    os.replace(P['work'] + '/roads_%s.jsonl.tmp' % k, P['work'] + '/roads_%s.jsonl' % k)
log('切段', sum(cnt.values()), dict(cnt))
log({a: round(b, 1) for a, b in st.items()})
