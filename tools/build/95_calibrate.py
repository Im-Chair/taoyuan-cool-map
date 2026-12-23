# -*- coding: utf-8 -*-
"""樹蔭來源校準（需要 venv；不在 run_all 內）：用兩張原地圖的幾何與原樹蔭%，比較各 (樹高, 緩衝) 組合與門檻。
結果印出並寫 work/canopy_calibration.json。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
from canopy import CHM, np  # noqa: E402

cfg = load_config()
P, cc, sh = cfg['paths'], cfg['canopy'], cfg['old_frame_shift_m']
hs, bufs = cc['heights_m'], cc['buffers_m']
cal = jload(P['old_calibration'])
C, M = CHM(P['chm']), metrics.Metrics(P['g10'])
WC_ROAD = {'tree_10': 40, 'tree_15': 50, 'tree_30': 75, 'green_20': 10, 'green_40': 35}
WC_PARK = {'tree_15': 45, 'tree_30': 70, 'green_50': 15}
G_ROAD = {a: cfg['road']['thresholds'][a] for a in ('green_20', 'green_40')}
G_PARK = {'green_50': cfg['park']['thresholds']['green_50']}


def frame(w):
    F, (dx, dy) = OldFrame(cal[w]), sh[w]
    return lambda x, y: (lambda q: (q[0] + dx, q[1] + dy))(F.twd(x, y))


def rank(v):
    v = np.asarray(v, float)
    _, inv, cnt = np.unique(v, return_inverse=True, return_counts=True)
    return (np.cumsum(cnt) - (cnt - 1) / 2)[inv]


def sp(a, b):
    return round(float(np.corrcoef(rank(a), rank(b))[0, 1]), 3)


def score(pairs, cls):
    n = len(pairs)
    a, b = collections.Counter(x for x, _ in pairs), collections.Counter(y for _, y in pairs)
    c = collections.Counter(pairs)
    po = sum(c[(i, i)] for i in cls) / n
    pe = sum(a[i] * b[i] for i in cls) / n / n
    return {'n': n, 'acc': round(100 * po, 1), 'kappa': round((po - pe) / (1 - pe), 3),
            'recall': {i: round(c[(i, i)] / a[i], 2) if a[i] else None for i in cls},
            'prec': {i: round(c[(i, i)] / b[i], 2) if b[i] else None for i in cls}, 'share_new': {i: round(100 * b[i] / n, 1) for i in cls}}


def qmatch(new, ref, cuts):
    return [float(np.quantile(new, float((np.asarray(ref) < c).mean()))) for c in cuts]


res = {}
fa = frame('A')
A = jload(P['old_site'] + '/a/roads.json')
Ag = [[fa(r[9][j], r[9][j + 1]) for j in range(0, len(r[9]), 2)] for r in A]
ref = np.array([r[4] for r in A], float)
X, cen = C.lines(Ag, hs, bufs, center=True)
g10 = [M.line_metrics(p, 20) for p in Ag]
ok = [i for i, m in enumerate(g10) if m['tree'] is not None and m['lst'] is not None]
base = dict(zip(('mean', 'hot_min'), (lambda b: (b['mean'], b['hot_min']))(metrics.heat_baseline([(g10[i]['lst'], A[i][7]) for i in ok]))))
log('市府 5 公里範圍熱度基準', base)
res['heat'] = base
fix = {'mean': cfg['heat']['mean'], 'hot_min': cfg['heat']['hot_min']}
print('道路 Spearman（全部 %d 段；括號為平均絕對差與偏差）' % len(A))
res['road_sp'] = {}
for k, h in enumerate(hs):
    for j, b in enumerate(bufs):
        v = X[:, k, j]
        res['road_sp']['h%d_b%d' % (h, b)] = [sp(v, ref), round(float(np.abs(v - ref).mean()), 2), round(float((v - ref).mean()), 2)]
        print('  h>=%d 緩衝%2d' % (h, b), res['road_sp']['h%d_b%d' % (h, b)])
print('  WorldCover 20 m', sp([g10[i]['tree'] for i in ok], ref[ok]), '（%d 段）；同段樹冠' % len(ok), {'h%d_b%d' % (h, b): sp(X[ok, k, j], ref[ok]) for k, h in enumerate(hs) for j, b in enumerate(bufs)})
old = [A[i][2] for i in ok]
mid = [point_at(p, polylen(p) / 2) for p in Ag]
cb = np.array([(int(mid[i][0] // 1000) + int(mid[i][1] // 1000)) % 2 for i in ok])
ew = np.array([int(mid[i][0] > fa(0, 0)[0]) for i in ok])


def classify(v, th):
    return [metrics.classify_road({'tree': float(v[i]), 'wcg': g10[i]['wcg'], 'lst': g10[i]['lst']}, fix, th) for i in ok]


CL = (1, 2, 3, 4, 0)
s = score(list(zip(old, classify([m['tree'] or 0 for m in g10], WC_ROAD))), CL)
print('WorldCover 版', s)
res['road_worldcover'] = s
res['road'] = {}
for k, h in enumerate(hs):
    for j, b in enumerate(bufs):
        v = X[:, k, j]
        q = qmatch(v[ok], ref[ok], (10, 15, 30))
        ta = dict(G_ROAD, tree_10=10, tree_15=15, tree_30=30)
        tb = dict(G_ROAD, **{n: float(max(1, round(x))) for n, x in zip(('tree_10', 'tree_15', 'tree_30'), q)})
        sa, sb = (score(list(zip(old, classify(v, t))), CL) for t in (ta, tb))
        split = {}
        for nm, part in (('棋盤', cb), ('東西', ew)):
            for tr in (0, 1):
                I = [i for i, c in zip(ok, part) if c == tr]
                qq = qmatch(v[I], ref[I], (10, 15, 30))
                t = dict(G_ROAD, tree_10=qq[0], tree_15=qq[1], tree_30=qq[2])
                pb, pa = classify(v, t), classify(v, ta)
                te = [n for n, c in enumerate(part) if c != tr]
                split['%s%d' % (nm, tr)] = {'q': [round(x, 1) for x in qq], 'b': [score([(old[n], pb[n]) for n in te], CL)[a] for a in ('acc', 'kappa')],
                                            'a': [score([(old[n], pa[n]) for n in te], CL)[a] for a in ('acc', 'kappa')]}
        res['road']['h%d_b%d' % (h, b)] = {'q': [round(x, 1) for x in q], 'a': sa, 'b': sb, 'split': split}
        print('h>=%d 緩衝%d 分位值' % (h, b), [round(x, 1) for x in q], '(a)', sa['acc'], sa['kappa'], '(b)', sb['acc'], sb['kappa'])

# ---- 對位 ----
kk, jj = hs.index(5), bufs.index(10)
smp = list(range(0, len(A), 7))
res['shift_road'] = {}
for d in ((0, 0), (10, 0), (-10, 0), (0, 10), (0, -10), (20, 0), (-20, 0), (0, 20), (0, -20)):
    Y, c = C.lines([Ag[i] for i in smp], [5], [10], shift=d, center=True)
    res['shift_road']['%d,%d' % d] = [sp(Y[:, 0, 0], ref[smp]), round(float(np.nanmean(c)), 2)]
print('對位：道路平移 [Spearman, 中心線平均樹高]', res['shift_road'])

# ---- 公園 ----
fb = frame('B')
B = jload(P['old_site'] + '/b/parks.json')
Bg = [[[fb(q[j], q[j + 1]) for j in range(0, len(q) - (2 if q[:2] == q[-2:] else 0), 2)] for q in p[16]] for p in B]
pref = np.array([p[3] for p in B], float)
land = np.array([1 - p[6] / 100 for p in B])


def parks(d=(0, 0)):
    L = [C.polygon(r, hs, d) for r in Bg]
    return np.minimum(100, np.array([a[0] for a in L]) / land[:, None]), float(np.mean([a[1] for a in L]))


Y, mh = parks()
pm = [M.polygon_metrics(r) for r in Bg]
ih = [i for i, p in enumerate(B) if pm[i]['tree_land'] is not None]
res['park_sp'] = {'h%d' % h: [sp(Y[:, k], pref), round(float(np.abs(Y[:, k] - pref).mean()), 2), round(float((Y[:, k] - pref).mean()), 2)] for k, h in enumerate(hs)}
print('公園 Spearman（162 座）', res['park_sp'], 'WorldCover', sp([pm[i]['tree_land'] for i in ih], pref[ih]), len(ih))
res['shift_park'] = {'%d,%d' % d: [sp(a[:, hs.index(3)], pref), round(m, 2)] for d in ((0, 0), (15, 0), (-15, 0), (0, 15), (0, -15)) for a, m in [parks(d)]}
print('對位：公園平移 [Spearman, 平均樹高]', res['shift_park'], '道路中心線平均樹高', round(float(np.nanmean(cen)), 2))
okp = [i for i in ih if B[i][1] != 5]
op = [B[i][1] for i in okp]


def cpark(v, th):
    return [metrics.classify_park({'tree_land': float(v[i]), 'wcg': pm[i]['wcg']}, th) for i in okp]


CP = (1, 2, 3, 4)
res['park_worldcover'] = score(list(zip(op, cpark([m['tree_land'] or 0 for m in pm], WC_PARK))), CP)
print('公園 WorldCover 版', res['park_worldcover'])
half = np.array([(int(Bg[i][0][0][0] // 1000) + int(Bg[i][0][0][1] // 1000)) % 2 for i in okp])
res['park'] = {}
for k, h in enumerate(hs):
    v = Y[:, k]
    q = qmatch(v[okp], pref[okp], (15, 30))
    ta = dict(G_PARK, tree_15=15, tree_30=30)
    tb = dict(G_PARK, tree_15=float(round(q[0])), tree_30=float(round(q[1])))
    sa, sb = (score(list(zip(op, cpark(v, t))), CP) for t in (ta, tb))
    split = {}
    for tr in (0, 1):
        I = [i for i, c in zip(okp, half) if c == tr]
        qq = qmatch(v[I], pref[I], (15, 30))
        pb, pa = cpark(v, dict(G_PARK, tree_15=qq[0], tree_30=qq[1])), cpark(v, ta)
        te = [n for n, c in enumerate(half) if c != tr]
        split[tr] = {'q': [round(x, 1) for x in qq], 'b': [score([(op[n], pb[n]) for n in te], CP)[a] for a in ('n', 'acc', 'kappa')],
                     'a': [score([(op[n], pa[n]) for n in te], CP)[a] for a in ('n', 'acc', 'kappa')]}
    res['park']['h%d' % h] = {'q': [round(x, 1) for x in q], 'a': sa, 'b': sb, 'split': split}
    print('公園 h>=%d 分位值' % h, [round(x, 1) for x in q], '\n   (a)', sa, '\n   (b)', sb, '\n   分半', split)
jdump(res, P['work'] + '/canopy_calibration.json')
log('完成')
