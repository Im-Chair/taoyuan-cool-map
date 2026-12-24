# -*- coding: utf-8 -*-
"""步驟 3b：校園樹木依座標歸區 → site-data/d/<區>/school_trees.json、work/school_trees_assign.json。
只供地圖疊圖，不參與道路與公園的分級。"""
import csv
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

cfg = load_config()
P = cfg['paths']
_, DI, org = load_districts(cfg)
META = {'source': '教育部校園樹木資訊平台 https://edutreemap.moe.edu.tw/trees/', 'fetched': cfg['dates']['school_trees']}

rows = {k: [] for k in KEYS}
st = collections.Counter()
out, diff = [], collections.Counter()
for t in csv.DictReader(open(P['school_trees_csv'], encoding='utf-8-sig')):
    st['總數'] += 1
    lon, lat = float(t['lon']), float(t['lat'])
    x, y = wgs84_to_twd97(lon, lat)
    k = DI.at(x, y)
    if k is None:
        st['市界外'] += 1
        out.append([t['tree_no'], t['school_name'], lon, lat])
        continue
    if t['district'].strip() != NAME[k]:
        st['區名不一致'] += 1
        diff[(t['school_name'], t['district'].strip(), NAME[k])] += 1
    note = ' '.join(t['note'].split())
    rows[k].append((t['school_id'], int(t['tree_no']), x, y, t['school_name'], t['species_name'].strip(), '' if note == '無' else note))

A = {'n': {}, 'schools': {}}
for k in KEYS:
    R = sorted(rows[k])                                     # 依學校代碼、樹編號，輸出順序固定
    sp = [s for s, _ in sorted(collections.Counter(r[5] for r in R).items(), key=lambda a: (-a[1], a[0]))]
    sc = list(dict.fromkeys(r[4] for r in R))
    si, ci = {s: i for i, s in enumerate(sp)}, {s: i for i, s in enumerate(sc)}
    pts = []
    for _, _, x, y, name, species, note in R:
        q = list(to_local([(x, y)], org[k])[0]) + [si[species], ci[name]]
        pts.append(q + [note] if note else q)
    size = jdump({'meta': dict(META, n=len(pts)), 'species': sp, 'schools': sc, 'pts': pts}, P['site'] + '/d/%s/school_trees.json' % k)
    A['n'][k] = len(pts)
    A['schools'][k] = sorted({r[0] for r in R})
    log(k, '株', len(pts), '校', len(A['schools'][k]), 'bytes', size)
A['stat'] = dict(st)
A['outside'] = out
A['district_diff'] = [list(a) + [n] for a, n in sorted(diff.items())]
jdump(A, P['work'] + '/school_trees_assign.json')
log(dict(st))
log('區名不一致', A['district_diff'])
log('市界外', out[:12])
