# -*- coding: utf-8 -*-
"""步驟 1：公園綠地 → work/parks_<區>.json（幾何 TWD97、所有原始指標、設施）。"""
import csv
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403

cfg = load_config()
P, pc = cfg['paths'], cfg['park']
polys, DI, _ = load_districts(cfg)
lo = [min(DI.bb[k][i] for k in KEYS) - 1000 for i in (0, 1)]
hi = [max(DI.bb[k][i] for k in KEYS) + 1000 for i in (2, 3)]


def clean(n):
    n = re.sub(r'\s+', ' ', n or '').strip()
    n = re.sub(r'^(桃園市)?(..區)\s*(?=\S*(公園|綠地|樹木銀行))', lambda m: '' if m.group(2) in KEY_OF else m.group(0), n)
    n = re.sub(r'\s*[（(]\s*', '（', n)
    return re.sub(r'\s*[)）]', '）', n)


def rings97(r):
    return [[wgs84_to_twd97(*q[:2]) for q in (g[:-1] if g[0] == g[-1] else g)] for g in r['rings'] if len(g) > 3]


def in_box(b):
    return b[2] > lo[0] and b[0] < hi[0] and b[3] > lo[1] and b[1] < hi[1]


log('讀取綠地與水域')
cand, play, pitch = [], [], []
want = set(pc['classes']) | set(pc['named_only_classes'])
excl = re.compile(pc['exclude_name_regex'])
for r in jlines(P['overture'] + '/green.jsonl'):
    c = r['class']
    if c not in want and c not in ('playground', 'pitch'):
        continue
    if not (120 < r['rings'][0][0][0] < 122.5 and 24 < r['rings'][0][0][1] < 26):
        continue
    R = rings97(r)
    if not R or not in_box(bbox(R)):
        continue
    if c == 'playground':
        play.append(inner_point(R))
    elif c == 'pitch':
        pitch.append(inner_point(R))
    else:
        n = clean(r['name'])
        if (c in pc['named_only_classes'] and not n) or excl.search(n):
            continue
        cand.append({'id': r['id'], 'n': n, 'c': c, 'R': [R], 'a': poly_area(R)})

# 同名且相距 merge_same_name_m 內（或同一 id 的不同部分）合併為一座
par = list(range(len(cand)))


def find(i):
    while par[i] != i:
        par[i] = par[par[i]]
        i = par[i]
    return i


grp = collections.defaultdict(list)
for i, c in enumerate(cand):
    grp[c['id']].append(i)
    if c['n']:
        grp[norm(c['n'])].append(i)
for ids in grp.values():
    for u in range(len(ids)):
        for v in range(u):
            a, b = cand[ids[u]], cand[ids[v]]
            if a['id'] == b['id'] or min(ringdist(x, y, b['R'][0]) for x, y in a['R'][0][0]) <= pc['merge_same_name_m']:
                par[find(ids[u])] = find(ids[v])
merged = collections.defaultdict(list)
for i in range(len(cand)):
    merged[find(i)].append(cand[i])
parks, drop = [], collections.Counter()
for g in merged.values():
    g.sort(key=lambda q: (-q['a'], q['id']))
    a = sum(q['a'] for q in g)
    if a < pc['min_area_m2']:
        drop['面積不足'] += 1
        continue
    polysR = [q['R'][0] for q in g]
    rings = [r for R in polysR for r in R]
    # 以內部取樣點多數決定行政區
    x1, y1, x2, y2 = bbox(rings)
    cnt = collections.Counter()
    st = max(3.0, math.sqrt((x2 - x1) * (y2 - y1)) / 16)
    y = y1 + st / 2
    while y < y2:
        x = x1 + st / 2
        while x < x2:
            if inside(x, y, rings):
                cnt[DI.at(x, y)] += 1
            x += st
        y += st
    if not cnt:
        cnt[DI.at(*inner_point(polysR[0]))] += 1
    k = cnt.most_common(1)[0][0]
    if k is None:
        drop['市界外'] += 1
        continue
    n = min((q['n'] for q in g if q['n']), key=len, default='')
    n = pc['rename'].get(k + ':' + n, n)
    parks.append({'id': g[0]['id'], 'n': n, 'c': g[0]['c'], 'k': k, 'area': a, 'rings': rings, 'pt': inner_point(polysR[0]), 'parts': len(g)})
# 無名綠地落在有名公園內 → 視為重複
PI = PolyIndex([p['rings'] for p in parks], tol=0)
keep = []
for i, p in enumerate(parks):
    if not p['n'] and any(j != i and parks[j]['n'] and parks[j]['area'] > p['area'] for j in PI.hits(*p['pt'])):
        drop['無名且在有名公園內'] += 1
    else:
        keep.append(p)
parks = keep
log('公園', len(parks), '有名', sum(bool(p['n']) for p in parks), '剔除', dict(drop))

wat = []
for r in jlines(P['overture'] + '/water.jsonl'):
    if r['kind'] == 'poly' and r['subtype'] not in ('ocean', 'human_made'):
        R = rings97(r)
        if R and in_box(bbox(R)):
            wat.append(R)
WI = PolyIndex(wat, tol=0)
M = metrics.Metrics(P['g10'])


