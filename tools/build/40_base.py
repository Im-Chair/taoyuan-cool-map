# -*- coding: utf-8 -*-
"""步驟 4：底圖 base.json、綠覆蓋 veg.png、涼適點 cool.json（與分級門檻無關）。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

cfg = load_config()
P, bc = cfg['paths'], cfg['base']
polys, DI, org = load_districts(cfg)
SITE = P['site'] + '/d/'
BOX = {k: (DI.bb[k][0] - bc['margin_m'], DI.bb[k][1] - bc['margin_m'], DI.bb[k][2] + bc['margin_m'], DI.bb[k][3] + bc['margin_m']) for k in KEYS}


def hit(a, b):
    return a[2] > b[0] and a[0] < b[2] and a[3] > b[1] and a[1] < b[3]


def clip_line_box(p, B):
    return clip_line_poly(p, lambda x, y: B[0] <= x <= B[2] and B[1] <= y <= B[3], 50.0)


layers = {k: collections.defaultdict(list) for k in KEYS}


def add_line(g, name, tol=bc['simplify_m']):
    if len(g) < 2:
        return
    b = bbox([g])
    for k in KEYS:
        if hit(b, BOX[k]):
            for q in clip_line_box(g, BOX[k]):
                q = to_local(simplify(q, tol), org[k])
                if len(q) > 1:
                    layers[k][name].append(flat(q))


# ---- 水域：外環與洞的方向相反（nonzero 填色時洞會鏤空） ----
def add_poly(rings, tol, amin):
    b = bbox(rings[:1])
    for k in KEYS:
        B = BOX[k]
        if not hit(b, B):
            continue
        for i, r in enumerate(rings):
            q = clip_ring_box(r, *B) if not (B[0] <= b[0] and B[1] <= b[1] and b[2] <= B[2] and b[3] <= B[3]) else r
            if len(q) < 3 or abs(ring_area(q)) < amin:
                if i == 0:
                    break
                continue
            q = to_local(simplify_ring(q, tol), org[k])
            if len(q) > 1 and q[0] == q[-1]:
                q.pop()
            if len(q) < 3:
                if i == 0:
                    break
                continue
            if (ring_area(q) > 0) != (i == 0):
                q.reverse()
            layers[k]['water'].append(flat(q))


river = collections.defaultdict(list)
for r in jlines(P['overture'] + '/water.jsonl'):
    if r['kind'] == 'poly':
        if r['subtype'] == 'human_made':
            continue
        R = [[wgs84_to_twd97(*q[:2]) for q in g[:-1]] for g in r['rings'] if len(g) > 3]
        if R and (r['subtype'] == 'ocean' or 0 < abs(ring_area(R[0]))):
            add_poly(R, bc['simplify_m'], bc['min_water_m2'])
    elif r['class'] == 'river' and r['name']:
        g = r.get('geom') or r.get('line')
        river[re.sub(r'\s*\(.*', '', r['name'])].append([wgs84_to_twd97(*q[:2]) for q in g])
for n, L in sorted(river.items()):
    if '隧道' not in n and sum(polylen(p) for p in L) >= bc['min_river_m']:
        for p in L:
            add_line(p, 'river')
log('水域完成')
ex = re.compile(bc['rail_exclude_name_regex'])
for r in jlines(P['overture'] + '/rail.jsonl'):
    if r['class'] in bc['rail_classes'] and not (r['name'] and ex.search(r['name'])):
        add_line([wgs84_to_twd97(*q[:2]) for q in r['geom']], 'rail')
for r in jlines(P['overture'] + '/roads.jsonl'):
    if r['class'] in ('motorway', 'trunk') and r['subclass'] != 'link':
        add_line([wgs84_to_twd97(*q[:2]) for q in r['geom']], 'motorway')

# ---- 區界與鄰區界線 ----
for k in KEYS:
    layers[k]['edge'] = [flat(to_local(simplify_ring(r, 2.0), org[k])) for r in polys[k]]
    own = SegGrid(250)
    own.add_rings(polys[k], 0)
    B = BOX[k]
    for j in KEYS:
        if j != k and hit(DI.bb[j], B):
            for r in polys[j]:
                for q in clip_line_poly(r + [r[0]], lambda x, y: B[0] <= x <= B[2] and B[1] <= y <= B[3] and not own.nearest(x, y, 8), 50.0):
                    q = to_local(simplify(q, 4.0), org[k])
                    if len(q) > 1:
                        layers[k]['neigh'].append(flat(q))
log('線層完成')

# ---- 地標標籤 ----
off = {}
for f in ('coolspots', 'toilets'):
    for r in jlines(P['gov'] + '/%s_taoyuan.jsonl' % f):
        for k, n in DISTRICTS:
            if k not in off and n + '公所' in r['name'] and '里' not in r['name'] and '停車' not in r['name']:
                q = wgs84_to_twd97(r['lon'], r['lat'])
                if DI.at(*q) == k:
                    off[k] = q
sta = {k: {} for k in KEYS}
for r in jlines(P['overture'] + '/infra.jsonl'):
    if r['class'] in ('railway_station', 'railway_halt', 'subway_station') and r['name'] and r['name'] not in bc['station_exclude']:
        q = wgs84_to_twd97(r['lon'], r['lat'])
        k = DI.at(*q)
        if k and '航廈' in r['name'] and r['class'] != 'subway_station':
            continue
        if k:
            n = r['name'] if r['name'].endswith('站') else r['name'] + ('站' if r['class'] == 'subway_station' else '車站')
            if r['class'] != 'subway_station' and r['name'] == '桃園' and k == 'zhongli':
                continue                                     # 高鐵站與捷運站同點，標捷運的「高鐵桃園站」即可
            sta[k][n] = (r['class'] == 'subway_station', q)
for k in KEYS:
    gap = max(DI.bb[k][2] - DI.bb[k][0], DI.bb[k][3] - DI.bb[k][1]) / 16
    got = []

    def put(t, q, kind):
        if len(got) < bc['label_max'] and all(math.hypot(q[0] - a[1][0], q[1] - a[1][1]) >= gap for a in got) and all(a[0] != t for a in got):
            got.append((t, q, kind))
            return True
        return False
    for t, lon, lat, kind in bc['extra_labels']:
        q = wgs84_to_twd97(lon, lat)
        if DI.at(*q) == k:
            put(t, q, kind)
    if k in off:
        put(NAME[k] + '公所', off[k], 'o')
    parks = [p for p in jload(P['work'] + '/parks_%s.json' % k) if p['n']]
    for p in parks[:bc['label_park_min']]:
        put(p['n'], p['pt'], 'p')
    for t, (sub, q) in sorted(sta[k].items(), key=lambda a: (a[1][0], a[0])):
        put(t, q, 's')
    for p in parks[bc['label_park_min']:]:
        if len(got) >= 12:
            break
        if p['area'] >= 5000 or len(got) < bc['label_min']:
            put(p['n'], p['pt'], 'p')
    if len(got) < bc['label_min']:            # 公園與車站太少的區（復興）以里名補足
        L = []
        for f in jload(P['villages'])['features']:
            if f['properties']['district'] == NAME[k]:
                g = f['geometry']
                for poly in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']):
                    R = [[wgs84_to_twd97(*q[:2]) for q in r[:-1]] for r in poly]
                    L.append((-poly_area(R), f['properties']['village'], inner_point(R)))
        for a, t, q in sorted(L):
            if len(got) < bc['label_min']:
                put(t, q, 'v')
    layers[k]['label'] = [[t] + list(to_local([q], org[k])[0]) + [kind] for t, q, kind in got]

# ---- 綠覆蓋底圖 ----
M = metrics.Metrics(P['g10'])
W, PX, X0, Y0 = metrics.W, metrics.PX, metrics.X0, metrics.Y0
v2k = {v['vid']: KEY_OF[v['district']] for v in jload(P['village_stats'])['villages']}
runs = collections.defaultdict(list)
for vid, L in M.grid.village_runs().items():
    if vid in v2k:
        runs[v2k[vid]].extend(L)
green = bytes(1 if 1 <= i <= 4 else 0 for i in range(256))
veg = {}
for k in KEYS:
    c0, c1 = min(s % W for s, n in runs[k]), max((s + n - 1) % W for s, n in runs[k])
    r0, r1 = min(s // W for s, n in runs[k]), max(s // W for s, n in runs[k])
    f = 1
    while max(c1 - c0 + 1, r1 - r0 + 1) / f > bc['veg_max_px']:
        f += 1
    w, h = (c1 - c0) // f + 1, (r1 - r0) // f + 1
    acc = [bytearray(w) for _ in range(h)]
    for s, n in runs[k]:
        row, c = acc[(s // W - r0) // f], s % W - c0
        for i, b in enumerate(M.p1[s:s + n].translate(green), c):
            if b:
                row[i // f] += 1
    lv = f * f
    os.makedirs(SITE + k, exist_ok=True)
    size = write_png(SITE + k + '/veg.png', w, h, acc, [tuple(bc['veg_color'])] * (lv + 1), [round(bc['veg_alpha'] * i / lv) for i in range(lv + 1)])
    x0, y0 = X0 + c0 * PX - org[k][0], org[k][1] - (Y0 - r0 * PX)
    veg[k] = [x0, y0, x0 + w * f * PX, y0 + h * f * PX]
    log('veg', k, w, 'x', h, '每像素', f * 10, 'm', size)

# ---- 涼適點 ----
cool = {k: [] for k in KEYS}
lost = []
for r in jlines(P['gov'] + '/coolspots_taoyuan.jsonl'):
    q = wgs84_to_twd97(r['lon'], r['lat'])
    k = DI.at(*q)
    if not k:
        lost.append(r['name'])
        continue
    x, y = to_local([q], org[k])[0]
    cool[k].append([r['name'], x, y] + [int(r[f] == '1') for f in ('isoutdoor', 'airconditioning', 'waterdispenser', 'seats', 'restroom')]
                   + [unicodedata.normalize('NFKC', r['address'] or '').strip(), (r['openinghours'] or '').strip(), int(r['isaccessible'] == '1')])
sz = {}
for k in KEYS:
    ly = layers[k]
    out = [[n, ly[n]] for n in ('edge', 'neigh', 'water', 'river', 'rail', 'motorway', 'label')] + [['veg', veg[k]]]
    sz[k] = (jdump(out, SITE + k + '/base.json'), jdump(cool[k], SITE + k + '/cool.json'), len(cool[k]), len(ly['label']))
log('base／cool 大小、涼適點、標籤', sz)
log('涼適點不在市界內', len(lost), lost[:10])
