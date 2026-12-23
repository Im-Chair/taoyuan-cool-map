# -*- coding: utf-8 -*-
"""步驟 2b（需要 venv：numpy、rasterio）：由 1 m 樹冠高度算每段道路、每座公園的樹冠占比
→ work/canopy_road_<區>.csv（id,c<h>_<緩衝>）、canopy_park_<區>.csv（id,c<h>,c<h>_land,mean_h）。"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
from canopy import CHM  # noqa: E402

cfg = load_config()
P, cc = cfg['paths'], cfg['canopy']
hs, bufs = cc['heights_m'], cc['buffers_m']
C = CHM(P['chm'])


def fmt(v):
    return '' if v is None or v != v else '%.2f' % v


for k in KEYS:
    ids, geo = [], []
    for r in jlines(P['work'] + '/roads_%s.jsonl' % k):
        ids.append(r['id'])
        geo.append(r['g'])
    A = C.lines(geo, hs, bufs)
    with open(P['work'] + '/canopy_road_%s.csv' % k, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id'] + ['c%d_%d' % (h, b) for h in hs for b in bufs])
        for i, a in zip(ids, A):
            w.writerow([i] + [fmt(v) for v in a.ravel()])
    Q = jload(P['work'] + '/parks_%s.json' % k)
    with open(P['work'] + '/canopy_park_%s.csv' % k, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id'] + ['c%d' % h for h in hs] + ['c%d_land' % h for h in hs] + ['mean_h'])
        for p in Q:
            v, m, n = C.polygon(p['rings'], hs, (0, 0), cfg['park']['min_px'], cfg['park']['small_buffer_m'])
            land = 1 - p['water'] / 100
            w.writerow([p['id']] + [fmt(a) for a in v] + [fmt(min(100.0, a / land) if land > .02 else None) for a in v] + [fmt(m)])
    log(k, len(ids), len(Q))
