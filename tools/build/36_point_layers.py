# -*- coding: utf-8 -*-
"""步驟 3c：點位疊圖依座標歸區 → site-data/d/<區>/<圖層>.json、work/point_layers.json。
只供地圖疊圖，不參與道路與公園的分級。要加一層：寫一個讀取函式、登記到 LAYERS，
再於 site/sync_data.py 的檔案清單與前端 js/overlays.js 各加一項。"""
import csv
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403


def num(s):
    v = float(s)
    return int(v) if v == int(v) else v


def clean(s):
    return ' '.join((s or '').split())


def protected_trees(path):
    """每筆：(排序鍵, 經度, 緯度, 登記行政區, 欄位 dict)。不讀門牌欄。"""
    for t in csv.DictReader(open(path, encoding='utf-8-sig')):
        yield (t['tree_id'], float(t['lon']), float(t['lat']), clean(t['district']).rstrip('區') + '區',
               {'species': clean(t['species']), 'rest': [clean(t['tree_id']), num(t['height_m']), num(t['dbh_m']), num(t['girth_m'])]})


def air_zones(path):
    for t in csv.DictReader(open(path, encoding='cp950')):
        lat, lon = (float(v) for v in t['經緯度'].split(','))
        addr = clean(t['座落位置地址'])
        m = re.match(r'(?:桃園市)?(..區)', addr) or re.match(r'(..區)公所', clean(t['維護管理單位']))  # 地址沒寫區名時看管理單位
        yield (int(t['序號']), lon, lat, m.group(1) if m else '',
               {'type': clean(t['淨化區類型']), 'rest': [clean(t['公園名稱']), clean(t['維護管理單位']), addr, clean(t['核定面積'])]})


def tree_obs(path):
    """喬木觀察紀錄：一筆紀錄一列；不讀任何人名欄位。同一座標在輸出時合成一個點。"""
    for t in csv.DictReader(open(path, encoding='utf-8-sig')):
        yield ((t['lon'], t['lat'], t['date'], t['scientific_name'], t['record_id']), float(t['lon']), float(t['lat']), '',
               {'species': (clean(t['zh_name']), clean(t['scientific_name'])),
                'rest': [t['date'], clean(t['license']), t['record_id'] if t['source'] == 'GBIF' else '', clean(t['note'])]})


# 圖層鍵（同時是檔名與 index.json 摘要欄位）：設定檔路徑鍵、讀取函式、歸類欄位、資料來源
LAYERS = {
    'protected_trees': ('protected_trees_csv', protected_trees, 'species', '桃園市政府農業局 桃園市受保護樹木'),
    'air_zones': ('air_zones_csv', air_zones, 'type', '桃園市政府環境保護局 桃園市空氣品質淨化區相關資訊'),
    'tree_obs': ('tree_obs_csv', tree_obs, 'species', '交通部高速公路局 國道植物生態調查資料；GBIF 植物出現紀錄（CC BY-NC 4.0、CC0、CC BY 4.0）'),
}
GROUPED = {'tree_obs'}                                    # 一點多筆紀錄的圖層

cfg = load_config()
P = cfg['paths']
_, DI, org = load_districts(cfg)
A = {'n': {}, 'points': {}, 'stat': {}}
for layer, (pkey, read, group, source) in LAYERS.items():
    rows = {k: [] for k in KEYS}
    total, out, diff = 0, [], []
    for key, lon, lat, registered, rec in read(P[pkey]):
        total += 1
        x, y = wgs84_to_twd97(lon, lat)
        k = DI.at(x, y)
        if k is None:
            out.append([key, lon, lat, registered])
            continue
        if registered and registered != NAME[k]:
            diff.append([key, registered, NAME[k]])
        rows[k].append((key, x, y, rec))
    A['n'][layer] = {}
    if layer in GROUPED:                                    # 同座標合成一點：[x, y, [紀錄…]]
        A['points'][layer + '_points'] = {}
        for k in KEYS:
            R = sorted(rows[k], key=lambda r: r[0])
            names = sorted({r[3]['species'] for r in R}, key=lambda s: (s[0] or s[1], s[1]))
            ix = {s: i for i, s in enumerate(names)}
            spots = {}
            for key, x, y, rec in R:
                spot = spots.setdefault(key[:2], list(to_local([(x, y)], org[k])[0]) + [[]])
                spot[2].append([ix[rec['species']]] + rec['rest'])
            for spot in spots.values():
                spot[2].sort(key=lambda r: (r[1], names[r[0]]), reverse=True)     # 新的在前
            meta = {'source': source, 'fetched': cfg['dates'][layer], 'n': len(R)}
            jdump({'meta': meta, 'species': [list(s) for s in names], 'pts': list(spots.values())}, P['site'] + '/d/%s/%s.json' % (k, layer))
            A['n'][layer][k] = len(R)
            A['points'][layer + '_points'][k] = len(spots)
            if layer == 'tree_obs':                             # 高公局筆數（沒有 GBIF 編號者），說明文字要用
                A['points'].setdefault('tree_obs_freeway', {})[k] = sum(not r[3]['rest'][2] for r in R)
    for k in (() if layer in GROUPED else KEYS):
        R = sorted(rows[k], key=lambda r: r[0])
        names = [s for s, _ in sorted(collections.Counter(r[3][group] for r in R).items(), key=lambda a: (-a[1], a[0]))]
        ix = {s: i for i, s in enumerate(names)}
        pts = [list(to_local([(x, y)], org[k])[0]) + [ix[rec[group]]] + rec['rest'] for _, x, y, rec in R]
        meta = {'source': source, 'fetched': cfg['dates'][layer], 'n': len(pts)}
        jdump({'meta': meta, group: names, 'pts': pts}, P['site'] + '/d/%s/%s.json' % (k, layer))
        A['n'][layer][k] = len(pts)
    A['stat'][layer] = {'total': total, 'outside': out, 'district_diff': diff}
    log(layer, '總數', total, '市界外', len(out), out[:10], '與登記行政區不同', len(diff), A['n'][layer])
    log(diff[:40])
jdump(A, P['work'] + '/point_layers.json')
