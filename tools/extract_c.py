# -*- coding: utf-8 -*-
"""python -I extract_c.py <c-site/index.html> <輸出資料夾>  抽出行政區/村里界與村里統計（不寫 c-site）。"""
import json, os, re, sys
src, out = sys.argv[1], sys.argv[2]
html = open(src, encoding='utf-8').read()
D = json.loads(re.search(r'<script id="D" type="application/json">(.*?)</script>', html, re.S).group(1))
os.makedirs(out, exist_ok=True)
V = {v['vid']: v for v in D['vil']}

def dump(name, obj, indent=None):
    p = os.path.join(out, name)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent, separators=None if indent else (',', ':'))
    print(name, len(obj.get('features', obj.get('villages', obj.get('notes', [])))), os.path.getsize(p))

dump('districts.geojson', {'type': 'FeatureCollection', 'features': [
    {'type': 'Feature', 'properties': {'district': f['properties']['n']}, 'geometry': f['geometry']}
    for f in D['geo']['dist']['features']]})
dump('villages.geojson', {'type': 'FeatureCollection', 'features': [
    {'type': 'Feature', 'properties': {'vid': i, 'district': V[i]['t'], 'village': V[i]['n'], 'code': V[i]['code']},
     'geometry': f['geometry']}
    for f in D['geo']['vil']['features'] for i in [f['properties']['vid']]]})

fields = dict(D['ucols'])
fields.update({
    'vid': 'g10.bin 像元村里編號', 'district': '行政區', 'village': '里名', 'code': '村里代碼',
    'p65_ratio': '65歲以上人口比率(%)（null=115年新設里待補）', 'dens': '人口密度(人/km²)',
    'lstc': '村里平均地表溫度(°C)（不含復興區）',
    'v': '工具預算指標(%)：green 綠覆率(向量,分母am) agri 農業 bld 建築 veg 植被(像元) tree WorldCover樹木覆蓋(像元) '
         'lstm 地表溫度平均分級0-6 lsth 第5-6級占比 s0..s9 敏感區占比(順序見 meta_notes.sens)',
    'd': '原始量值（欄位見本表 a..p65 各鍵；d.s 為 10 個敏感區面積 km²；d.p65 是 65 歲以上「人數」）'})
rows = []
for v in D['vil']:
    d, x = v['d'], v['v']
    rows.append({'vid': v['vid'], 'district': v['t'], 'village': v['n'], 'code': v['code'],
                 'area_km2': d['a'], 'pop': d['pop'], 'p65_ratio': x.get('p65'), 'dens': x.get('dens'),
                 'lstc': x.get('lstc'), 'v': x, 'd': d})
dump('village_stats.json', {'fields': fields, 'villages': rows})
dump('meta_notes.json', {'date': D['date'], 'notes': D['notes'],
     'sens': [{k: s.get(k) for k in ('bit', 'key', 'name', 'src', 'km2')} for s in D['meta']['sens']],
     'ucols': D['ucols']}, indent=1)
print('districts:', [d['n'] for d in D['dist']])
print('per district villages:', {d['n']: sum(v['t'] == d['n'] for v in D['vil']) for d in D['dist']})
print('pop null', sum(v['d']['pop'] is None for v in D['vil']), 'lstc null', sum(v['v'].get('lstc') is None for v in D['vil']))
