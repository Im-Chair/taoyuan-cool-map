# -*- coding: utf-8 -*-
"""道路／公園的 10 m 像元指標（只用標準函式庫；依賴同資料夾 g10.py）。方法與門檻見 docs/method.md、docs/thresholds.json。

    import metrics
    m = metrics.Metrics('../c-site/g10.bin')          # 載入一次（約 1 秒），之後重複使用
    r = m.line_metrics([(E,N),...], 20)                   # TWD97 座標；經緯度先用 metrics.wgs84_to_twd97
    p = m.polygon_metrics([[(E,N),...], ...])             # 環採 even-odd（洞自動扣除）

回傳 dict（*_n 分子、*_d 分母皆為像元數；pct 為 0–100；資料不足一律 None，不會給 0）:
  n                      範圍內像元數（中心在範圍內者）
  tree_n tree_d tree     WorldCover 樹木覆蓋 ／ 有 WorldCover 值的像元
  tree_land              同上，分母再扣掉 WorldCover 水域（公園用；全是水 → None）
  wcg_n wcg              WorldCover 綠色覆蓋（樹木1＋灌叢2＋草地3＋農地4）／ tree_d；「綠覆」採用這個，復興區也有
  veg_n veg_d veg        植被 ／ 植被平面有值的像元（復興區無資料 → None）
  green_n green_d green  國土利用綠覆 ／ 國土利用有值的像元
  lst_sum lst_d lst      地溫分級 0–6 之和、有值像元數、平均（復興區 → None）
  hot_n hot              第 5–6 級像元數與占比
  water_n                WorldCover 水域像元數
  buffered               polygon_metrics 是否因像元太少而外擴

    base = metrics.heat_baseline([(lst, 長度m), ...])       # 全市所有可步行道路 → {'mean','hot_min',...}
    c = metrics.classify_road(r, base, th['road'])        # 0–4；需要地溫才能判斷而缺值 → None
    k = metrics.classify_park(p, th['park'])              # 1–4（樹蔭分級不可靠，見 method.md）
    vid = m.vid_at(E, N)                                  # 村里編號，0 = 市界外

一半規則：有值像元未達範圍像元的一半 → 該指標 None（與都市林套疊工具一致）。
"""
import math, os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import g10
from g10 import wgs84_to_twd97, twd97_to_wgs84  # noqa: F401  （供呼叫端使用）

X0, Y0, W, H, PX = g10.X0, g10.Y0, g10.W, g10.H, g10.PX
WC_TREE, WC_WATER = 1, 8

# 位元組 → (植被, 地溫+1, 綠覆, 國土有值) 查表
_T0 = [((b >> 3) & 3, b >> 5, 1 if (b & 7) == 1 else 0, 1 if (b & 7) not in (0, 7) else 0) for b in range(256)]


def _pct(n, d, tot):
    return 100.0 * n / d if d > 0 and d * 2 >= tot else None


def _add_capsule(rows, x1, y1, x2, y2, b):
    """線段外擴 b（像元座標：中心在整數+0.5）逐列加入 [xmin,xmax] 區間。膠囊形是凸的，每列恰一段。"""
    if y1 > y2:
        x1, y1, x2, y2 = x2, y2, x1, y1
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L > 0:
        ox, oy = -dy / L * b, dx / L * b
        quad = ((x1 + ox, y1 + oy), (x2 + ox, y2 + oy), (x2 - ox, y2 - oy), (x1 - ox, y1 - oy))
    for r in range(max(0, math.ceil(y1 - b - 0.5)), min(H - 1, math.floor(y2 + b - 0.5)) + 1):
        y = r + 0.5
        lo, hi = 1e18, -1e18
        for cx, cy in ((x1, y1), (x2, y2)):
            q = b * b - (y - cy) ** 2
            if q >= 0:
                q = math.sqrt(q)
                if cx - q < lo: lo = cx - q
                if cx + q > hi: hi = cx + q
        if L > 0:
            ax, ay = quad[3]
            for bx, by in quad:
                if (ay <= y <= by) or (by <= y <= ay):
                    if ay == by:
                        xs = (ax, bx)
                    else:
                        xs = (ax + (bx - ax) * (y - ay) / (by - ay),)
                    for x in xs:
                        if x < lo: lo = x
                        if x > hi: hi = x
                ax, ay = bx, by
        c0, c1 = math.ceil(lo - 0.5), math.floor(hi - 0.5) + 1
        if c0 < 0: c0 = 0
        if c1 > W: c1 = W
        if c1 > c0:
            rows.setdefault(r, []).append((c0, c1))


