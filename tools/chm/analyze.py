# usage: python -I analyze.py <WORK>
# Reproduce the original road/park shade% from the Meta CHM windows fetched by fetch.py.
import sys, json, math
import numpy as np, rasterio
from rasterio.warp import transform
from rasterio.features import rasterize

W = sys.argv[1]
RAW = W + '/city/raw/chm_probe'
HS = [1, 2, 3, 5]
BUFS = [2, 3, 5, 8, 10, 15, 20, 30]


def load(name):
    with rasterio.open(RAW + '/chm_%s.tif' % name) as ds:
        return ds.read(1), ds.transform


def to_px(xy, E0, N0, T, shift=(0, 0)):
    xy = np.asarray(xy, float)
    mx, my = transform('EPSG:32651', 'EPSG:3857', E0 + xy[:, 0] + shift[0], N0 - xy[:, 1] + shift[1])
    return np.c_[(np.asarray(mx) - T.c) / T.a, (np.asarray(my) - T.f) / T.e]


def rank(a):
    u, inv, cnt = np.unique(a, return_inverse=True, return_counts=True)
    return (np.cumsum(cnt) - (cnt - 1) / 2)[inv]


def pear(a, b):
    return float(np.corrcoef(a, b)[0, 1]) if np.std(a) and np.std(b) else float('nan')


def stats(pred, ref, cuts):
    p = np.round(pred)
    qc = np.quantile(p, [(ref < c).mean() for c in cuts])  # quantile-matched cuts
    return dict(sp=round(pear(rank(p), rank(ref)), 3), pe=round(pear(p, ref), 3),
                mae=round(float(np.abs(p - ref).mean()), 2), bias=round(float((p - ref).mean()), 2),
                agree=round(float((np.digitize(p, cuts) == np.digitize(ref, cuts)).mean()), 3),
                agree_qm=round(float((np.digitize(p, qc) == np.digitize(ref, cuts)).mean()), 3),
                qm_cuts=[round(float(x), 1) for x in qc])


def seg_dist(px, py, pts):
    d = np.full(px.shape, np.inf)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay
        L = vx * vx + vy * vy
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / L, 0, 1) if L else 0
        d = np.minimum(d, np.hypot(px - ax - t * vx, py - ay - t * vy))
    return d


def road_fracs(img, pts_list, g, bufs):
    out = np.zeros((len(pts_list), len(bufs), len(HS)))
    center = []
    for i, pts in enumerate(pts_list):
        r = bufs[-1] / g + 1
        c0, r0 = np.floor(pts.min(0) - r).astype(int)
        c1, r1 = np.ceil(pts.max(0) + r).astype(int)
        c0, r0 = max(c0, 0), max(r0, 0)
        sub = img[r0:r1, c0:c1]
        yy, xx = np.mgrid[r0:r0 + sub.shape[0], c0:c0 + sub.shape[1]]
        d = seg_dist(xx + .5, yy + .5, pts) * g
        for j, b in enumerate(bufs):
            v = sub[d <= b]
            out[i, j] = [(v >= h).mean() * 100 for h in HS]
        center.append(sub[d <= 1.5].mean())
    return out, float(np.mean(center))


res = {}
# ---------- roads, window A ----------
img, T = load('A')
E0, N0 = 328520.42, 2765250.01
g = T.a * math.cos(math.radians(24.993))
roads = json.load(open(W + '/ab-site/a/roads.json', encoding='utf-8-sig'))
sel = []
for rd in roads:
    xy = np.array(rd[9], float).reshape(-1, 2)
    if len(xy) >= 2 and np.abs(xy).max() <= 1000:
        sel.append((rd, xy))
ref = np.array([r[0][4] for r in sel], float)
length = np.array([r[0][7] for r in sel], float)
allpts = np.concatenate([x for _, x in sel])
idx = np.cumsum([len(x) for _, x in sel])[:-1]


def pts_for(shift):
    return np.split(to_px(allpts, E0, N0, T, shift), idx)


F, center = road_fracs(img, pts_for((0, 0)), g, BUFS)
CUTS = [10, 15, 30]
table = {}
for j, b in enumerate(BUFS):
    for k, h in enumerate(HS):
        table[(h, b)] = stats(F[:, j, k], ref, CUTS)
