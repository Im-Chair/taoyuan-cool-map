"""Usage: python -I -X utf8 osm_merge.py <city_dir>  (reads city/raw, writes city/osm/*.jsonl and prints inventory)"""
import collections, csv, glob, json, math, os, random, sys

CITY = sys.argv[1]
W, E, S, N, NX, NY = 120.98, 121.49, 24.58, 25.13, 5, 5
CATS = ["roads", "green", "water", "rail", "facilities", "places"]


def inbox(p):
    return W <= p[0] <= E and S <= p[1] <= N


def pts(geometry):
    return [[g["lon"], g["lat"]] for g in geometry or [] if g]


def rings(segs):
    segs = [list(s) for s in segs if len(s) > 1]
    out = []
    while segs:
        r = segs.pop(0)
        grown = True
        while r[0] != r[-1] and grown:
            grown = False
            for i, s in enumerate(segs):
                if s[0] == r[-1]:
                    r += s[1:]
                elif s[-1] == r[-1]:
                    r += s[::-1][1:]
                elif s[-1] == r[0]:
                    r = s[:-1] + r
                elif s[0] == r[0]:
                    r = s[::-1][:-1] + r
                else:
                    continue
                segs.pop(i)
                grown = True
                break
        out.append(r)
    return out


def check_cell(cat, cid):
    base = os.path.join(CITY, "raw", "osm", cat, cid)
    if os.path.exists(base + ".split"):
        files = []
        for i in range(4):
            files += check_cell(cat, "%s-%d" % (cid, i))
        return files
    try:
        with open(base + ".json", encoding="utf-8") as f:
            json.load(f)
        return [base + ".json"]
    except Exception:
        missing.append(cat + "/" + cid)
        return []


missing = []
data = {}
os.makedirs(os.path.join(CITY, "osm"), exist_ok=True)
for cat in CATS:
    items, nfiles, open_rings = {}, 0, 0
    for r in range(NY):
        for c in range(NX):
            for fn in check_cell(cat, "r%dc%d" % (r, c)):
                nfiles += 1
                with open(fn, encoding="utf-8") as f:
                    els = json.load(f)["elements"]
                for el in els:
                    key = (el["type"], el["id"])
                    if key in items:
                        continue
                    if el["type"] == "node":
                        geom = [[el["lon"], el["lat"]]]
                        allp = geom
                    elif el["type"] == "way":
                        geom = pts(el.get("geometry"))
                        if not geom and "center" in el:
                            geom = [[el["center"]["lon"], el["center"]["lat"]]]
                        allp = geom
                    else:
                        mem = el.get("members", [])
                        if "center" in el:
                            geom = [[el["center"]["lon"], el["center"]["lat"]]]
                            allp = geom
                        else:
                            geom = {role: rings([pts(m.get("geometry")) for m in mem if m["type"] == "way"
                                                 and (m.get("role") == "inner") == (role == "inner")])
                                    for role in ("outer", "inner")}
                            allp = [p for v in geom.values() for ring in v for p in ring]
                            open_rings += sum(1 for v in geom.values() for x in v if x[0] != x[-1])
                    if any(inbox(p) for p in allp):
                        items[key] = {"id": el["id"], "type": el["type"], "tags": el.get("tags", {}), "geom": geom}
    with open(os.path.join(CITY, "osm", cat + ".jsonl"), "w", encoding="utf-8") as f:
        for o in items.values():
            f.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n")
    data[cat] = list(items.values())
    print(cat, "files", nfiles, "unique", len(items), dict(collections.Counter(o["type"] for o in data[cat])),
          "open_rings", open_rings)
print("MISSING", missing)


def length(g):
    return sum(math.hypot((b[0] - a[0]) * math.cos(math.radians(a[1])), b[1] - a[1]) * 111.195 for a, b in zip(g, g[1:]))


cnt, km = collections.Counter(), collections.Counter()
for o in data["roads"]:
    h = o["tags"].get("highway")
    cnt[h] += 1
    km[h] += length(o["geom"])
print("ROADS total_km %.0f" % sum(km.values()), "; ".join("%s %d/%.0fkm" % (h, cnt[h], km[h]) for h, _ in km.most_common()))

g, gn = collections.Counter(), collections.Counter()
KEEP = {"leisure": "park garden playground pitch sports_centre nature_reserve",
        "landuse": "recreation_ground grass forest cemetery", "natural": "wood"}
for o in data["green"]:
    for k, v in KEEP.items():
        t = o["tags"].get(k)
        if t in v.split():
            g[k + "=" + t] += 1
            gn[k + "=" + t] += "name" in o["tags"]
print("GREEN", "; ".join("%s %d (name %.0f%%)" % (t, n, 100 * gn[t] / n) for t, n in g.most_common()))
for name in ("虎頭山公園", "青塘園", "洽溪公園"):
    hit = [(o["type"], o["id"], o["tags"].get("name")) for o in data["green"] if name.replace("公園", "") in o["tags"].get("name", "")]
    print("FIND", name, hit[:5])
    if not hit:
        print("  elsewhere", [(c, o["id"], o["tags"].get("name")) for c in CATS for o in data[c]
                              if name.replace("公園", "") in o["tags"].get("name", "")][:5])

# county proxy for sampled roads: county code of the nearest public toilet (national list)
toil = []
with open(os.path.join(CITY, "raw", "gov", "30794", "全國公廁建檔資料-CSV.csv"), encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        try:
            toil.append((float(r["longitude"]), float(r["latitude"]), r["county"]))
        except ValueError:
            pass
named = [o for o in data["roads"] if "name" in o["tags"]]
random.seed(1)
for o in random.sample(named, 3):
    p = o["geom"][0]
    near = min(toil, key=lambda t: (t[0] - p[0]) ** 2 + (t[1] - p[1]) ** 2)
    print("SAMPLE", o["tags"]["name"], o["tags"]["highway"], len(o["geom"]), p, "nearest_toilet_county", near[2])
share = sum(min(toil, key=lambda t: (t[0] - o["geom"][0][0]) ** 2 + (t[1] - o["geom"][0][1]) ** 2)[2] == "68000"
            for o in random.sample(data["roads"], 500)) / 500
print("approx share of road ways in Taoyuan %.2f" % share)
