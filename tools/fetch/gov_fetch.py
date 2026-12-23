"""Usage: python -I gov_fetch.py <raw_gov_dir> <tmp_dir>   (tmp_dir holds api<id>.json from data.gov.tw/api/v2/rest/dataset/<id>)"""
import csv, io, json, os, re, subprocess, sys, time, urllib.parse

OUT, TMP = sys.argv[1], sys.argv[2]
LIMIT = 50 * 1024 * 1024
AGENCY = {30794: "環境部環境管理署", 177893: "環境部氣候變遷署", 148726: "桃園市政府工務局", 156398: "桃園市政府工務局"}


def get(url):
    p = os.path.join(TMP, "dl.bin")
    r = subprocess.run(["curl", "-sS", "-L", "-m", "300", "-o", p, "-w", "%{http_code}", url.replace(" ", "%20")],
                       capture_output=True, text=True)
    if r.stdout.strip() != "200":
        raise RuntimeError("http " + r.stdout.strip() + " " + r.stderr.strip()[:200])
    with open(p, "rb") as f:
        return f.read()


def decode(b):
    for enc in ("utf-8-sig", "cp950"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    raise RuntimeError("unknown encoding")


for ds in (30794, 177893, 148726, 156398):
    m = json.load(open(os.path.join(TMP, "api%d.json" % ds), encoding="utf-8"))["result"]
    d = os.path.join(OUT, str(ds))
    os.makedirs(d, exist_ok=True)
    urls, notes = [], []
    for x in m["distribution"]:
        if x["resourceFormat"] != "CSV":
            continue
        url = x["resourceDownloadUrl"]
        urls.append((x["resourceDescription"], re.sub(r"api_key=[^&]+", "api_key=<公開金鑰,見資料集頁面>", url)))
        name = re.sub(r'[\\/:*?"<>|]', "_", x["resourceDescription"]) + ".csv"
        dest = os.path.join(d, name)
        if os.path.exists(dest):
            continue
        try:
            if "data.moenv.gov.tw" in url:
                rows, header, off, size = [], None, 0, 0
                while True:
                    b = get(url + "&offset=%d" % off)
                    size += len(b)
                    if size > LIMIT:
                        raise RuntimeError("over 50MB, not saved")
                    page = list(csv.reader(io.StringIO(decode(b), newline="")))
                    if not page:
                        break
                    if header is None:
                        header = page[0]
                    elif page[0] != header:
                        raise RuntimeError("header changed at offset %d" % off)
                    rows += page[1:]
                    print(ds, off, len(page) - 1, flush=True)
                    if len(page) - 1 < 1000:
                        break
                    off += 1000
                    time.sleep(1)
                with open(dest + ".tmp", "w", encoding="utf-8-sig", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(header)
                    w.writerows(rows)
            else:
                b = get(url)
                if len(b) > LIMIT:
                    raise RuntimeError("over 50MB, not saved")
                with open(dest + ".tmp", "wb") as f:
                    f.write(b)
            os.replace(dest + ".tmp", dest)
            print(ds, "saved", name, os.path.getsize(dest), flush=True)
        except Exception as e:
            notes.append("%s 下載失敗: %s" % (x["resourceDescription"], e))
            print(ds, "FAIL", x["resourceDescription"], e, flush=True)
    with open(os.path.join(d, "SOURCE.txt"), "w", encoding="utf-8") as f:
        f.write("資料集標題: %s\n資料集編號: %d\n提供機關: %s\n網址: https://data.gov.tw/dataset/%d\n授權條款: 政府資料開放授權條款-第1版\n"
                "資料更新時間(詮釋資料): %s\n下載時間: %s\n" % (m["title"], ds, AGENCY[ds], ds, m["modifiedDate"], time.strftime("%Y-%m-%d %H:%M:%S %z")))
        for n, u in urls:
            f.write("資源 URL (%s): %s\n" % (n, u))
        for n in notes:
            f.write(n + "\n")
