# -*- coding: utf-8 -*-
"""共用函式：設定、座標、幾何、網格索引、輸入輸出。只用標準函式庫。"""
import collections, json, math, os, re, struct, sys, time, unicodedata, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # tools：metrics.py、g10.py
import metrics                                       # noqa: E402
from g10 import wgs84_to_twd97, twd97_to_wgs84       # noqa: E402,F401

try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass
T0 = time.time()

DISTRICTS = [('taoyuan', '桃園區'), ('zhongli', '中壢區'), ('pingzhen', '平鎮區'), ('bade', '八德區'), ('yangmei', '楊梅區'),
             ('luzhu', '蘆竹區'), ('guishan', '龜山區'), ('longtan', '龍潭區'), ('daxi', '大溪區'), ('dayuan', '大園區'),
             ('guanyin', '觀音區'), ('xinwu', '新屋區'), ('fuxing', '復興區')]
KEYS = [k for k, _ in DISTRICTS]
NAME = dict(DISTRICTS)
KEY_OF = {n: k for k, n in DISTRICTS}


def log(*a):
    print('[%6.1fs]' % (time.time() - T0), *a, flush=True)


# ---- 設定與檔案 ----
def load_config(argv=None):
    """用法：python -I xx.py [config.json]。相對路徑以設定檔 root 為準；root 空白時取 tools 的上一層（repo 根目錄）。"""
    argv = sys.argv if argv is None else argv
    p = argv[1] if len(argv) > 1 else os.path.join(HERE, 'config.json')
    cfg = jload(p)
    root = cfg.get('root') or os.path.dirname(os.path.dirname(HERE))
    cfg['_root'] = root
    cfg['paths'] = {k: v if os.path.isabs(v) else os.path.join(root, v).replace('\\', '/') for k, v in cfg['paths'].items()}
    return cfg


def jload(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def jdump(o, p, sep=(',', ':')):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8', newline='') as f:
        json.dump(o, f, ensure_ascii=False, separators=sep, allow_nan=False)
    os.replace(p + '.tmp', p)
    return os.path.getsize(p)


def jlines(p):
    with open(p, encoding='utf-8') as f:
        for l in f:
            if l.strip():
                yield json.loads(l)


def r1(v, k=1):
    return None if v is None else round(v, k)


def ri(v):
    return None if v is None else int(math.floor(v + 0.5))


# ---- 名稱 ----
SEC = re.compile(r'([一二三四五六七八九十]+|\d+)段')


def norm(name):
    s = unicodedata.normalize('NFKC', name or '')
    s = re.sub(r'\s+', '', s).replace('臺', '台')
    s = re.sub(r'\(.*?\)', '', s)
    return SEC.sub('', s)


def names_of(name):
    return {norm(x) for x in re.split(r'[;、/]', name or '') if norm(x)}


# ---- 幾何（平面公尺） ----
def segdist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    if L:
        u = ((px - x1) * dx + (py - y1) * dy) / L
        u = 0.0 if u < 0 else 1.0 if u > 1 else u
        x1 += u * dx
        y1 += u * dy
    return math.hypot(px - x1, py - y1)


def inside(px, py, rings):
    c = False
    for r in rings:
        xj, yj = r[-1]
        for xi, yi in r:
            if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                c = not c
            xj, yj = xi, yi
    return c


def ringdist(px, py, rings):
    best = 1e18
    for r in rings:
        xj, yj = r[-1]
        for xi, yi in r:
            d = segdist(px, py, xj, yj, xi, yi)
            if d < best:
                best = d
            xj, yj = xi, yi
    return best


def polydist(px, py, rings):
    return 0.0 if inside(px, py, rings) else ringdist(px, py, rings)


def ring_area(r):
    return sum(r[i - 1][0] * r[i][1] - r[i][0] * r[i - 1][1] for i in range(len(r))) / 2


def poly_area(rings):
    """第一環為外環，其餘為洞"""
    return max(0.0, abs(ring_area(rings[0])) - sum(abs(ring_area(r)) for r in rings[1:]))


def bbox(rings):
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return min(xs), min(ys), max(xs), max(ys)


def inner_point(rings):
    """必定落在多邊形內的代表點：形心在內就用形心，否則取數條水平線上最寬內部區間的中點。"""
    r = rings[0]
    a = ring_area(r)
    if abs(a) > 1e-6:
        x0, y0 = r[0]
        cx = cy = 0.0
        for i in range(len(r)):
            xa, ya, xb, yb = r[i - 1][0] - x0, r[i - 1][1] - y0, r[i][0] - x0, r[i][1] - y0
            k = xa * yb - xb * ya
            cx += (xa + xb) * k
            cy += (ya + yb) * k
        cx, cy = x0 + cx / (6 * a), y0 + cy / (6 * a)
        if inside(cx, cy, rings):
            return cx, cy
    x1, y1, x2, y2 = bbox(rings)
    best = (-1, r[0][0], r[0][1])
    for k in range(1, 16):
        y = y1 + (y2 - y1) * (k + 0.003) / 16
        xs = []
        for q in rings:
            for i in range(len(q)):
                (xa, ya), (xb, yb) = q[i - 1], q[i]
                if (ya > y) != (yb > y):
                    xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            if xs[i + 1] - xs[i] > best[0]:
                best = (xs[i + 1] - xs[i], (xs[i] + xs[i + 1]) / 2, y)
    return best[1], best[2]


def polylen(p):
    return sum(math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]) for i in range(1, len(p)))


