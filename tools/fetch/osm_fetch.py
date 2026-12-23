"""Usage: python -I osm_fetch.py <raw_osm_dir> <tmp_dir>   (resumable)"""
import json, os, subprocess, sys, time

RAW, TMP = sys.argv[1], sys.argv[2]
MAIN = "https://overpass-api.de/api/interpreter"
ALT = "https://overpass.kumi.systems/api/interpreter"
W, E, S, N, NX, NY = 120.98, 121.49, 24.58, 25.13, 5, 5


def q_area(filters):
    return "(" + "".join(f + "({b});" for f in filters) + ");"


GREEN_F = ['["leisure"~"^(park|garden|playground|pitch|sports_centre|nature_reserve)$"]',
           '["landuse"~"^(recreation_ground|grass|forest|cemetery)$"]', '["natural"="wood"]']
WATER_F = ['["natural"="water"]', '["waterway"="riverbank"]', '["landuse"~"^(reservoir|basin)$"]']
STATION = ['["station"]', '["railway"="station"]', '["public_transport"="station"]']
FAC = ['["amenity"~"^(toilets|drinking_water|shelter|bench)$"]',
       '["leisure"~"^(playground|pitch|fitness_station)$"]']
PLACES = ['["amenity"~"^(townhall|university|hospital)$"]["name"]', '["railway"="station"]["name"]',
          '["place"~"^(suburb|town|neighbourhood)$"]["name"]']
CATS = {
    "roads": q_area(['way["highway"]']) + "out geom;",
    "green": q_area([t + f for f in GREEN_F for t in ("way", "relation")]) + "out geom;",
    "water": q_area([t + f for f in WATER_F for t in ("way", "relation")]
                    + ['way["waterway"~"^(river|stream|canal)$"]']) + "out geom;",
    "rail": q_area(['way["railway"~"^(rail|light_rail|subway|tram)$"]']
                   + [t + f for f in STATION for t in ("node", "way")]) + "out geom;",
    "facilities": q_area([t + f for f in FAC for t in ("node", "way")]) + "out center;",
    "places": q_area([t + f for f in PLACES for t in ("node", "way")]) + "out center;",
}

last = 0.0
main_url = MAIN
stats = {"requests": 0, "failures": 0, "splits": 0, "alt_used": 0, "seconds": 0}
t0 = time.time()


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def save_stats():
    p = os.path.join(TMP, "osm_stats_%d.json" % int(t0))
    stats["seconds"] = round(time.time() - t0)
    with open(p, "w") as f:
        json.dump(stats, f)


def post(url, query):
    global last
    wait = 6 - (time.time() - last)
    if wait > 0:
        time.sleep(wait)
    qf, rf = os.path.join(TMP, "q.ql"), os.path.join(TMP, "resp.json")
    with open(qf, "w", encoding="utf-8") as f:
        f.write(query)
    if os.path.exists(rf):
        os.remove(rf)
    stats["requests"] += 1
    p = subprocess.run(["curl", "-sS", "-A", "coolmap-data-fetch/1.0", "-m", "240", "--compressed", "-o", rf, "-w", "%{http_code}",
                        "--data-urlencode", "data@" + qf, url], capture_output=True, text=True)
    last = time.time()
    code = p.stdout.strip()
    if code == "200":
        try:
            with open(rf, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return "badjson", None
        rem = d.get("remark", "")
        if "error" in rem.lower():
            return "toobig", None
        return "ok", d
    return code if p.returncode != 28 else "timeout", None


def request(query):
    """returns data, or 'split'"""
    global main_url
    for attempt in range(4):
        st, d = post(main_url, query)
        if st == "ok":
            if main_url == ALT:
                stats["alt_used"] += 1
            return d
        stats["failures"] += 1
        log("  fail %s attempt %d" % (st, attempt))
        if st in ("401", "403"):
            raise SystemExit("BLOCKED http " + st)
        if st == "toobig":
            return "split"
        if attempt < 3:
            time.sleep(60)
    if main_url != ALT:
        st, d = post(ALT, query)
        if st == "ok":
            log("  main endpoint failing, continuing on alternate")
            main_url = ALT
            stats["alt_used"] += 1
            return d
        if st == "toobig":
            return "split"
    raise SystemExit("BLOCKED main and alternate failed: " + st)


def complete(path):
    try:
        with open(path, encoding="utf-8") as f:
            json.load(f)
        return True
    except Exception:
        return False


def do(cat, cid, box, depth=0):
    d = os.path.join(RAW, cat)
    os.makedirs(d, exist_ok=True)
    path, marker = os.path.join(d, cid + ".json"), os.path.join(d, cid + ".split")
    if complete(path):
        return
    s, w, n, e = box
    if not os.path.exists(marker):
        b = "%.4f,%.4f,%.4f,%.4f" % box
        res = request("[out:json][timeout:180];" + CATS[cat].replace("{b}", b))
        if res != "split":
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(res, f, ensure_ascii=False)
            os.replace(path + ".tmp", path)
            log("%s %s n=%d" % (cat, cid, len(res["elements"])))
            save_stats()
            return
        if depth >= 3:
            raise SystemExit("BLOCKED still too big " + cat + " " + cid)
        open(marker, "w").close()
        stats["splits"] += 1
    mh, mw = (s + n) / 2, (w + e) / 2
    for i, sb in enumerate([(s, w, mh, mw), (s, mw, mh, e), (mh, w, n, mw), (mh, mw, n, e)]):
        do(cat, "%s-%d" % (cid, i), sb, depth + 1)


dx, dy = (E - W) / NX, (N - S) / NY
try:
    for cat in CATS:
        for r in range(NY):
            for c in range(NX):
                do(cat, "r%dc%d" % (r, c), (S + r * dy, W + c * dx, S + (r + 1) * dy, W + (c + 1) * dx))
    log("ALL DONE")
finally:
    save_stats()
    log(json.dumps(stats))
