# -*- coding: utf-8 -*-
"""步驟 3：普查樹木歸區、指派給路段與公園 → work/trees_<區>.json、work/tree_assign.json。"""
import csv
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

cfg = load_config()
P, tc = cfg['paths'], cfg['tree']
polys, DI, _ = load_districts(cfg)


def num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return 0.0
    return v if math.isfinite(v) else 0.0


byname, allg, ids = collections.defaultdict(lambda: SegGrid(50)), SegGrid(50), []
for k in KEYS:
    for r in jlines(P['work'] + '/roads_%s.jsonl' % k):
        t = len(ids)
        ids.append(r['id'])
        allg.add_line(r['g'], t)
        for n in names_of(r['n']):
            byname[n].add_line(r['g'], t)
parks = [p for k in KEYS for p in jload(P['work'] + '/parks_%s.json' % k)]
PI = PolyIndex([p['rings'] for p in parks], tol=cfg['park']['tree_tol_m'])
log('索引完成 路段', len(ids), '公園', len(parks))
types = set(tc['road_types'])
pts = {k: [] for k in KEYS}
R = collections.defaultdict(collections.Counter)
Q = collections.defaultdict(lambda: [collections.Counter(), [0] * 5, 0.0])
st = collections.Counter()
out = []
for t in csv.DictReader(open(P['trees_csv'], encoding='utf-8-sig')):
    if t['source'] == 'list_only':
        continue
    st['總數'] += 1
    x, y = wgs84_to_twd97(float(t['lon']), float(t['lat']))
    k = DI.at(x, y)
    if k is None:
        st['市界外'] += 1
        out.append([t['no'], t['county'], round(float(t['lon']), 6), round(float(t['lat']), 6)])
        continue
    g = int(num(t['growingType']))
    s = t['speciesName'].strip()
    st['區名不一致'] += t['county'].strip() != NAME[k]
    pts[k].append([round(x, 1), round(y, 1), g, s, num(t['carbonFixation'])])
    if t['locaType'] in types:
        st['行道樹'] += 1
        h = None
        for n in names_of(t['road']):
            if n in byname:
                q = byname[n].nearest(x, y, tc['same_name_m'])
                if q and (h is None or q[0] < h[0]):
                    h = q
        st['行道樹同名'] += h is not None
        h = h or allg.nearest(x, y, tc['any_road_m'])
        if h:
            R[ids[h[1]]][s] += 1
            st['行道樹已指派'] += 1
    h = PI.hits(x, y)
    if h:                                    # 多座重疊時給面積最小者
        q = Q[parks[min(h, key=lambda i: (parks[i]['area'], i))]['id']]
        q[0][s] += 1
        if 1 <= g <= 5:
            q[1][g - 1] += 1
        q[2] += num(t['carbonFixation'])
        st['公園樹'] += 1
for k in KEYS:
    jdump(pts[k], P['work'] + '/trees_%s.json' % k)
jdump({'road': {a: dict(b) for a, b in R.items()}, 'park': {a: [dict(b[0]), b[1], round(b[2], 1)] for a, b in Q.items()},
       'stat': dict(st), 'outside': out}, P['work'] + '/tree_assign.json')
log(dict(st))
log({k: len(pts[k]) for k in KEYS})
log('市界外', out[:12])