def point_at(p, d):
    for i in range(1, len(p)):
        s = math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1])
        if d <= s and s > 0:
            t = d / s
            return p[i - 1][0] + (p[i][0] - p[i - 1][0]) * t, p[i - 1][1] + (p[i][1] - p[i - 1][1]) * t
        d -= s
    return p[-1]


def split_line(p, n):
    """等分成 n 段"""
    if n <= 1:
        return [p]
    L = polylen(p)
    out, cur, acc, k = [], [p[0]], 0.0, 1
    for i in range(1, len(p)):
        a, b = p[i - 1], p[i]
        s = math.hypot(b[0] - a[0], b[1] - a[1])
        while k < n and s > 0 and acc + s >= L * k / n - 1e-9:
            t = min(1.0, max(0.0, (L * k / n - acc) / s))
            q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            cur.append(q)
            out.append(cur)
            cur = [q]
            k += 1
        acc += s
        if b != cur[-1]:
            cur.append(b)
    if len(cur) > 1:
        out.append(cur)
    return out


def simplify(p, tol):
    """Douglas–Peucker（非遞迴），端點保留"""
    n = len(p)
    if n < 3 or tol <= 0:
        return list(p)
    keep = bytearray(n)
    keep[0] = keep[-1] = 1
    st = [(0, n - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2:
            continue
        x1, y1 = p[a]
        x2, y2 = p[b]
        m, mi = tol, -1
        for i in range(a + 1, b):
            d = segdist(p[i][0], p[i][1], x1, y1, x2, y2)
            if d > m:
                m, mi = d, i
        if mi > 0:
            keep[mi] = 1
            st.append((a, mi))
            st.append((mi, b))
    return [p[i] for i in range(n) if keep[i]]


def simplify_ring(r, tol):
    """環的首尾會是同一點；以離首點最遠的點切成兩條線再簡化"""
    if r[0] == r[-1]:
        r = r[:-1]
    if len(r) < 4:
        return list(r)
    x0, y0 = r[0]
    k = max(range(len(r)), key=lambda i: (r[i][0] - x0) ** 2 + (r[i][1] - y0) ** 2)
    if k == 0:
        return list(r)
    return simplify(r[:k + 1], tol)[:-1] + simplify(r[k:] + [r[0]], tol)[:-1]


def clip_ring_box(r, x1, y1, x2, y2):
    """Sutherland–Hodgman，裁到矩形"""
    for axis, lim, keep_ge in ((0, x1, True), (0, x2, False), (1, y1, True), (1, y2, False)):
        out = []
        if not r:
            return out
        a = r[-1]
        for b in r:
            ia = a[axis] >= lim if keep_ge else a[axis] <= lim
            ib = b[axis] >= lim if keep_ge else b[axis] <= lim
            if ia != ib:
                t = (lim - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            if ib:
                out.append(b)
            a = b
        r = out
    return r


def clip_line_poly(p, contains, step=20.0):
    """把折線切成落在 contains(x,y) 內的片段；沿線加密到 step 公尺判斷（精度約 step/2）。"""
    out, cur = [], []
    for i in range(1, len(p)):
        a, b = p[i - 1], p[i]
        s = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(s / step)))
        for k in range(n):
            u, v = k / n, (k + 1) / n
            m = ((u + v) / 2)
            if contains(a[0] + (b[0] - a[0]) * m, a[1] + (b[1] - a[1]) * m):
                if not cur:
                    cur = [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)]
                cur.append((a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v))
            elif cur:
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    return out


