// 資料載入與快取：每個檔只抓一次；失敗的項目移出快取，可重試
(function (CM) {
  'use strict';
  const cache = new Map();

  function cached(key, make) {
    if (!cache.has(key)) {
      cache.set(key, make().catch(err => { cache.delete(key); throw err; }));
    }
    return cache.get(key);
  }

  const json = url => cached(url, () => fetch(url).then(r => {
    if (!r.ok) throw new Error(url + ' HTTP ' + r.status);
    return r.json();
  }));

  const image = url => cached(url, () => new Promise((resolve, reject) => {
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = () => reject(new Error(url + ' 載入失敗'));
    im.src = url;
  }));

  const path = (key, file) => 'data/d/' + key + '/' + file;

  /** 道路：補上索引與外接框 */
  const roads = key => cached('roads:' + key, () => json(path(key, 'roads.json')).then(list => {
    list.forEach((r, i) => {
      r.i = i;
      r.box = bbox([r[9]]);
    });
    return list;
  }));

  /** 公園：補上索引與外接框 */
  const parks = key => cached('parks:' + key, () => json(path(key, 'parks.json')).then(list => {
    list.forEach((p, i) => {
      p.i = i;
      p.box = bbox(p[16]);
    });
    return list;
  }));

  const trees = key => cached('trees:' + key, () => json(path(key, 'trees.json')).then(d => ({
    meta: d.meta, species: d.species, road: d.road, park: d.park, groups: CM.trees.bucket(d.pts)
  })));

  /** 點位疊圖：打開時才下載 */
  const overlay = (key, layer) => json(path(key, layer + '.json'));

  function bbox(lines) {
    const b = [1e9, 1e9, -1e9, -1e9];
    for (const p of lines) {
      for (let i = 0; i < p.length; i += 2) {
        if (p[i] < b[0]) b[0] = p[i];
        if (p[i] > b[2]) b[2] = p[i];
        if (p[i + 1] < b[1]) b[1] = p[i + 1];
        if (p[i + 1] > b[3]) b[3] = p[i + 1];
      }
    }
    return b;
  }

  CM.data = {
    index: () => json('data/index.json'),
    roads, parks, trees, overlay,
    base: key => cached('base:' + key, () => json(path(key, 'base.json')).then(Object.fromEntries)),
    cool: key => json(path(key, 'cool.json')),
    veg: key => image(path(key, 'veg.png'))
  };
})(globalThis.CM = globalThis.CM || {});
