# usage: python -I extra.py <WORK>   (wider search: thresholds, narrow buffers, registration shift)
import sys, os, io, contextlib
import numpy as np
W = sys.argv[1]
src = open(os.path.dirname(os.path.abspath(__file__)) + '/analyze.py', encoding='utf-8').read()
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(src.split("# alignment check")[0], 'analyze', 'exec'))
HS[:] = [1, 2, 3, 5, 7, 10]
B = [0.8, 2, 5, 8, 10, 12, 15, 18, 20]
def run(s, bufs):
    F, _ = road_fracs(img, pts_for(s), g, bufs)
    return {(h, b): stats(F[:, j, k], ref, CUTS) for j, b in enumerate(bufs) for k, h in enumerate(HS)}
t = run((0, 0), B)
for name, key in (('sp', lambda k: t[k]['sp']), ('mae', lambda k: -t[k]['mae'])):
    k = max(t, key=key); print('best', name, k, t[k])
sh = {}
for dx in (-5, 0, 5, 10, 15):
    for dy in (-5, 0, 5, 10):
        u = run((dx, dy), [15])
        k = max(u, key=lambda k: u[k]['sp']); sh[(dx, dy)] = (u[k]['sp'], k[0], u[k]['mae'])
print('shift best', sorted(sh.items(), key=lambda x: -x[1][0])[:4])
F, _ = road_fracs(img, pts_for((0, 0)), g, [15])
x = F[:, 0, 2]
print('pred==0 frac %.3f; among ref==0 pred mean %.1f; ref>0 n=%d sp=%.2f' % ((x.round() == 0).mean(), x[ref == 0].mean(), (ref > 0).sum(), pear(rank(x[ref > 0]), rank(ref[ref > 0]))))
