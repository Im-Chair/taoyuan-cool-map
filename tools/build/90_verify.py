# -*- coding: utf-8 -*-
"""步驟 6：驗證（只讀，不改資料）。與兩張原地圖比對、各區統計、抽樣反算座標、索引與 PNG 檢查。"""
import csv, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import compare  # noqa: E402

cfg = load_config()
P = cfg['paths']
polys, DI, org = load_districts(cfg)
SITE = P['site'] + '/d/'
IX = jload(P['site'] + '/index.json')
C = collections.Counter
D = {k: {f: jload(SITE + '%s/%s.json' % (k, f)) for f in ('roads', 'parks', 'trees', 'base', 'cool')} for k in KEYS}
SUM = {d['key']: d for d in IX['districts']}
random.seed(20261223)
bad = []


def check(ok, msg):
    if not ok:
        bad.append(msg)


def png(p):
    b = open(p, 'rb').read()
    assert b[:8] == b'\x89PNG\r\n\x1a\n'
    i, idat, w, h = 8, b'', 0, 0
    while i < len(b):
        n, t = struct.unpack('>I4s', b[i:i + 8])
        d = b[i + 8:i + 8 + n]
        assert zlib.crc32(t + d) & 0xffffffff == struct.unpack('>I', b[i + 8 + n:i + 12 + n])[0]
        if t == b'IHDR':
            w, h = struct.unpack('>II', d[:8])
        if t == b'IDAT':
            idat += d
        i += 12 + n
    raw = zlib.decompress(idat)
    assert len(raw) == h * (w + 1) and not any(raw[r * (w + 1)] for r in range(h))
    return w, h


print('## 各區：段數 km｜一般/走得涼/有些樹蔭/旁邊有綠/需要涼 %｜優先km｜公園(有名)｜級1-4｜樹｜涼適點 戶外/室內｜KB roads parks trees base cool veg')
for k in KEYS:
    d, s = SUM[k], SUM[k]['sum']
    R, Q, T = D[k]['roads'], D[k]['parks'], D[k]['trees']
    check(len(R) == len(T['road']) == s['roads'], k + ' 路段索引')
    check(len(Q) == len(T['park']) == s['parks'], k + ' 公園索引')
    check(all(len(r) == 11 and len(r[9]) >= 4 and len(r[9]) % 2 == 0 and all(type(v) is int for v in r[9]) for r in R), k + ' 路段格式')
    check(all(len(p) == 20 and p[16] and all(len(g) >= 8 and len(g) % 2 == 0 for g in p[16]) for p in Q), k + ' 公園格式')
    check(all(r[2] is None for r in R) if d['noHeat'] else sum(r[2] is None for r in R) < .02 * len(R), k + ' 無分級')
    check(all(0 <= i < len(T['species']) for r in T['road'] if r for i, _ in r[2]) and all(0 <= i < len(T['species']) for p in T['park'] if p for i, _ in p[3]), k + ' 樹種索引')
    check(all(r[10] == (t[1] if t else 0) for r, t in zip(R, T['road'])), k + ' 每百公尺株數')
    w, h = png(SITE + k + '/veg.png')
    v = d['veg']
    check(abs((v[2] - v[0]) / w - (v[3] - v[1]) / h) < 1e-6 and max(w, h) <= 1000, k + ' veg')
    for f in ('roads', 'parks', 'trees', 'base', 'cool'):
        b = open(SITE + '%s/%s.json' % (k, f), 'rb').read()
        check(b[:3] != b'\xef\xbb\xbf' and len(b) == d['bytes'][f], k + f + ' 檔案')
    print(NAME[k], s['roads'], round(s['road_m'] / 1000), s['cat_pct'], round((s['pri_m'] or 0) / 1000, 1), '%d(%d)' % (s['parks'], s['parks_named']), s['park_cls'],
          s['trees'], '%d/%d' % (s['cool_out'], s['cool_in']), [round(d['bytes'][f] / 1024) for f in ('roads', 'parks', 'trees', 'base', 'cool', 'veg')],
          'd', s['d_any'], s['d_shade'], s['in500_any'], s['in500_shade'], '無分級km', round(s['none_m'] / 1000, 1))
