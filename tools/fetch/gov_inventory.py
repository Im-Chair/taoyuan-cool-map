"""Usage: python -I gov_inventory.py <raw_gov_dir>   (also writes Taoyuan-only copies)"""
import csv, glob, os, sys, collections

OUT = sys.argv[1]
BOX = (120.98, 121.49, 24.58, 25.13)


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


for p in sorted(glob.glob(os.path.join(OUT, "*", "*.csv"))):
    if p.endswith("_taoyuan.csv"):
        continue
    raw = open(p, "rb").read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950")
    rd = csv.DictReader(text.splitlines(True))
    rows = list(rd)
    cols = rd.fieldnames
    print("==", os.path.relpath(p, OUT), "rows", len(rows), "cols", cols)
    low = {c.lower(): c for c in cols}
    cc = low.get("city") or low.get("county")
    if cc:
        tao = [r for r in rows if (r[cc] or "").replace("臺", "台").startswith("桃園") or r[cc] == "68000"]
        print(" city values n", len(set(r[cc] for r in rows)), "taoyuan", len(tao))
        with open(p[:-4] + "_taoyuan.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, cols)
            w.writeheader()
            w.writerows(tao)
        la, lo = low.get("latitude"), low.get("longitude")
        ok = [(num(r[lo]), num(r[la])) for r in tao]
        inbox = sum(1 for x, y in ok if x is not None and y is not None and BOX[0] <= x <= BOX[1] and BOX[2] <= y <= BOX[3])
        print(" taoyuan with lon/lat in bbox", inbox, "empty/invalid", sum(1 for x, y in ok if not x or not y))
        dc = low.get("district") or low.get("areacode")
        if dc:
            print(" districts", dict(collections.Counter(r[dc] for r in tao)))
        for k in ("coolingtype", "stationtype", "isoutdoor", "type", "type2"):
            if k in low:
                print(" ", k, collections.Counter(r[low[k]] for r in tao).most_common(8))
        for k in ("openinghours", "airconditioning", "waterdispenser", "seats", "restroom", "address"):
            if k in low:
                print("  filled", k, sum(1 for r in tao if (r[low[k]] or "").strip()))
    else:
        for c in cols:
            print("  filled", c, sum(1 for r in rows if (r[c] or "").strip()))
        for c in ("區域",):
            if c in cols:
                print("  ", dict(collections.Counter(r[c] for r in rows)))
