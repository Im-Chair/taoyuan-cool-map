"""Usage: <venv python> -I overture_azure.py <out_dir> <tmp_dir>
AWS S3 is unreachable from this machine, so read Overture's official Azure mirror with HTTPS range requests.
File list comes from the official STAC index (stac.overturemaps.org/<release>/collections.parquet). Resumable."""
import io, os, sys, time, urllib.request
import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq

OUT, TMP = sys.argv[1], sys.argv[2]
REL = "2026-12-16.0"
W, S, E, N = 120.98, 24.58, 121.49, 25.13
UA = {"User-Agent": "coolmap-data-fetch/1.0"}
COLS = {"segment": ["subtype", "class", "subclass", "names", "road_flags", "road_surface", "access_restrictions"],
        "land_use": ["subtype", "class", "names"], "land": ["subtype", "class", "names"],
        "water": ["subtype", "class", "names"], "infrastructure": ["subtype", "class", "names"],
        "place": ["names", "categories", "basic_category", "taxonomy", "confidence", "operating_status"]}
transferred = 0


def http(url, rng=None):
    global transferred
    for attempt in range(4):
        try:
            h = dict(UA)
            if rng:
                h["Range"] = "bytes=%d-%d" % rng
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=120) as r:
                data = r.read() if r.status in (200, 206) else None
                length = r.headers.get("Content-Length")
            if rng and len(data) != rng[1] - rng[0] + 1:
                raise IOError("short range read")
            transferred += len(data)
            return data, length
        except Exception as e:
            if attempt == 3:
                raise
            print("  retry", type(e).__name__, flush=True)
            time.sleep(10)


class Remote(io.RawIOBase):
    def __init__(self, url, size):
        self.url, self.size, self.pos = url, size, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        data, _ = http(self.url, (self.pos, self.pos + n - 1))
        self.pos += n
        return data


index_path = os.path.join(TMP, "coll.parquet")
if not os.path.exists(index_path):
    with open(index_path, "wb") as f:
        f.write(http("https://stac.overturemaps.org/%s/collections.parquet" % REL)[0])
index = pq.read_table(index_path, columns=["collection", "assets", "bbox"]).to_pylist()
os.makedirs(OUT, exist_ok=True)

for typ, want in COLS.items():
    dest = os.path.join(OUT, typ + ".parquet")
    if os.path.exists(dest):
        continue
    t0, start, parts = time.time(), transferred, []
    for row in index:
        b = row["bbox"]
        if row["collection"] != typ or not (b["xmin"] <= E and b["xmax"] >= W and b["ymin"] <= N and b["ymax"] >= S):
            continue
        asset = row["assets"]["azure"]
        url, size = asset["href"], asset.get("file:size")
        if not size:
            req = urllib.request.Request(url, method="HEAD", headers=UA)
            size = int(urllib.request.urlopen(req, timeout=60).headers["Content-Length"])
        pf = pq.ParquetFile(pa.PythonFile(Remote(url, size), mode="r"), pre_buffer=True)
        md = pf.metadata
        col_index = {md.schema.column(i).path: i for i in range(md.num_columns)}
        groups = []
        for g in range(md.num_row_groups):
            st = {k: md.row_group(g).column(col_index["bbox." + k]).statistics for k in ("xmin", "xmax", "ymin", "ymax")}
            if st["xmin"].min <= E and st["xmax"].max >= W and st["ymin"].min <= N and st["ymax"].max >= S:
                groups.append(g)
        cols = ["id", "geometry", "bbox"] + [c for c in want if c in pf.schema_arrow.names]
        print(typ, url.rsplit("/", 1)[-1][:10], "row groups", len(groups), "of", md.num_row_groups, flush=True)
        for g in groups:
            t = pf.read_row_group(g, columns=cols)
            bb = t.column("bbox")
            f = lambda k: pc.struct_field(bb, k)
            mask = pc.and_(pc.and_(pc.less_equal(f("xmin"), E), pc.greater_equal(f("xmax"), W)),
                           pc.and_(pc.less_equal(f("ymin"), N), pc.greater_equal(f("ymax"), S)))
            t = t.filter(mask)
            if t.num_rows:
                parts.append(t)
    table = pa.concat_tables(parts, promote_options="default")
    pq.write_table(table, dest + ".tmp", compression="zstd")
    os.replace(dest + ".tmp", dest)
    print("OK", typ, "rows", table.num_rows, "file", os.path.getsize(dest), "transferred", transferred - start,
          "sec", round(time.time() - t0), flush=True)
print("DONE total transferred", transferred)