def water_share(R):
    x1, y1, x2, y2 = bbox(R)
    s = max(3, min(10, math.sqrt((x2 - x1) * (y2 - y1)) / 40))
    n = w = 0
    y = y1 + s / 2
    while y < y2:
        x = x1 + s / 2
        while x < x2:
            if inside(x, y, R):
                n += 1
                w += bool(WI.hits(x, y))
            x += s
        y += s
    return 100.0 * w / n if n else 0.0


toil, out, cin, cwd = PointGrid(100), PointGrid(100), [], []
for r in jlines(P['gov'] + '/toilets_taoyuan.jsonl'):
    if r['type2'] in pc['toilet_type2']:
        toil.add(*wgs84_to_twd97(r['lon'], r['lat']), '無障礙' in r['type'])
for r in jlines(P['gov'] + '/coolspots_taoyuan.jsonl'):
    q = wgs84_to_twd97(r['lon'], r['lat'])
    if r['isoutdoor'] == '1':
        out.add(*q)
    else:
        cin.append(q)
    if r['waterdispenser'] == '1':
        cwd.append(q)


def near(g, R, d):
    x1, y1, x2, y2 = bbox(R)
    return [q[2] for q in g.box(x1 - d, y1 - d, x2 + d, y2 + d) if polydist(q[0], q[1], R) <= d]


def dmin(L, R, pt):
    """最近點到公園邊界；以代表點距離剪枝"""
    rad = max(math.hypot(x - pt[0], y - pt[1]) for r in R for x, y in r)
    b = 1e18
    for d, x, y in sorted((math.hypot(x - pt[0], y - pt[1]), x, y) for x, y in L):
        if d - rad > b:
            break
        b = min(b, polydist(x, y, R))
    return b


for i, p in enumerate(parks):
    R = p['rings']
    p.update({'px' if a == 'n' else a: b for a, b in M.polygon_metrics(R, pc['min_px'], pc['small_buffer_m']).items()})
    p['water'] = water_share(R)
    t = near(toil, R, pc['toilet_m'])
    p['wc'], p['wca'] = len(t), int(any(t))
    p['outc'] = int(bool(near(out, R, pc['outdoor_cool_m'])))
    p['din'], p['dwd'] = dmin(cin, R, p['pt']), dmin(cwd, R, p['pt'])
    b = bbox(R)
    p['play'] = int(any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(x, y, R) for x, y in play))
    p['court'] = int(any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(x, y, R) for x, y in pitch))
    p['info'] = ''
log('指標與設施完成')


# 市府清單：同區、正規化名稱相同（或別名表）才對接
def key(n):
    n = unicodedata.normalize('NFKC', n).replace('臺', '台')
    n = re.sub(r'\(.*?\)|\s', '', n)
    return re.sub(r'^(中壢|平鎮|八德|桃園|大溪|龍潭|楊梅|蘆竹|龜山|大園|觀音|新屋|復興)區', '', n)


idx = collections.defaultdict(list)
for p in parks:
    if p['n']:
        idx[(p['k'], key(p['n']))].append(p)
miss, hit = [], 0
for f, kind in (('148726/特色遊戲場.csv', 'play'), ('148726/埤塘公園.csv', 'pond'), ('156398/zzzzzzz.csv', 'pet')):
    for r in csv.DictReader(open(P['gov_raw'] + '/' + f, encoding='utf-8-sig')):
        k, n = KEY_OF.get(r['區域'].strip()), r['公園名稱'].strip()
        al = pc['gov_alias'].get('%s:%s' % (k, n))
        k2, n2 = al.split(':') if al and ':' in al else (k, al or n)
        L = idx.get((k2, key(n2)), [])
        if not L:                           # 寵物公園清單的地圖連結帶座標：取座標落在範圍內（或 gov_coord_m 內）的公園
            q = re.findall(r'!3d([\d.]+)!4d([\d.]+)', r.get('地標') or '')
            if q:
                x, y = wgs84_to_twd97(float(q[-1][1]), float(q[-1][0]))
                L = [a for a in parks if a['n'] and a['k'] == k and polydist(x, y, a['rings']) <= pc['gov_coord_m']]
                L = sorted(L, key=lambda a: polydist(x, y, a['rings']))[:1]
        if not L:
            miss.append((k, n))
            continue
        hit += 1
        p = max(L, key=lambda q: q['area'])
        if kind == 'play':
            p['play'] = 1
        t = [s for s in re.split(r'[、/，,;；\n]', re.sub(r'\s+', '', r['設施'] or '')) if s]
        s = ''
        for q in t:
            if len(s) + len(q) > pc['info_max_chars']:
                break
            s += ('、' if s else '') + q
        if s:
            s = ('寵物設施：' if kind == 'pet' else '') + s
            if s not in p['info']:
                p['info'] += ('；' if p['info'] else '') + s
log('市府清單對上', hit, '未對上', len(miss), miss)
for k in KEYS:
    L = sorted((p for p in parks if p['k'] == k), key=lambda p: (-p['area'], p['id']))
    for p in L:
        p['rings'] = [[[round(x, 1), round(y, 1)] for x, y in r] for r in p['rings']]
    jdump(L, P['work'] + '/parks_%s.json' % k)
log('各區', {k: sum(p['k'] == k for p in parks) for k in KEYS})
