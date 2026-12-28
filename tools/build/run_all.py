# -*- coding: utf-8 -*-
"""依序執行全部步驟：python -I run_all.py [config.json] [--from 50]"""
import json, os, subprocess, sys, time
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass
here = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]
start = 0
if '--from' in a:
    i = a.index('--from')
    start = int(a[i + 1])
    del a[i:i + 2]
cfg = a[0] if a else os.path.join(here, 'config.json')
t0 = time.time()
for f in ('10_parks.py', '20_roads.py', '25_canopy.py', '30_trees.py', '35_school_trees.py', '36_point_layers.py', '37_forest_layers.py', '40_base.py', '50_output.py', '60_method.py', '90_verify.py'):
    if int(f[:2]) < start:
        continue
    t = time.time()
    print('==', f, flush=True)
    exe = sys.executable
    if f == '25_canopy.py':                 # 唯一需要 numpy、rasterio 的步驟
        c = json.load(open(cfg, encoding='utf-8'))
        root = c.get('root') or os.path.dirname(os.path.dirname(here))   # 相對路徑以 repo 根目錄為準
        exe = os.path.join(root, c['venv_python'])
        if not os.path.exists(exe):
            print('找不到 venv，沿用既有的 work/canopy_*.csv（道路或公園規則有改時不可沿用）')
            continue
    r = subprocess.call([exe, '-I', os.path.join(here, f), cfg])
    if r:
        sys.exit('%s 失敗（%d）' % (f, r))
    print('== %s %.1f 秒' % (f, time.time() - t), flush=True)
print('總耗時 %.1f 秒' % (time.time() - t0))
