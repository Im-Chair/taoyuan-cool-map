# -*- coding: utf-8 -*-
"""步驟 3d：農業部森林「面」圖層 → site-data/d/<區>/<圖層>.json、work/forest_layers.json。
只供地圖套疊，不參與道路與公園的分級。輸入 GeoJSON（WGS84）的圖徵已帶區代碼 district 與面積 area_ha，不再做區界切分。
沒有資料的區輸出空的 feats。只挑下列欄位輸出，其他欄位一律不帶出。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

MIN_COMPARTMENT_HA = 1      # 林班與鄰市界線不一致造成的細片
SOURCE = '農業部林業及自然保育署 '
# 圖層鍵（同時是檔名與 index.json 摘要欄位）：資料集名稱、輸出的屬性欄位（順序即前端索引，最後一欄固定是面積）
LAYERS = {
    'protection_forest': ('全臺保安林分布概略圖', ('pf_id', 'local_name', 'type', 'area_ha')),
    'plantation': ('國有林造林地籍圖', ('species', 'forest_year', 'year_ad', 'station', 'elev_low', 'elev_high', 'area_ha')),
    'forest_type': ('第四次森林資源調查全島森林林型分布圖', ('type_name', 'area_ha')),
    'forest_compartment': ('國有林事業區林班地籍圖', ('working_circle', 'compartment', 'branch', 'area_ha')),
}


def value(v):
    if isinstance(v, str):
        return ' '.join(v.split())
    return int(v) if isinstance(v, float) and v == int(v) else v


def rings(geometry, o):
    """所有多邊形的外環與內環攤平成一串（前端用 evenodd 填色）；取整到公尺後不足三點的環捨棄。"""
    polys = geometry['coordinates'] if geometry['type'] == 'MultiPolygon' else [geometry['coordinates']]
    out = []
    for poly in polys:
        for ring in poly:
            p = to_local([wgs84_to_twd97(*q[:2]) for q in ring], o)
            if len(p) > 1 and p[0] == p[-1]:
                p = p[:-1]
            if len(p) > 2:
                out.append(flat(p))
    return out


def boundary_lines(feats, step=8, tol=15):
    """相鄰林班共用的界線只留一份（否則兩條虛線錯位疊在一起會看成實線）。
    沿各環每 step 公尺取點，離先前圖徵的界線不到 tol 公尺的部分略去，其餘接成折線。"""
    grid, lines = {}, []

    def covered(q):
        cx, cy = q[0] // tol, q[1] // tol
        return any((q[0] - a) ** 2 + (q[1] - b) ** 2 <= tol * tol
                   for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b in grid.get((cx + i, cy + j), ()))

    for _, rr in feats:
        new = []
        for r in rr:
            v = [(r[i], r[i + 1]) for i in range(0, len(r), 2)]
            pts = [v[0]]
            for a, b in zip(v, v[1:] + v[:1]):
                n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / step)))
                pts += [(int(round(a[0] + (b[0] - a[0]) * t / n)), int(round(a[1] + (b[1] - a[1]) * t / n))) for t in range(1, n + 1)]
            seen = [covered(q) for q in pts]
            run = []
            for i, q in enumerate(pts):
                # 前後各多接一點，讓折線和已畫的界線接得起來
                if not seen[i] or (i and not seen[i - 1]) or (i + 1 < len(pts) and not seen[i + 1]):
                    run.append(q)
                    continue
                if len(run) > 1:
                    lines.append(run)
                run = []
            if len(run) > 1:
                lines.append(run)
            new += pts
        for q in new:                       # 整個圖徵處理完才登記，不和自己比
            grid.setdefault((q[0] // tol, q[1] // tol), []).append(q)
    return [flat(simplify(x, 3)) for x in lines]


cfg = load_config()
P = cfg['paths']
_, _, org = load_districts(cfg)
A = {'n': {}, 'ha': {}, 'types': {}, 'dropped': {}}
for layer, (title, fields) in LAYERS.items():
    rows = {k: [] for k in KEYS}
    dropped = []
    for f in jload(os.path.join(P['forest_dir'], layer + '.geojson'))['features']:
        p = f['properties']
        k = p['district']
        if layer == 'forest_compartment' and p['area_ha'] < MIN_COMPARTMENT_HA:
            dropped.append([k, p['area_ha']])
            continue
        r = rings(f['geometry'], org[k])
        if not r:
            dropped.append([k, p['area_ha']])
            continue
        rows[k].append([[value(p.get(a)) for a in fields], r])
    A['n'][layer], A['ha'][layer], A['dropped'][layer] = {}, {}, dropped
    for k in KEYS:
        R = sorted(rows[k], key=lambda x: (-x[0][-1], [str(v) for v in x[0]]))
        ha = round(sum(x[0][-1] for x in R), 1)
        meta = {'source': SOURCE + title, 'fetched': cfg['dates']['forest'], 'n': len(R), 'ha': ha}
        out = {'meta': meta, 'feats': R}
        if layer == 'forest_compartment':
            out['lines'] = boundary_lines(R)
        jdump(out, P['site'] + '/d/%s/%s.json' % (k, layer))
        A['n'][layer][k], A['ha'][layer][k] = len(R), ha
        if layer == 'forest_type':
            A['types'][k] = {x[0][0]: x[0][-1] for x in R}
    log(layer, '圖徵', sum(A['n'][layer].values()), '面積', round(sum(A['ha'][layer].values()), 1), '略去', len(dropped),
        round(sum(d[1] for d in dropped), 1), A['ha'][layer])
jdump(A, P['work'] + '/forest_layers.json')
