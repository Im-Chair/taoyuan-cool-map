# -*- coding: utf-8 -*-
"""Meta CHM v2 樹冠高度（1 m）讀取與占比計算。需要 numpy、rasterio（venv）；只有 25_canopy.py 與 95_calibrate.py 會用到。
座標：TWD97 → 經緯度（g10.py）→ EPSG:3857（球面公式）→ 四磚拼成的像元座標。地面距離＝像元距離×res×cos(緯度)。"""
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.windows import Window

from common import math, twd97_to_wgs84

R0 = 6378137.0
TILE = 32768
LAYOUT = {'1321231220': (0, 0), '1321231221': (1, 0), '1321231222': (0, 1), '1321231223': (1, 1)}   # (欄, 列)


def merc(e, n):
    lon, lat = twd97_to_wgs84(e, n)
    return R0 * math.radians(lon), R0 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)), lat


class CHM:
    def __init__(self, folder):
        self.ds = {q: rasterio.open('%s/%s.tif' % (folder, q)) for q in LAYOUT}
        t = self.ds['1321231220'].transform
        self.res, self.left, self.top = t.a, t.c, t.f
        for q, (cx, cy) in LAYOUT.items():                    # 四磚必須無縫相接
            d = self.ds[q]
            assert (d.width, d.height, d.count, d.dtypes[0]) == (TILE, TILE, 1, 'uint8') and str(d.crs) == 'EPSG:3857'
            assert abs(d.transform.c - self.left - cx * TILE * self.res) < .01 and abs(self.top - d.transform.f - cy * TILE * self.res) < .01, q

    def px(self, pts):
        """TWD97 點列 → 像元座標陣列、每像元的地面公尺數"""
        m = [merc(e, n) for e, n in pts]
        g = self.res * math.cos(math.radians(sum(a[2] for a in m) / len(m)))
        return np.array([((x - self.left) / self.res, (self.top - y) / self.res) for x, y, _ in m]), g

    def read(self, r0, r1, c0, c1):
        out = np.zeros((r1 - r0, c1 - c0), np.uint8)
        for q, (cx, cy) in LAYOUT.items():
            a, b = max(r0, cy * TILE), min(r1, (cy + 1) * TILE)
            c, d = max(c0, cx * TILE), min(c1, (cx + 1) * TILE)
            if a < b and c < d:
                out[a - r0:b - r0, c - c0:d - c0] = self.ds[q].read(1, window=Window(c - cx * TILE, a - cy * TILE, d - c, b - a))
        return out

    def lines(self, items, hs, bufs, shift=(0, 0), chunk=4096, center=False):
        """items=[TWD97 折線…] → 陣列 [路段, h, 緩衝]（%）。依區塊批次讀檔。center=True 另回傳中心線 1.5 m 內平均樹高。"""
        P, byc = [], {}
        for i, p in enumerate(items):
            q, g = self.px([(e + shift[0], n + shift[1]) for e, n in p])
            pad = max(bufs) / g + 2
            lo, hi = np.floor(q.min(0) - pad).astype(int), np.ceil(q.max(0) + pad).astype(int)
            P.append((q, g, lo, hi))
            byc.setdefault((lo[1] // chunk, lo[0] // chunk), []).append(i)
        out = np.full((len(items), len(hs), len(bufs)), np.nan)
        cen = np.full(len(items), np.nan)
        for (r, c), ids in sorted(byc.items()):
            R, C = r * chunk, c * chunk
            r1, c1 = max(P[i][3][1] for i in ids), max(P[i][3][0] for i in ids)
            img = self.read(R, r1, C, c1)
            for i in ids:
                q, g, lo, hi = P[i]
                sub = img[lo[1] - R:hi[1] - R, lo[0] - C:hi[0] - C]
                X = np.arange(lo[0], hi[0])[None, :] + .5
                Y = np.arange(lo[1], hi[1])[:, None] + .5
                d2 = np.full(sub.shape, np.inf)
                for (ax, ay), (bx, by) in zip(q[:-1], q[1:]):
                    vx, vy = bx - ax, by - ay
                    L = vx * vx + vy * vy
                    t = np.clip(((X - ax) * vx + (Y - ay) * vy) / L, 0, 1) if L else 0.0
                    np.minimum(d2, (X - ax - t * vx) ** 2 + (Y - ay - t * vy) ** 2, out=d2)
                for j, b in enumerate(bufs):
                    v = sub[d2 <= (b / g) ** 2]
                    if v.size:
                        for k, h in enumerate(hs):
                            out[i, k, j] = 100.0 * np.count_nonzero(v >= h) / v.size
                if center:
                    v = sub[d2 <= (1.5 / g) ** 2]
                    cen[i] = v.mean() if v.size else np.nan
        return (out, cen) if center else out

    def polygon(self, rings, hs, shift=(0, 0), min_px=4, small_buffer_m=10):
        """→ ([各 h 的占比 %], 平均樹高, 像元數)。環採 even-odd；像元少於 min_px 時改用外接框外擴。"""
        q = [self.px([(e + shift[0], n + shift[1]) for e, n in r]) for r in rings]
        a = np.concatenate([p for p, _ in q])
        lo, hi = np.floor(a.min(0)).astype(int) - 1, np.ceil(a.max(0)).astype(int) + 1
        mask = np.zeros((hi[1] - lo[1], hi[0] - lo[0]), bool)
        for p, _ in q:
            pp = (p - lo).tolist()
            mask ^= rasterize([{'type': 'Polygon', 'coordinates': [pp + [pp[0]]]}], out_shape=mask.shape).astype(bool)
        if mask.sum() < min_px:
            k = int(math.ceil(small_buffer_m / q[0][1]))
            lo, hi = lo - k, hi + k
            mask = np.ones((hi[1] - lo[1], hi[0] - lo[0]), bool)
        v = self.read(lo[1], hi[1], lo[0], hi[0])[mask]
        return [100.0 * np.count_nonzero(v >= h) / v.size for h in hs], float(v.mean()), int(v.size)
