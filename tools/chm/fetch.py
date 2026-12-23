# usage: python -I fetch.py <WORK>
# Windowed reads of Meta CHM v2 COGs (source.coop mirror) with exact byte accounting.
import io, sys, json, math, time, urllib.request
import numpy as np, rasterio
from rasterio.windows import Window
from rasterio.warp import transform

W = sys.argv[1]
OUT = W + '/city/raw/chm_probe'
BASE = 'https://data.source.coop/tge-labs/meta-chm-v2/chm/'
STAT = {'bytes': 0, 'req': 0}

def get(url, headers=None, method='GET'):
    for i in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}, method=method), timeout=60)
            return r.headers, r.read(), r.status
        except Exception:
            if i == 3:
                raise
            time.sleep(2 * (i + 1))

class RangeFile(io.RawIOBase):
    CH = 65536
    def __init__(self, url):
        self.url, self.pos, self.cache = url, 0, {}
        self.size = int(get(url, method='HEAD')[0]['Content-Length'])
    def seek(self, o, wh=0):
        self.pos = o if wh == 0 else (self.pos + o if wh == 1 else self.size + o)
        return self.pos
    def tell(self): return self.pos
    def readable(self): return True
    def seekable(self): return True
    def read(self, n=-1):
        if n < 0: n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0: return b''
        a, b = self.pos // self.CH, (self.pos + n - 1) // self.CH
        miss = [k for k in range(a, b + 1) if k not in self.cache]
        while miss:
            s = e = miss.pop(0)
            while miss and miss[0] == e + 1: e = miss.pop(0)
            _, data, st = get(self.url, {'Range': 'bytes=%d-%d' % (s * self.CH, min((e + 1) * self.CH, self.size) - 1)})
            assert st == 206
            STAT['bytes'] += len(data); STAT['req'] += 1
            if STAT['bytes'] > 250e6: raise SystemExit('budget exceeded')
            for k in range(s, e + 1):
                self.cache[k] = data[(k - s) * self.CH:(k - s + 1) * self.CH]
        buf = b''.join(self.cache[k] for k in range(a, b + 1))
        off = self.pos - a * self.CH
        self.pos += n
        return buf[off:off + n]

def opener(p, mode='rb', **k):
    if not p.startswith('https://'):
        raise FileNotFoundError(p)
    return RangeFile(p)

def quadkey(tx, ty, z):
    return ''.join(str(((tx >> i) & 1) + 2 * ((ty >> i) & 1)) for i in range(z - 1, -1, -1))

def tile_xy(lon, lat, z=10):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

# tiles covering Taoyuan bbox
x0, y0 = tile_xy(120.98, 25.13); x1, y1 = tile_xy(121.49, 24.58)
tiles = {}
for tx in range(x0, x1 + 1):
    for ty in range(y0, y1 + 1):
        q = quadkey(tx, ty, 10)
        try:
            tiles[q] = int(get(BASE + q + '.tif', method='HEAD')[0]['Content-Length'])
        except Exception as e:
            tiles[q] = None
print('tiles', tiles, 'sum_MB', round(sum(v or 0 for v in tiles.values()) / 1e6, 1))

parks = json.load(open(W + '/ab-site/b/parks.json', encoding='utf-8-sig'))
# 2 km window B with most parks
def count(cx, cy): return sum(abs(p[14] - cx) < 950 and abs(p[15] - cy) < 950 for p in parks)
bx, by = max(((p[14] + dx, p[15] + dy) for p in parks for dx in (-500, 0, 500) for dy in (-500, 0, 500)), key=lambda c: count(*c))
wins = {'A': (328520.42 + 0, 2765250.01 - 0), 'B': (319799.66 + bx, 2763921.31 - by)}
meta = {'tiles': tiles, 'windows': {}, 'B_center_local': [bx, by]}
for name, (E, N) in wins.items():
    t0 = time.time(); b0 = STAT['bytes']
    es = [E - 1050, E + 1050, E + 1050, E - 1050]; ns = [N - 1050, N - 1050, N + 1050, N + 1050]
    mx, my = transform('EPSG:32651', 'EPSG:3857', es, ns)
    lon, lat = transform('EPSG:32651', 'EPSG:4326', es, ns)
    qs = {quadkey(*tile_xy(a, b), 10) for a, b in zip(lon, lat)}
    mosaic = None; info = []
    for q in sorted(qs):
        with rasterio.open(BASE + q + '.tif', opener=opener) as ds:
            res = ds.transform.a
            if mosaic is None:
                # grid aligned to the first tile
                left = ds.transform.c + math.floor((min(mx) - ds.transform.c) / res) * res
                top = ds.transform.f - math.floor((ds.transform.f - max(my)) / res) * res
                wpx = int(math.ceil((max(mx) - left) / res)); hpx = int(math.ceil((top - min(my)) / res))
                mosaic = np.zeros((hpx, wpx), np.uint8)
                mt = rasterio.transform.from_origin(left, top, res, res)
                crs = ds.crs
            col = (left - ds.transform.c) / res; row = (ds.transform.f - top) / res
            col, row = int(round(col)), int(round(row))
            c0, r0 = max(col, 0), max(row, 0)
            c1, r1 = min(col + wpx, ds.width), min(row + hpx, ds.height)
            if c1 > c0 and r1 > r0:
                mosaic[r0 - row:r1 - row, c0 - col:c1 - col] = ds.read(1, window=Window(c0, r0, c1 - c0, r1 - r0))
            info.append({'q': q, 'crs': str(ds.crs), 'res': res, 'size': [ds.width, ds.height], 'dtype': ds.dtypes[0],
                         'block': ds.block_shapes[0], 'compress': str(ds.compression), 'ovr': ds.overviews(1),
                         'nodata': ds.nodata, 'tags': ds.tags()})
    with rasterio.open(OUT + '/chm_%s.tif' % name, 'w', driver='GTiff', width=wpx, height=hpx, count=1, dtype='uint8',
                       crs=crs, transform=mt, compress='deflate', tiled=True) as o:
        o.write(mosaic, 1)
    meta['windows'][name] = {'tiles': info, 'shape': [hpx, wpx], 'bytes': STAT['bytes'] - b0, 'sec': round(time.time() - t0, 1),
                             'mean_h': round(float(mosaic.mean()), 2), 'frac_ge2': round(float((mosaic >= 2).mean()), 3), 'max': int(mosaic.max())}
    print(name, json.dumps(meta['windows'][name], default=str))
meta['total_bytes'] = STAT['bytes']; meta['requests'] = STAT['req']
json.dump(meta, open(OUT + '/meta.json', 'w', encoding='utf-8'), indent=1, default=str)
print('total', STAT, 'B_center', bx, by, 'parks_in_B', count(bx, by))
