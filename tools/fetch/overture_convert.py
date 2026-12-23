"""Usage: <venv python> -I -X utf8 overture_convert.py <city_dir>  -> city/overture/*.jsonl + inventory + self-check"""
import collections, csv, json, math, os, re, sys
import numpy as np
import pyarrow.parquet as pq
from shapely import wkb

CITY = sys.argv[1]
RAW, OUT = os.path.join(CITY, "raw", "overture"), os.path.join(CITY, "overture")
os.makedirs(OUT, exist_ok=True)
W, S, E, N = 120.98, 24.58, 121.49, 25.13
KM = 111.195
skipped = collections.Counter()
expected = collections.Counter()


def rd(t):
    for b in pq.ParquetFile(os.path.join(RAW, t + ".parquet")).iter_batches(20000):
        yield from b.to_pylist()


def name(r):
    return (r.get("names") or {}).get("primary")


def pt(p):
    return [round(p[0], 6), round(p[1], 6)]


def line(g):
    return [pt(c) for c in g.coords]


def inbox(cs):
    return any(W <= x <= E and S <= y <= N for x, y in cs)


def polys(g):
    ps = [g] if g.geom_type == "Polygon" else list(g.geoms)
    return [[line(p.exterior)] + [line(i) for i in p.interiors] for p in ps]


def km(g):
    return sum(math.hypot((b[0] - a[0]) * math.cos(math.radians(a[1])), b[1] - a[1]) * KM for a, b in zip(g, g[1:]))


def area_km2(rings):
    lat = math.radians(rings[0][0][1])

    def a(r):
        return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(r, r[1:]))) / 2
    o = [a([[x - rings[0][0][0], y - rings[0][0][1]] for x, y in r]) for r in rings]
    return (o[0] - sum(o[1:])) * KM * KM * math.cos(lat)


class Out:
    def __init__(self, n):
        self.n, self.items = n, []

    def save(self):
        p = os.path.join(OUT, self.n + ".jsonl")
        with open(p, "w", encoding="utf-8") as f:
            for o in self.items:
                f.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n")
        with open(p, encoding="utf-8") as f:
            back = sum(1 for l in f if json.loads(l))
        print("FILE", self.n, "lines", back, "match", back == len(self.items), "bytes", os.path.getsize(p))


roads, rail, green, water, places, infra = [Out(n) for n in "roads rail green water places infra".split()]

for r in rd("segment"):
    g = wkb.loads(r["geometry"])
    geom = line(g)
    if not inbox(geom):
        skipped["segment_outside"] += 1
        continue
    if r["subtype"] == "road":
        o = {"id": r["id"], "class": r["class"], "subclass": r.get("subclass"), "subtype": "road", "name": name(r), "geom": geom}
        flags = {v for f in r.get("road_flags") or [] for v in f.get("values") or []}
        for k in ("is_tunnel", "is_bridge"):
            if k in flags:
                o[k] = True
        sf = [s["value"] for s in r.get("road_surface") or [] if s.get("value")]
        if sf:
            o["surface"] = sf[0]
        ar = r.get("access_restrictions")
        if ar:
            def private(a):
                w = a.get("when") or {}
                if "as_private" in (w.get("recognized") or []):
                    return True
                return a.get("access_type") == "denied" and not any(w.values()) and not a.get("between")
            o["private"] = any(private(a) for a in ar)
        roads.items.append(o)
    elif r["subtype"] == "rail":
        rail.items.append({"id": r["id"], "class": r["class"], "name": name(r), "geom": geom})
    else:
        skipped["segment_" + r["subtype"]] += 1

for theme in ("land_use", "land"):
    for r in rd(theme):
        g = wkb.loads(r["geometry"])
        if g.geom_type not in ("Polygon", "MultiPolygon"):
            skipped["%s_%s_%s" % (theme, g.geom_type, r["class"])] += 1
            continue
        for i, rings in enumerate(polys(g)):
            green.items.append({"id": r["id"], "theme_type": theme, "subtype": r["subtype"], "class": r["class"],
                                "name": name(r), "part": i, "rings": rings})

for r in rd("water"):
    g = wkb.loads(r["geometry"])
    base = {"id": r["id"], "subtype": r["subtype"], "class": r["class"], "name": name(r)}
    if "Polygon" in g.geom_type:
        for i, rings in enumerate(polys(g)):
            water.items.append(dict(base, kind="poly", part=i, rings=rings))
    elif "LineString" in g.geom_type:
        for i, l in enumerate([g] if g.geom_type == "LineString" else list(g.geoms)):
            water.items.append(dict(base, kind="line", part=i, geom=line(l)))
    else:
        skipped["water_" + g.geom_type] += 1

for r in rd("place"):
    g = wkb.loads(r["geometry"])
    if not (W <= g.x <= E and S <= g.y <= N):
        skipped["place_outside"] += 1
        continue
    cat = (r.get("categories") or {}).get("primary") or r.get("basic_category") or (r.get("taxonomy") or {}).get("primary")
    places.items.append({"id": r["id"], "name": name(r), "category": cat, "lon": round(g.x, 6), "lat": round(g.y, 6),
                         "confidence": round(r["confidence"], 4) if r.get("confidence") is not None else None})