c = IX['city']
print('全市', c['roads'], round(c['road_m'] / 1000), c['cat_pct'], round(c['pri_m'] / 1000), c['parks'], c['parks_named'], c['park_cls'], c['park_none'], '樹', c['trees'], '涼適點', c['cool_out'], c['cool_in'])
check(sum(SUM[k]['sum']['trees'] for k in KEYS) == c['trees'], '樹木合計')

print('## 校園樹木')
SA = jload(P['work'] + '/school_trees_assign.json')
for k in KEYS:
    s, o = SUM[k]['sum'], org[k]
    b = open(SITE + k + '/school_trees.json', 'rb').read()
    S = json.loads(b.decode('utf-8'))
    check(b[:3] != b'\xef\xbb\xbf' and len(b) == SUM[k]['bytes']['school_trees'], k + ' school_trees 檔案')
    check(set(S) == {'meta', 'species', 'schools', 'pts'} and len(S['pts']) == S['meta']['n'] == s['school_trees'] == SA['n'][k], k + ' 校園樹木株數')
    check(len(S['schools']) == s['school_trees_schools'], k + ' 校園樹木校數')
    check(all(len(p) in (4, 5) and all(type(v) is int for v in p[:4]) and 0 <= p[2] < len(S['species']) and 0 <= p[3] < len(S['schools'])
              and (len(p) == 4 or (type(p[4]) is str and p[4] and p[4] != '無')) for p in S['pts']), k + ' 校園樹木格式')
    far = [p for p in random.sample(S['pts'], min(20, len(S['pts']))) if DI.at(o[0] + p[0], o[1] - p[1]) != k]
    check(not far, k + ' 校園樹木界內 %s' % far[:3])
    print(NAME[k], s['school_trees'], '株', s['school_trees_schools'], '校')
total = sum(SUM[k]['sum']['school_trees'] for k in KEYS)
check(total == c['school_trees'] == SA['stat']['總數'] - SA['stat'].get('市界外', 0), '校園樹木合計')
print('全市', c['school_trees'], '株', c['school_trees_schools'], '校；中間表', SA['stat'])

