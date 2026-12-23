"""Usage: python -I -X utf8 gov_clean.py <city_dir>  -> city/gov/{coolspots,toilets}_taoyuan.jsonl (no phone)"""
import collections, csv, json, os, re, sys

CITY = sys.argv[1]
OUT = os.path.join(CITY, "gov")
os.makedirs(OUT, exist_ok=True)
AREA = dict(zip(["68000%02d0" % i for i in range(1, 14)],
                "桃園區 中壢區 大溪區 楊梅區 蘆竹區 大園區 龜山區 八德區 龍潭區 平鎮區 新屋區 觀音區 復興區".split()))


def rows(p):
    with open(os.path.join(CITY, "raw", "gov", p), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def coord(r):
    try:
        return round(float(r["longitude"]), 6), round(float(r["latitude"]), 6)
    except ValueError:
        return None, None


def write(name, items):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        for o in items:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(name, len(items), "outside_bbox_or_nocoord",
          sum(1 for o in items if o["lon"] is None or not (120.98 <= o["lon"] <= 121.49 and 24.58 <= o["lat"] <= 25.13)),
          dict(collections.Counter(o["district"] for o in items)))


cool = []
for r in rows(os.path.join("177893", "Cool map涼適點點位-CSV_taoyuan.csv")):
    d = r["district"].strip()
    o = {"name": r["placename"], "district": d if d.endswith("區") else d + "區"}
    for k in ("address", "openinghours", "isoutdoor", "airconditioning", "waterdispenser", "seats", "restroom", "isaccessible"):
        o[k] = r[k]
    o["lon"], o["lat"] = coord(r)
    cool.append(o)
write("coolspots_taoyuan.jsonl", cool)

toil, mismatch, checked = [], 0, 0
for r in rows(os.path.join("30794", "全國公廁建檔資料-CSV_taoyuan.csv")):
    o = {"name": r["name"], "district": AREA.get(r["areacode"], ""), "address": r["address"]}
    for k in ("type", "type2", "grade", "diaper"):
        o[k] = r[k]
    o["lon"], o["lat"] = coord(r)
    m = re.search("桃園[市縣](..區)", r["address"])
    if m:
        checked += 1
        mismatch += m.group(1) != o["district"]
    toil.append(o)
write("toilets_taoyuan.jsonl", toil)
print("areacode vs address district: checked", checked, "mismatch", mismatch)
for n, items in (("coolspots", cool), ("toilets", toil)):
    for k in ("airconditioning", "waterdispenser", "seats", "restroom", "isaccessible", "isoutdoor", "grade", "diaper"):
        if k in items[0]:
            print(n, k, collections.Counter(o[k] for o in items).most_common(5))