for r in rd("infrastructure"):
    if not name(r):
        skipped["infra_unnamed"] += 1
        continue
    g = wkb.loads(r["geometry"])
    if g.geom_type not in ("Point", "Polygon", "MultiPolygon"):
        skipped["infra_named_" + g.geom_type] += 1
        continue
    c = g if g.geom_type == "Point" else g.representative_point()
    if not (W <= c.x <= E and S <= c.y <= N):
        skipped["infra_outside"] += 1
        continue
    infra.items.append({"id": r["id"], "name": name(r), "subtype": r["subtype"], "class": r["class"],
                        "lon": round(c.x, 6), "lat": round(c.y, 6)})

for o in (roads, rail, green, water, places, infra):
    o.save()
print("SKIPPED", dict(skipped.most_common(25)))

# Taoyuan proxy: county of the nearest public toilet (national list, code 68000)
t = []
with open(os.path.join(CITY, "raw", "gov", "30794", "全國公廁建檔資料-CSV.csv"), encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        try:
            x, y = float(r["longitude"]), float(r["latitude"])
        except ValueError:
            continue
        if 120.8 < x < 121.7 and 24.4 < y < 25.35:
            t.append((x * 0.908, y, r["county"] == "68000"))
T = np.array(t)
mid = np.array([[o["geom"][len(o["geom"]) // 2][0] * 0.908, o["geom"][len(o["geom"]) // 2][1]] for o in roads.items])
tao = np.concatenate([T[:, 2][((mid[i:i + 500, None, :] - T[None, :, :2]) ** 2).sum(2).argmin(1)] for i in range(0, len(mid), 500)]).astype(bool)

cnt, tot, tkm, named, lens = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), []
for o, isin in zip(roads.items, tao):
    l = km(o["geom"])
    c = o["class"]
    cnt[c] += 1
    tot[c] += l
    named[c] += bool(o["name"])
    tkm[c] += l * isin
    lens.append(l * 1000)
print("ROADS n %d km %.0f taoyuan_proxy_km %.0f named %.0f%%" % (len(lens), sum(tot.values()), sum(tkm.values()), 100 * sum(named.values()) / len(lens)))
print("ROADS class n/km/taoyuan_km/named%:", "; ".join("%s %d/%.0f/%.0f/%.0f" % (c, cnt[c], tot[c], tkm[c], 100 * named[c] / cnt[c]) for c, _ in tot.most_common()))
print("SEG len m median %.0f p90 %.0f max %.0f" % (np.percentile(lens, 50), np.percentile(lens, 90), max(lens)))
print("SUBCLASS", dict(collections.Counter(o["subclass"] for o in roads.items)))
print("private", sum(bool(o.get("private")) for o in roads.items), "tunnel", sum("is_tunnel" in o for o in roads.items), "bridge", sum("is_bridge" in o for o in roads.items), "surface", sum("surface" in o for o in roads.items))
print("RAIL", dict(collections.Counter(o["class"] for o in rail.items)), "km %.0f" % sum(km(o["geom"]) for o in rail.items))

ar = [area_km2(o["rings"]) for o in green.items]
grp = collections.defaultdict(list)
for o, a in zip(green.items, ar):
    grp[(o["theme_type"], o["subtype"], o["class"])].append((a, bool(o["name"])))
print("GREEN theme/subtype/class n/named/km2:")
for k, v in sorted(grp.items(), key=lambda kv: -len(kv[1])):
    print("  %s/%s/%s %d/%d/%.2f" % (k + (len(v), sum(n for _, n in v), sum(a for a, _ in v))))
print("GREEN n", len(ar), "named", sum(bool(o["name"]) for o in green.items), "area m2 median %.0f p90 %.0f max %.0f" % (np.percentile(ar, 50) * 1e6, np.percentile(ar, 90) * 1e6, max(ar) * 1e6))
print("WATER", dict(collections.Counter("%s/%s/%s" % (o["kind"], o["subtype"], o["class"]) for o in water.items).most_common(20)))
print("PLACES top20", collections.Counter(o["category"] for o in places.items).most_common(20))
conf = [o["confidence"] for o in places.items if o["confidence"] is not None]
print("conf p10/50/90", np.percentile(conf, [10, 50, 90]).round(2).tolist(), "lt0.5", sum(c < 0.5 for c in conf), "no name", sum(not o["name"] for o in places.items))
print("INFRA", dict(collections.Counter("%s/%s" % (o["subtype"], o["class"]) for o in infra.items).most_common(15)))
print("INFRA stations", sum("station" in (o["class"] or "") for o in infra.items))

# self-check
for n in ("中正路", "中山路", "大興西路"):
    hits = [(o, i) for o, i in zip(roads.items, tao) if o["name"] and o["name"].startswith(n) and i]
    print("CHECK road", n, "taoyuan segments", len(hits), "km %.1f" % sum(km(o["geom"]) for o, _ in hits), "first", hits[0][0]["geom"][0] if hits else None)
for n in ("虎頭山", "青塘園", "洽溪"):
    hit = [(o["name"], o["theme_type"], o["subtype"], o["class"], round(a * 1e6), o["rings"][0][0]) for o, a in zip(green.items, ar) if o["name"] and n in o["name"]]
    print("CHECK green", n, hit[:6])
    print("  also water/places/infra", [(o["name"], o.get("class", o.get("category"))) for o in water.items + places.items + infra.items if o["name"] and n + "公園" in o["name"]][:4] + [o["name"] for o in water.items if o["name"] and n in o["name"]][:3])