print('## 點位疊圖')
PL = jload(P['work'] + '/point_layers.json')
addresses = [t['address'].strip() for t in csv.DictReader(open(P['protected_trees_csv'], encoding='utf-8-sig')) if len(t['address'].strip()) >= 6]
def near(k, x, y):    # 檔內座標取整到公尺，歸區用的是原座標；界線上的點容許 1 m
    ok = DI.at(x, y) == k
    if not ok and any(DI.at(x + dx, y + dy) == k for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
        log('界線 1 m 內', k, x, y)
        return True
    return ok


for layer, counts in PL['n'].items():
    for k in KEYS:
        o = org[k]
        b = open(SITE + '%s/%s.json' % (k, layer), 'rb').read()
        S = json.loads(b.decode('utf-8'))
        check(b[:3] != b'\xef\xbb\xbf' and len(b) == SUM[k]['bytes'][layer], k + layer + ' 檔案')
        grouped = layer + '_points' in PL['points']
        n = sum(len(p[2]) for p in S['pts']) if grouped else len(S['pts'])
        check(n == S['meta']['n'] == SUM[k]['sum'][layer] == counts[k], k + layer + ' 筆數')
        if grouped:
            check(len(S['pts']) == SUM[k]['sum'][layer + '_points'] == PL['points'][layer + '_points'][k], k + layer + ' 點數')
        check(all(len(p) == (3 if grouped else 7) and all(type(v) is int for v in p[:2 if grouped else 3]) and near(k, o[0] + p[0], o[1] - p[1]) for p in S['pts']), k + layer + ' 格式或界內')
        if layer == 'protected_trees':
            check(not any(a in b.decode('utf-8') for a in addresses), k + ' 受保護樹木檔不得含門牌')
    st = PL['stat'][layer]
    check(c[layer] == sum(counts.values()) == st['total'] - len(st['outside']), layer + ' 合計')
    print(layer, c[layer], '界外', len(st['outside']), '與登記行政區不同', len(st['district_diff']), [counts[k] for k in KEYS])

print('## 森林面圖層')
FL = jload(P['work'] + '/forest_layers.json')
BOUNDS = {d['key']: d['bounds'] for d in IX['districts']}
for layer, counts in FL['n'].items():
    src = C()
    for f in jload(os.path.join(P['forest_dir'], layer + '.geojson'))['features']:
        src[f['properties']['district']] += f['properties']['area_ha']
    for k in KEYS:
        b = open(SITE + '%s/%s.json' % (k, layer), 'rb').read()
        S = json.loads(b.decode('utf-8'))
        x0, y0, x1, y1 = BOUNDS[k]
        ha = sum(f[0][-1] for f in S['feats'])
        check(b[:3] != b'\xef\xbb\xbf' and len(b) == SUM[k]['bytes'][layer], k + layer + ' 檔案')
        check(len(S['feats']) == S['meta']['n'] == SUM[k]['sum'][layer] == counts[k], k + layer + ' 圖徵數')
        check(all(r and all(len(q) >= 6 and len(q) % 2 == 0 and x0 - 2 <= min(q[0::2]) and max(q[0::2]) <= x1 + 2
                            and y0 - 2 <= min(q[1::2]) and max(q[1::2]) <= y1 + 2 for q in r) for _, r in S['feats']), k + layer + ' 座標界內')
        if layer == 'forest_compartment':
            check(bool(S['lines']) == bool(S['feats']) and all(len(q) >= 4 and x0 - 2 <= min(q[0::2]) and max(q[0::2]) <= x1 + 2
                  and y0 - 2 <= min(q[1::2]) and max(q[1::2]) <= y1 + 2 for q in S['lines']), k + layer + ' 界線')
        check(abs(ha - src[k]) <= .01 * src[k] and abs(SUM[k]['sum'][layer + '_ha'] - ha) < .1, k + layer + ' 面積 %.1f／%.1f' % (ha, src[k]))
    print(layer, IX['city'][layer], '圖徵', IX['city'][layer + '_ha'], '公頃；來源', round(sum(src.values()), 1), '略去', len(FL['dropped'][layer]))

print('## 抽樣反算')
for k in KEYS:
    o = org[k]
    for r in random.sample([r for r in D[k]['roads'] if r[0]], 2):
        g = r[9]
        i = len(g) // 4 * 2
        lon, lat = twd97_to_wgs84(o[0] + g[i], o[1] - g[i + 1])
        q = DI.at(*wgs84_to_twd97(lon, lat))
        L = [(g[i], g[i + 1]) for i in range(0, len(g), 2)]
        check(abs(polylen(L) - r[7]) <= max(4, .06 * r[7]), '長度 %s %s %s' % (k, r[0], (polylen(L), r[7])))
        print(' ', NAME[k], r[0], r[1], round(lon, 5), round(lat, 5), '→', NAME.get(q))
        check(q == k, '界內 %s %s' % (k, r[0]))
    p = random.choice([p for p in D[k]['parks'] if p[0]])
    e, n = o[0] + p[14], o[1] - p[15]
    print(' ', NAME[k], '公園', p[0], p[2], 'm2', [round(v, 5) for v in twd97_to_wgs84(e, n)], '→', NAME.get(DI.at(e, n)))
    check(DI.at(e, n) == k, '公園界內 ' + p[0])

m = compare.run(cfg, org, {k: (D[k]['roads'], D[k]['parks']) for k in KEYS})
check(IX.get('method', {}).get('match', {}).get('road', {}).get('acc') == m['road']['acc'], 'index.method 與現況不符，請重跑 60_method.py')
TA = jload(P['work'] + '/tree_assign.json')
print('## 樹木', TA['stat'], '界外', len(TA['outside']))
print('## 檢查', '全部通過' if not bad else bad)
sys.exit(1 if bad else 0)