print('roads n=%d ref mean=%.1f median=%.0f zero=%.3f classes=%s' % (
    len(sel), ref.mean(), np.median(ref), (ref == 0).mean(), np.bincount(np.digitize(ref, CUTS), minlength=4).tolist()))
print('spearman/mae grid (rows h, cols buf %s)' % BUFS)
for h in HS:
    print('h=%d ' % h + ' '.join('%.2f/%.1f' % (table[(h, b)]['sp'], table[(h, b)]['mae']) for b in BUFS))
bs = max(table, key=lambda k: table[k]['sp'])
bm = min(table, key=lambda k: table[k]['mae'])
print('best_sp h,buf', bs, table[bs])
print('best_mae h,buf', bm, table[bm])
j, k = BUFS.index(bs[1]), HS.index(bs[0])
long = length >= 50
print('len>=50m n=%d' % long.sum(), stats(F[long, j, k], ref[long], CUTS))
res['roads'] = dict(n=len(sel), best_sp=[bs, table[bs]], best_mae=[bm, table[bm]],
                    grid={'h%d_b%d' % kk: v for kk, v in table.items()})
# alignment check: shift test
sh = {}
for s in [(0, 0), (10, 0), (-10, 0), (0, 10), (0, -10), (25, 0), (-25, 0), (0, 25), (0, -25)]:
    f, c = road_fracs(img, pts_for(s), g, [bs[1]])
    sh['%d,%d' % s] = (stats(f[:, 0, k], ref, CUTS)['sp'], round(c, 2))
print('shift test (dE,dN): spearman, centerline mean h', sh)
res['shift'] = sh

# ---------- parks, window B ----------
img, T = load('B')
E0, N0 = 319799.66, 2763921.31
g = T.a * math.cos(math.radians(24.98))
bx, by = json.load(open(RAW + '/meta.json'))['B_center_local']
parks = json.load(open(W + '/ab-site/b/parks.json', encoding='utf-8-sig'))
psel = []
for p in parks:
    rings = [np.array(r, float).reshape(-1, 2) for r in p[16]]
    a = np.concatenate(rings)
    if np.abs(a - [bx, by]).max() <= 1030:
        psel.append((p, rings))
pref = np.array([p[0][3] for p in psel], float)


def park_fracs(shift):
    out, means = [], []
    for p, rings in psel:
        mask = np.zeros(img.shape, bool)
        for r in rings:
            q = to_px(r, E0, N0, T, shift)
            geom = {'type': 'Polygon', 'coordinates': [q.tolist() + [q[0].tolist()]]}
            mask ^= rasterize([geom], out_shape=img.shape).astype(bool)
        v = img[mask]
        out.append([(v >= h).mean() * 100 for h in HS])
        means.append(v.mean())
    return np.array(out), float(np.mean(means))


P, pm = park_fracs((0, 0))
ptab = {h: stats(P[:, k], pref, [15, 30]) for k, h in enumerate(HS)}
print('parks n=%d ref mean=%.1f' % (len(psel), pref.mean()))
for h in HS:
    print('h=%d' % h, ptab[h])
hb = max(ptab, key=lambda h: ptab[h]['sp'])
kb = HS.index(hb)
print('pairs ref->pred(h=%d)' % hb, [(int(a), int(round(b))) for a, b in zip(pref, P[:, kb])])
psh = {}
for s in [(10, 0), (-10, 0), (0, 10), (0, -10), (25, 0), (-25, 0), (0, 25), (0, -25)]:
    q, m = park_fracs(s)
    psh['%d,%d' % s] = (stats(q[:, kb], pref, [15, 30])['mae'], round(m, 2))
print('park shift test mae, mean h:', (ptab[hb]['mae'], round(pm, 2)), psh)
print('mean h: park polygons %.2f (window B) ; road centerline %.2f (window A)' % (pm, center))
res['parks'] = dict(n=len(psel), by_h=ptab, mean_h=pm, shift=psh)
res['road_center_mean_h'] = center
json.dump(res, open(RAW + '/result.json', 'w', encoding='utf-8'), indent=1)