def _add_polygon(rows, rings):
    ev = {}
    for ring in rings:
        k = len(ring)
        for i in range(k):
            xa, ya = ring[i]
            xb, yb = ring[(i + 1) % k]
            if ya == yb:
                continue
            if ya > yb:
                xa, ya, xb, yb = xb, yb, xa, ya
            s = (xb - xa) / (yb - ya)
            for r in range(max(0, math.ceil(ya - 0.5)), min(H - 1, math.ceil(yb - 0.5) - 1) + 1):
                ev.setdefault(r, []).append(xa + (r + 0.5 - ya) * s)
    for r, xs in ev.items():
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            c0, c1 = max(0, math.ceil(xs[i] - 0.5)), min(W, math.ceil(xs[i + 1] - 0.5))
            if c1 > c0:
                rows.setdefault(r, []).append((c0, c1))


class Metrics:
    def __init__(self, g10_path):
        g = g10.load(g10_path)
        self.grid = g
        self.p0 = bytes(g.p0)
        self.p1 = bytes(g.p1).translate(bytes(i & 15 for i in range(256)))

    def vid_at(self, e, n):
        i = self.grid.index(e, n)
        return self.grid.vid(i) if i is not None else 0

    # ---- 像元集合 ----
    @staticmethod
    def _spans(rows):
        """各列區間聯集 → [(起始 index, 結束 index)]"""
        out = []
        for r, iv in rows.items():
            base = r * W
            if len(iv) == 1:
                out.append((base + iv[0][0], base + iv[0][1]))
                continue
            iv.sort()
            a, b = iv[0]
            for c, d in iv[1:]:
                if c > b:
                    out.append((base + a, base + b))
                    a, b = c, d
                elif d > b:
                    b = d
            out.append((base + a, base + b))
        return out

    def _nearest(self, e, n):
        c, r = math.floor((e - X0) / PX), math.floor((Y0 - n) / PX)
        return [(r * W + c, r * W + c + 1)] if 0 <= c < W and 0 <= r < H else []

    def line_spans(self, pts, buffer_m):
        q = [((e - X0) / PX, (Y0 - n) / PX) for e, n in pts]
        rows, b = {}, buffer_m / PX
        if len(q) == 1:
            q = q * 2
        for i in range(len(q) - 1):
            _add_capsule(rows, q[i][0], q[i][1], q[i + 1][0], q[i + 1][1], b)
        s = self._spans(rows)
        if not s:                                   # 緩衝 <7.1 m 的短線可能碰不到任何中心
            s = self._nearest(*pts[len(pts) // 2])
        return s

    def polygon_spans(self, rings, buffer_m=0):
        q = [[((e - X0) / PX, (Y0 - n) / PX) for e, n in ring] for ring in rings]
        rows = {}
        _add_polygon(rows, q)
        if buffer_m:
            b = buffer_m / PX
            for ring in q:
                for i in range(len(ring)):
                    p, t = ring[i], ring[(i + 1) % len(ring)]
                    _add_capsule(rows, p[0], p[1], t[0], t[1], b)
        return self._spans(rows)

    # ---- 統計 ----
    def summarize(self, spans):
        p0, p1 = self.p0, self.p1
        n = v1 = v2 = ls = ld = hot = gn = gd = 0
        for code, k in Counter(b''.join([p0[a:b] for a, b in spans])).items():
            v, t, g, u = _T0[code]
            n += k
            if v == 2: v2 += k
            elif v == 1: v1 += k
            if t:
                ld += k
                ls += (t - 1) * k
                if t >= 6: hot += k
            if u:
                gd += k
                if g: gn += k
        w = b''.join([p1[a:b] for a, b in spans])
        wd, tn, wt = n - w.count(0), w.count(WC_TREE), w.count(WC_WATER)
        gc = tn + w.count(2) + w.count(3) + w.count(4)
        vd = v1 + v2
        return {'n': n,
                'tree_n': tn, 'tree_d': wd, 'tree': _pct(tn, wd, n),
                'tree_land': 100.0 * tn / (wd - wt) if wd * 2 >= n and wd > wt else None, 'water_n': wt,
                'wcg_n': gc, 'wcg': _pct(gc, wd, n),
                'veg_n': v2, 'veg_d': vd, 'veg': _pct(v2, vd, n),
                'green_n': gn, 'green_d': gd, 'green': _pct(gn, gd, n),
                'lst_sum': ls, 'lst_d': ld, 'lst': ls / ld if ld and ld * 2 >= n else None,
                'hot_n': hot, 'hot': _pct(hot, ld, n)}

    def line_metrics(self, points_twd97, buffer_m):
        """折線兩側 buffer_m 公尺內（中心距離 <= buffer_m）的像元；重疊只算一次。"""
        return self.summarize(self.line_spans(points_twd97, buffer_m))

    def polygon_metrics(self, rings_twd97, min_px=4, small_buffer_m=10):
        """中心在多邊形內的像元；少於 min_px 個時改用多邊形＋外擴 small_buffer_m 公尺。"""
        s = self.polygon_spans(rings_twd97)
        buf = sum(b - a for a, b in s) < min_px
        if buf:
            s = self.polygon_spans(rings_twd97, small_buffer_m)
        r = self.summarize(s)
        r['buffered'] = buf
        return r


# ---- 規則 ----
def heat_baseline(pairs):
    """pairs = [(lst 平均分級, 段長 m), ...]（lst 為 None 者略過）。
    mean：長度加權平均，「不比平均熱」= lst <= mean。
    hot_min：「最熱三分之一」= lst >= hot_min。以長度加權 66.7 百分位 p667 為界；分級是整數，
    平均值常大量同值（如剛好 5.0），所以 >= 與 > p667 兩種切法取長度占比較接近 1/3 的一種。"""
    v = sorted((a, w) for a, w in pairs if a is not None)
    if not v:
        raise ValueError('沒有任何地溫有值的路段')
    tot = sum(w for _, w in v)
    mean = sum(a * w for a, w in v) / tot
    acc = 0
    for a, w in v:
        acc += w
        if acc >= tot * 2 / 3:
            p667 = a
            break
    ge = sum(w for a, w in v if a >= p667) / tot
    gt = sum(w for a, w in v if a > p667) / tot
    hot_min = p667
    if gt > 0 and abs(gt - 1 / 3) < abs(ge - 1 / 3):
        hot_min = min(a for a, _ in v if a > p667)
    return {'mean': mean, 'p667': p667, 'share_ge_p667': ge, 'share_gt_p667': gt, 'hot_min': hot_min}


def classify_road(r, base, th):
    """r = line_metrics(點, th['buffer_m'])；th = thresholds.json 的 road。
    1 走得涼 2 有些樹蔭 3 旁邊有綠 4 需要涼 0 一般；None = 缺資料無法判斷。"""
    t, g, h = r['tree'], r['wcg'], r['lst']
    if t is None or g is None:
        return None
    if t >= th['tree_30']:
        if h is None:
            return None
        if h <= base['mean']:
            return 1
    if t >= th['tree_15']:
        return 2
    if g >= th['green_40']:
        return 3
    if t < th['tree_10'] and g < th['green_20']:
        if h is None:
            return None
        if h >= base['hot_min']:
            return 4
    return 0


def classify_park(p, th):
    """1 樹蔭多 2 有些樹蔭 3 有綠、樹蔭少 4 缺蔭也缺綠；None = 缺資料（含整片水域）。"""
    t, g = p['tree_land'], p['wcg']
    if t is None or g is None:
        return None
    return 1 if t >= th['tree_30'] else 2 if t >= th['tree_15'] else 3 if g >= th['green_50'] else 4