# ---- 網格索引 ----
class SegGrid:
    """線段索引：nearest(x,y,maxd) → (距離, tag) 或 None；同距離取較小 tag"""

    def __init__(self, cell=50):
        self.c = cell
        self.g = collections.defaultdict(list)

    def add(self, x1, y1, x2, y2, tag):
        c = self.c
        s = (x1, y1, x2, y2, tag)
        L = max(abs(x2 - x1), abs(y2 - y1))
        if L <= c:
            for i in range(int(min(x1, x2) // c), int(max(x1, x2) // c) + 1):
                for j in range(int(min(y1, y2) // c), int(max(y1, y2) // c) + 1):
                    self.g[(i, j)].append(s)
        else:                                            # 長線段先切短再放，避免塞滿整個外接框
            n = int(math.ceil(L / c))
            seen = set()
            for k in range(n):
                xa, ya = x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n
                xb, yb = x1 + (x2 - x1) * (k + 1) / n, y1 + (y2 - y1) * (k + 1) / n
                for i in range(int(min(xa, xb) // c), int(max(xa, xb) // c) + 1):
                    for j in range(int(min(ya, yb) // c), int(max(ya, yb) // c) + 1):
                        if (i, j) not in seen:
                            seen.add((i, j))
                            self.g[(i, j)].append(s)

    def add_line(self, p, tag):
        for i in range(1, len(p)):
            self.add(p[i - 1][0], p[i - 1][1], p[i][0], p[i][1], tag)

    def add_rings(self, rings, tag):
        for r in rings:
            for i in range(len(r)):
                self.add(r[i - 1][0], r[i - 1][1], r[i][0], r[i][1], tag)

    def nearest(self, px, py, maxd, accept=None):
        c, g = self.c, self.g
        ci, cj = int(px // c), int(py // c)
        fx, fy = px - ci * c, py - cj * c
        edge = min(fx, c - fx, fy, c - fy)
        bd, bt = maxd, None
        for r in range(int(maxd // c) + 2):
            if r and edge + (r - 1) * c > bd:
                break
            if r == 0:
                cells = ((ci, cj),)
            else:
                cells = [(ci + k, cj - r) for k in range(-r, r + 1)] + [(ci + k, cj + r) for k in range(-r, r + 1)] + \
                        [(ci - r, cj + k) for k in range(-r + 1, r)] + [(ci + r, cj + k) for k in range(-r + 1, r)]
            for cell in cells:
                for x1, y1, x2, y2, t in g.get(cell, ()):
                    if accept is not None and not accept(t):
                        continue
                    d = segdist(px, py, x1, y1, x2, y2)
                    if d < bd - 1e-9 or (d <= bd + 1e-9 and (bt is None or t < bt)):
                        bd, bt = d, t
        return None if bt is None else (bd, bt)


class PointGrid:
    def __init__(self, cell=50):
        self.c = cell
        self.g = collections.defaultdict(list)
        self.n = 0

    def add(self, x, y, tag=None):
        self.g[(int(x // self.c), int(y // self.c))].append((x, y, tag))
        self.n += 1

    def box(self, x1, y1, x2, y2):
        c, g = self.c, self.g
        for i in range(int(x1 // c), int(x2 // c) + 1):
            for j in range(int(y1 // c), int(y2 // c) + 1):
                for q in g.get((i, j), ()):
                    if x1 <= q[0] <= x2 and y1 <= q[1] <= y2:
                        yield q

    def near_line(self, p, d):
        """距折線 d 公尺內的點（不重複）"""
        x1, y1 = min(q[0] for q in p), min(q[1] for q in p)
        x2, y2 = max(q[0] for q in p), max(q[1] for q in p)
        d2 = d * d
        out = []
        for q in self.box(x1 - d, y1 - d, x2 + d, y2 + d):
            px, py = q[0], q[1]
            for i in range(1, len(p)):
                ax, ay = p[i - 1]
                dx, dy = p[i][0] - ax, p[i][1] - ay
                L = dx * dx + dy * dy
                ex, ey = px - ax, py - ay
                if L:
                    u = (ex * dx + ey * dy) / L
                    u = 0.0 if u < 0 else 1.0 if u > 1 else u
                    ex -= u * dx
                    ey -= u * dy
                if ex * ex + ey * ey <= d2:
                    out.append(q)
                    break
        return out


class PolyIndex:
    """多邊形索引：hits(x,y,tol) → 含該點（或邊界 tol 公尺內）的多邊形索引，遞增"""

    def __init__(self, polys, cell=200, tol=5.0):
        self.polys, self.c, self.tol = polys, cell, tol
        self.g = collections.defaultdict(list)
        self.bb = []
        for k, rr in enumerate(polys):
            x1, y1, x2, y2 = bbox(rr)
            self.bb.append((x1, y1, x2, y2))
            for i in range(int((x1 - tol) // cell), int((x2 + tol) // cell) + 1):
                for j in range(int((y1 - tol) // cell), int((y2 + tol) // cell) + 1):
                    self.g[(i, j)].append(k)

    def hits(self, x, y, tol=None):
        tol = self.tol if tol is None else tol
        out = []
        for k in self.g.get((int(x // self.c), int(y // self.c)), ()):
            b = self.bb[k]
            if b[0] - tol <= x <= b[2] + tol and b[1] - tol <= y <= b[3] + tol:
                if inside(x, y, self.polys[k]) or (tol and ringdist(x, y, self.polys[k]) <= tol):
                    out.append(k)
        return out


class DistrictIndex:
    """行政區空間判定（TWD97）。縫隙（多邊形之間 <gap 公尺）給最近的區；市界外回傳 None。"""

    def __init__(self, polys, cell=250, gap=3.0):
        self.polys, self.c, self.gap = polys, cell, gap      # {key: rings}
        self.edges = SegGrid(cell)
        for k in KEYS:
            self.edges.add_rings(polys[k], k)
        self.cache = {}
        self.bb = {k: bbox(polys[k]) for k in KEYS}

    def _pip(self, x, y):
        for k in KEYS:
            b = self.bb[k]
            if b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(x, y, self.polys[k]):
                return k
        return None

    def at(self, x, y):
        cell = (int(x // self.c), int(y // self.c))
        if cell not in self.edges.g:                        # 整格沒有界線 → 整格同區
            if cell not in self.cache:
                self.cache[cell] = self._pip((cell[0] + .5) * self.c, (cell[1] + .5) * self.c)
            return self.cache[cell]
        k = self._pip(x, y)
        if k is None and self.gap:
            h = self.edges.nearest(x, y, self.gap)
            # 只補縫隙：縫隙旁有兩個不同的區；市界外緣只有一個區，不補
            if h:
                near = {t for c in ((cell[0] + i, cell[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1))
                        for x1, y1, x2, y2, t in self.edges.g.get(c, ()) if segdist(x, y, x1, y1, x2, y2) <= self.gap}
                if len(near) > 1:
                    return h[1]
        return k


def load_districts(cfg):
    """→ ({key: TWD97 環}, DistrictIndex, {key: (E0, N0)})；原點＝外接框中心取整數"""
    polys = {}
    for f in jload(cfg['paths']['districts'])['features']:
        g = f['geometry']
        assert g['type'] == 'Polygon'
        polys[KEY_OF[f['properties']['district']]] = [[wgs84_to_twd97(*p[:2]) for p in r[:-1]] for r in g['coordinates']]
    org = {}
    for k in KEYS:
        b = bbox(polys[k])
        org[k] = (int(round((b[0] + b[2]) / 2)), int(round((b[1] + b[3]) / 2)))
    return polys, DistrictIndex(polys, gap=cfg.get('district_gap_m', 3.0)), org


def to_local(p, o):
    """TWD97 點列 → 區局部整數座標（y 向下），去除連續重複點"""
    out = []
    for e, n in p:
        q = (int(math.floor(e - o[0] + 0.5)), int(math.floor(o[1] - n + 0.5)))
        if not out or out[-1] != q:
            out.append(q)
    return out


def flat(p):
    return [v for q in p for v in q]


def quant(v, q):
    v = sorted(v)
    if not v:
        return None
    k = (len(v) - 1) * q
    i = int(k)
    j = min(i + 1, len(v) - 1)
    return v[i] + (v[j] - v[i]) * (k - i)


def wquant(pairs, q):
    """加權分位數：[(值, 權重)]"""
    v = sorted(pairs)
    tot = sum(w for _, w in v)
    acc = 0.0
    for a, w in v:
        acc += w
        if acc >= tot * q:
            return a
    return None


# ---- UTM 51N（只給與兩張原地圖比對用） ----
def utm51(lon, lat):
    return _tm(lon, lat, 123.0, 0.9996, 500000.0, 1 / 298.257223563)


def _tm(lon, lat, cm, k0, FE, f):
    a = 6378137.0
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    p, l = math.radians(lat), math.radians(lon - cm)
    s, c, t = math.sin(p), math.cos(p), math.tan(p)
    N = a / math.sqrt(1 - e2 * s * s)
    T, C, A = t * t, ep2 * c * c, l * c
    e4, e6 = e2 * e2, e2 ** 3
    M = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * p - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * p)
             + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * p) - (35 * e6 / 3072) * math.sin(6 * p))
    E = FE + k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * A ** 5 / 120)
    return E, k0 * (M + N * t * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
                                 + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * A ** 6 / 720))


class OldFrame:
    """原地圖局部座標 → TWD97。逐點迭代反算（4 次，誤差 <1 mm）。"""

    def __init__(self, cal):
        self.E0, self.N0 = cal['E0'], cal['N0']
        self.lon, self.lat = cal['origin_lon'], cal['origin_lat']
        for _ in range(6):
            e, n = utm51(self.lon, self.lat)
            self.lon += (self.E0 - e) / 100950
            self.lat += (self.N0 - n) / 110760

    def twd(self, x, y):
        E, N = self.E0 + x, self.N0 - y
        lon, lat = self.lon + x / 100950, self.lat - y / 110760
        for _ in range(4):
            e, n = utm51(lon, lat)
            lon += (E - e) / 100950
            lat += (N - n) / 110760
        return wgs84_to_twd97(lon, lat)


# ---- PNG ----
def write_png(path, w, h, rows, palette, alpha):
    """8-bit 索引色 PNG：palette=[(r,g,b)…]、alpha=[0–255…]"""
    def ch(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0))
                + ch(b'PLTE', b''.join(bytes(c) for c in palette)) + ch(b'tRNS', bytes(alpha))
                + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))
    return os.path.getsize(path)
