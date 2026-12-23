# -*- coding: utf-8 -*-
"""g10.bin 解碼器（只用標準函式庫）。格式即本檔的解碼邏輯。
用法:  import g10;  g = g10.load('../c-site/g10.bin')
"""
import math, zlib

X0, Y0 = 248000, 2780000          # 左上角 TWD97 (E, N)
W, H, PX = 5100, 6000, 10         # g20.bin 為 2550 x 3000 x 20 m
NPX = W * H


class Grid:
    def __init__(self, raw, w=W, h=H, px=PX):
        n = w * h
        if len(raw) != 4 * n:
            raise ValueError('長度不符: %d != %d' % (len(raw), 4 * n))
        self.w, self.h, self.px = w, h, px
        mv = memoryview(raw)
        self.p0, self.p1, self.p2, self.p3 = (mv[i * n:(i + 1) * n] for i in range(4))

    # ---- 單一像元 ----
    def vid(self, i):      return (self.p2[i] >> 6) | (self.p3[i] << 2)   # 0 = 市界外
    def landuse(self, i):  return self.p0[i] & 7                          # 1綠覆 2農 3建 7無資料 其餘=其他
    def veg(self, i):      return (self.p0[i] >> 3) & 3                   # 0無資料 1非植被 2植被
    def lst_level(self, i): return (self.p0[i] >> 5) - 1                  # 0..6；-1 無資料
    def wc(self, i):       return self.p1[i] & 15                         # 0無資料 1樹木覆蓋 2非樹木
    def sens(self, i):     return (self.p1[i] >> 4) | ((self.p2[i] & 63) << 4)

    # ---- 座標 ----
    def en_to_cr(self, e, n):
        return int(math.floor((e - X0) / self.px)), int(math.floor((Y0 - n) / self.px))

    def cr_to_en(self, c, r):
        """像元中心"""
        return X0 + (c + 0.5) * self.px, Y0 - (r + 0.5) * self.px

    def index(self, e, n):
        c, r = self.en_to_cr(e, n)
        return r * self.w + c if 0 <= c < self.w and 0 <= r < self.h else None

    def village_runs(self):
        """逐列掃描，回傳 {vid: [(起始 index, 長度), ...]}（不含市界外）。"""
        import re
        p2, p3 = bytes(self.p2), bytes(self.p3)
        lo = p2.translate(bytes(i >> 6 for i in range(256)))
        pat_lo = re.compile(rb'(.)\1*', re.S)
        runs = {}
        w = self.w
        for r in range(self.h):
            a = r * w
            rl, rh = lo[a:a + w], p3[a:a + w]
            if not rl.strip(b'\0') and not rh.strip(b'\0'):
                continue
            for m in pat_lo.finditer(rh):
                s, e = m.span()
                hv = rh[s] << 2
                for k in pat_lo.finditer(rl, s, e):
                    v = hv | rl[k.start()]
                    if v:
                        runs.setdefault(v, []).append((a + k.start(), k.end() - k.start()))
        return runs


def load(path, w=W, h=H, px=PX):
    with open(path, 'rb') as f:
        return Grid(zlib.decompress(f.read()), w, h, px)


# ---- TWD97 TM2 (EPSG:3826)；公式同 c-site/index.html 的 TM ----
_A, _F, _K0, _L0, _FE = 6378137.0, 1 / 298.257222101, 0.9999, math.radians(121), 250000.0
_E2 = _F * (2 - _F)
_EP2 = _E2 / (1 - _E2)
_A0 = 1 - _E2 / 4 - 3 * _E2 ** 2 / 64 - 5 * _E2 ** 3 / 256
_A2 = 3 * _E2 / 8 + 3 * _E2 ** 2 / 32 + 45 * _E2 ** 3 / 1024
_A4 = 15 * _E2 ** 2 / 256 + 45 * _E2 ** 3 / 1024
_A6 = 35 * _E2 ** 3 / 3072


def wgs84_to_twd97(lon, lat):
    ph, la = math.radians(lat), math.radians(lon)
    s, c, t = math.sin(ph), math.cos(ph), math.tan(ph)
    n = _A / math.sqrt(1 - _E2 * s * s)
    T, C, A = t * t, _EP2 * c * c, (la - _L0) * c
    m = _A * (_A0 * ph - _A2 * math.sin(2 * ph) + _A4 * math.sin(4 * ph) - _A6 * math.sin(6 * ph))
    x = _FE + _K0 * n * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * _EP2) * A ** 5 / 120)
    y = _K0 * (m + n * t * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
                            + (61 - 58 * T + T * T + 600 * C - 330 * _EP2) * A ** 6 / 720))
    return x, y


def twd97_to_wgs84(x, y):
    mu = (y / _K0) / (_A * _A0)
    e1 = (1 - math.sqrt(1 - _E2)) / (1 + math.sqrt(1 - _E2))
    p = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
         + (151 * e1 ** 3 / 96) * math.sin(6 * mu) + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
    s, c, t = math.sin(p), math.cos(p), math.tan(p)
    C, T = _EP2 * c * c, t * t
    n = _A / math.sqrt(1 - _E2 * s * s)
    r = _A * (1 - _E2) / (1 - _E2 * s * s) ** 1.5
    d = (x - _FE) / (n * _K0)
    lat = p - (n * t / r) * (d * d / 2 - (5 + 3 * T + 10 * C - 4 * C * C - 9 * _EP2) * d ** 4 / 24
                             + (61 + 90 * T + 298 * C + 45 * T * T - 252 * _EP2 - 3 * C * C) * d ** 6 / 720)
    lon = _L0 + (d - (1 + 2 * T + C) * d ** 3 / 6 + (5 - 2 * C + 28 * T - 3 * C * C + 8 * _EP2 + 24 * T * T) * d ** 5 / 120) / c
    return math.degrees(lon), math.degrees(lat)
