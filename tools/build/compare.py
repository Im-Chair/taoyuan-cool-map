# -*- coding: utf-8 -*-
"""成品與兩張原地圖（原市府 5 公里涼爽地圖、原中壢區公園地圖）的比對；60_method.py（寫入 index）與 90_verify.py 共用。"""
import random
from common import *  # noqa: F403


class Score(dict):
    def __init__(self, n, acc, k):
        super().__init__(n=n, acc=acc, kappa=k)

    def __str__(self):
        return '%(n)d 對 吻合 %(acc).1f%% kappa %(kappa).2f' % self


def run(cfg, org, data):
    """data = {區: (roads, parks)} → {'road','priority','park': {n, acc, kappa}, 'share'}"""
    # ---- 與原市府 5 公里涼爽地圖 ----
    P = cfg['paths']
    out = {}
    C = collections.Counter
    random.seed(20261223)
    cal = jload(P['old_calibration'])
    sh = cfg['old_frame_shift_m']


    def frame(w):
        F, (dx, dy) = OldFrame(cal[w]), sh[w]
        return lambda x, y: (lambda q: (q[0] + dx, q[1] + dy))(F.twd(x, y))


    fa = frame('A')
    A = jload(P['old_site'] + '/a/roads.json')
    g = SegGrid(50)
    AN = []
    for i, r in enumerate(A):
        g.add_line([fa(r[9][j], r[9][j + 1]) for j in range(0, len(r[9]), 2)], i)
        AN.append(names_of(r[0]))
    cx, cy = fa(0, 0)
    N = []
    for k in KEYS:
        o = org[k]
        for r in data[k][0]:
            q = [(o[0] + r[9][j], o[1] - r[9][j + 1]) for j in range(0, len(r[9]), 2)]
            m = point_at(q, polylen(q) / 2)
            if math.hypot(m[0] - cx, m[1] - cy) <= 5000:
                N.append((r, m, k))


    def share(L, cat, ln):
        w = C()
        for r in L:
            w[cat(r)] += ln(r)
        t = sum(w[i] for i in range(5))
        return [round(100 * w[i] / t, 1) for i in range(5)]


    print('## 市府 5 公里範圍長度占比 %：一般/走得涼/有些樹蔭/旁邊有綠/需要涼')
    print('原', share(A, lambda r: r[2], lambda r: r[7]), round(sum(r[7] for r in A) / 1000), 'km')
    print('新', share([r for r, _, _ in N], lambda r: r[2], lambda r: r[7]), round(sum(r[7] for r, _, _ in N) / 1000), 'km')


    def kappa(pairs):
        n = len(pairs)
        a, b = C(x for x, _ in pairs), C(y for _, y in pairs)
        po = sum(x == y for x, y in pairs) / n
        pe = sum(a[i] * b[i] for i in a) / n / n
        return Score(n, round(100 * po, 1), round((po - pe) / (1 - pe) if pe < 1 else 1, 2))


    def match(r, m):
        n = names_of(r[0])
        return g.nearest(m[0], m[1], 30, accept=lambda t: bool(n & AN[t]))


    T1 = [(r, m) for r, m, _ in N if r[0] and r[2] is not None]
    pool = [(r, A[h[1]]) for r, m in random.sample(T1, min(1200, len(T1))) for h in [match(r, m)] if h][:300]
    print('抽樣 300', kappa([(a[2], b[2]) for a, b in pool]))
    full = [(r, A[h[1]]) for r, m, _ in N if r[2] is not None for h in [g.nearest(m[0], m[1], 5, accept=lambda t: A[t][1] == r[1])] if h]
    out['road'] = kappa([(a[2], b[2]) for a, b in full])
    print('全部同類別 5 m 內', out['road'])
    out['share'] = [share(A, lambda r: r[2], lambda r: r[7]), share([r for r, _, _ in N], lambda r: r[2], lambda r: r[7])]
    mc = C((b[2], a[2]) for a, b in full)
    print('混淆 列=原 欄=新 (1,2,3,4,0)', [[mc[(i, j)] for j in (1, 2, 3, 4, 0)] for i in (1, 2, 3, 4, 0)])
    same = [(a, b) for a, b in full if abs(a[7] - b[7]) <= 2]
    print('段長相同者 店家數完全相同 %.1f%%，差 1 以內 %.1f%%（%d 段）' % (100 * sum(a[8] == b[8] for a, b in same) / len(same), 100 * sum(abs(a[8] - b[8]) <= 1 for a, b in same) / len(same), len(same)))
    out['priority'] = kappa([(a[3], b[3]) for a, b in full])
    print('優先旗標', out['priority'], '新/原 優先段數', sum(a[3] for a, _ in full), sum(b[3] for _, b in full), '皆為優先', sum(a[3] and b[3] for a, b in full))
    both = [(a, b) for a, b in full if a[2] == 4 and b[2] == 4]
    print('新舊都是需要涼', kappa([(a[3], b[3]) for a, b in both]))

    # ---- 與原中壢區公園地圖 ----
    fb = frame('B')
    Bp = [p for p in jload(P['old_site'] + '/b/parks.json')]
    newp = [(p, k) for k in KEYS for p in data[k][1]]
    PI = PolyIndex([[[(org[k][0] + q[j], org[k][1] - q[j + 1]) for j in range(0, len(q) - 2, 2)] for q in p[16]] for p, k in newp], tol=0)
    hit, miss, used = [], [], set()
    for p in Bp:
        ring = [[fb(q[j], q[j + 1]) for j in range(0, len(q), 2)] for q in p[16]]
        c0 = [i for i in PI.hits(*inner_point([ring[0]])) if i not in used]
        if c0:
            i = min(c0, key=lambda i: abs(newp[i][0][2] - p[2]))
            used.add(i)
            hit.append((p, newp[i][0], newp[i][1]))
        else:
            miss.append((p[0], p[2]))
    print('## 原中壢區公園地圖：原', len(Bp), '對上', len(hit), '同名', sum(names_of(a[0]) == names_of(b[0]) for a, b, _ in hit), '歸屬', C(k for _, _, k in hit), '少了', miss)
    print('  多了（中壢區內）', [(p[0], p[2]) for i, (p, k) in enumerate(newp) if k == 'zhongli' and i not in used])
    print('  面積比 新/原 P5 P50 P95', [round(quant([b[2] / a[2] for a, b, _ in hit], q), 3) for q in (.05, .5, .95)], '差 >5%', [(a[0], a[2], b[2]) for a, b, _ in hit if abs(b[2] / a[2] - 1) > .05])
    e = [(a, b) for a, b, _ in hit if a[1] != 5 and b[1] is not None]
    out['park'] = kappa([(a[1], b[1]) for a, b in e])
    print('  四級', out['park'], '有綠/缺綠', kappa([(a[1] < 4, b[1] < 4) for a, b in e]))
    print('  公廁數相同', sum(a[7] == b[7] for a, b, _ in hit), '無障礙', sum(a[8] == b[8] for a, b, _ in hit), '戶外涼適點', sum(a[9] == b[9] for a, b, _ in hit),
          '遊戲場', sum(a[12] == b[12] for a, b, _ in hit), '球場', sum(a[13] == b[13] for a, b, _ in hit), '水面差≤1', sum(abs(a[6] - b[6]) <= 1 for a, b, _ in hit),
          '室內距離差≤5m', sum(abs(a[10] - b[10]) <= 5 for a, b, _ in hit), '飲水機', sum(abs(a[11] - b[11]) <= 5 for a, b, _ in hit))
    return out
