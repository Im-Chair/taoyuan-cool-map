// 點位疊圖：喬木觀察紀錄、校園樹木、空氣品質淨化區、受保護樹木。只供參考，不參與任何分級。
// 要加一層：在 LAYERS 加一項（鍵名同資料檔名與 index 摘要欄位），顏色變數加到 style.css 與 map.js。
(function (CM) {
  'use strict';
  const { esc } = CM.fmt;

  /* ---------- 符號 ---------- */

  // 受保護樹木：青綠色五角星；空氣品質淨化區：藍色六角形路標（尖腳指到位置，讓出公園名稱）
  function corners(c, x, y, n, radius) {
    for (let i = 0; i < n; i++) {
      const [r, a] = [radius(i), -Math.PI / 2 + i * 2 * Math.PI / n];
      c[i ? 'lineTo' : 'moveTo'](x + r * Math.cos(a), y + r * Math.sin(a));
    }
    c.closePath();
  }
  function star(c, x, y, r, col) {
    c.beginPath(); corners(c, x, y, 10, i => i % 2 ? r * .52 : r * 1.25);
    c.lineJoin = 'round'; c.strokeStyle = col['--pt2']; c.lineWidth = 3; c.stroke();
    c.fillStyle = col['--pt1']; c.fill();
  }
  function hexagon(c, x, y, r, col) {
    c.beginPath(); corners(c, x, y, 6, () => r * 1.1);
    c.lineJoin = 'round'; c.strokeStyle = col['--az2']; c.lineWidth = 3; c.stroke();
    c.fillStyle = col['--az1']; c.fill();
    c.beginPath(); c.arc(x, y, r * .36, 0, 7); c.fillStyle = '#fff'; c.fill();
  }

  // 喬木觀察紀錄：倒三角（和都市林套疊工具同一層一致），淺色模式深棕、深色模式米膚色，各加對比襯邊
  function triDown(c, x, y, r, col) {
    c.beginPath(); c.moveTo(x - r * 1.15, y - r * .7); c.lineTo(x + r * 1.15, y - r * .7); c.lineTo(x, y + r * 1.25); c.closePath();
    c.lineJoin = 'round'; c.strokeStyle = col['--ob2']; c.lineWidth = Math.min(2.8, r * .65); c.stroke();
    c.fillStyle = col['--ob']; c.fill();
  }
  // 點很多（全市 6,000 多點）：縮小時跟著縮成小三角，放大才回到完整大小
  const smallRadius = S => Math.max(2.2, Math.min(6.5, S * 9));

  const bigRadius = S => Math.max(6, Math.min(10, S * 14));

  const pinHeight = S => bigRadius(S) * 1.1 + 9;
  function pinTail(c, x, y, h, col) {
    c.lineCap = 'round';
    for (const [color, width] of [['--az2', 5], ['--az1', 2.4]]) {
      c.beginPath(); c.moveTo(x, y); c.lineTo(x, y - h); c.strokeStyle = col[color]; c.lineWidth = width; c.stroke();
    }
  }

  /** 大符號的共用畫法；lift 是符號中心比實際位置高出的像素 */
  function symbols(paint, lift = () => 0, radius = bigRadius) {
    return (cx, data, map, sel) => {
      const { col, S, X, Y, W, H } = map, r = radius(S), h = lift(S);
      cx.save();
      for (const p of data.pts) {
        const x = p[0] * S + X, y = p[1] * S + Y;
        if (x < -16 || y < -16 || x > W + 16 || y > H + 32) continue;
        if (h) pinTail(cx, x, y, h, col);
        paint(cx, x, y - h, r, col);
      }
      if (sel) {
        cx.beginPath(); cx.arc(sel[0] * S + X, sel[1] * S + Y - h, r * 1.25 + 5, 0, 7);
        cx.strokeStyle = col['--bg']; cx.lineWidth = 5; cx.stroke();
        cx.strokeStyle = col['--ink']; cx.lineWidth = 2.5; cx.stroke();
      }
      cx.restore();
    };
  }

  const svg = body => '<svg viewBox="0 0 16 16" aria-hidden="true">' + body + '</svg>';
  const sameSpot = (data, p) => data.pts.filter(q => q !== p && q[0] === p[0] && q[1] === p[1]);

  /* ---------- 文字 ---------- */

  const protectedLines = (data, p) => ['受保護樹木・編號 ' + p[3], '樹高 ' + p[4] + ' 公尺', '胸高直徑 ' + p[5] + ' 公尺', '胸高樹圍 ' + p[6] + ' 公尺'];
  const airLines = (data, p) => [data.type[p[2]], '維護管理單位：' + p[4], '地址：' + p[5], '核定面積（原始值，單位來源未明示）：' + p[6]];
  const panel = (title, lines) => '<b>' + esc(title) + '</b><br>' + lines.map(esc).join('<br>');

  /* ---------- 喬木觀察紀錄的面板 ---------- */
  const speciesHtml = ([zh, sci]) => zh ? esc(zh) : '<em>' + esc(sci) + '</em>';
  function obsRecord(data, r) {
    const [si, date, license, gbif, note] = r;
    return '<div class="obs">' + speciesHtml(data.species[si]) + '<br><small>' +
      esc([gbif ? 'GBIF' : '高速公路局' + (note ? '（' + note + '）' : ''), date, license].join('・')) +
      (gbif ? '・<a href="https://www.gbif.org/occurrence/' + encodeURIComponent(gbif) + '" target="_blank" rel="noopener">GBIF 紀錄</a>' : '') +
      '</small></div>';
  }

  /* ---------- 圖層清單：順序即疊畫順序，後者在上、點選時優先 ---------- */

  const LAYERS = [
    {
      key: 'tree_obs', name: '喬木觀察紀錄', order: 1, // 按鈕排在最後；疊畫在最下層
      swatch: svg('<path d="M2 3.5h12L8 14z" style="fill:var(--ob);stroke:var(--ob2);stroke-width:1.6;stroke-linejoin:round"/>'),
      minScale: .1,
      hitRadius: S => smallRadius(S) + 4,
      draw: symbols(triDown, undefined, smallRadius),
      tip(data, p) {
        const names = [...new Set(p[2].map(r => data.species[r[0]][0] || data.species[r[0]][1]))];
        return ['喬木觀察紀錄（非單株普查）', names.slice(0, 3).join('、') + (names.length > 3 ? '等 ' + names.length + ' 種' : ''), p[2].length + ' 筆紀錄'];
      },
      info: (data, p) => '<b>喬木觀察紀錄（非單株普查）</b><br><small>這個位置共 ' + p[2].length + ' 筆' + (p[2].length > 8 ? '，往下捲動看全部' : '') + '</small>' +
        p[2].map(r => obsRecord(data, r)).join('')
    },
    {
      key: 'school_trees', name: '校園樹木',
      swatch: svg('<circle cx="8" cy="8" r="5" style="fill:none;stroke:var(--s2);stroke-width:5"/><circle cx="8" cy="8" r="5" style="fill:none;stroke:var(--s1);stroke-width:2.6"/>'),
      minScale: .12, // 縮得太小時不判定，避免蓋掉道路與公園的點選
      hitRadius: S => CM.trees.schoolRadius(S) + 3,
      draw: (cx, data, map, sel) => CM.trees.drawSchool(cx, data.pts, map.col, map.S, map.X, map.Y, map.W, map.H, sel),
      tip: (data, p) => [data.schools[p[3]], data.species[p[2]]].concat(p[4] ? ['備註：' + p[4]] : []),
      info(data, p) {
        const same = sameSpot(data, p).length;
        return panel(data.schools[p[3]], ['校園樹木・' + data.species[p[2]]].concat(p[4] ? ['備註：' + p[4]] : [])) +
          (same ? '<br><small>同一位置另有 ' + same + ' 株</small>' : '');
      }
    },
    {
      key: 'air_zones', name: '空氣品質淨化區',
      swatch: svg('<path d="M8 10v5.5" style="stroke:var(--az1);stroke-width:2"/><path d="M8 .7l5 2.9v5.8L8 12.3 3 9.4V3.6z" style="fill:var(--az1);stroke:var(--az2);stroke-width:1.2"/><circle cx="8" cy="6.5" r="2" style="fill:#fff"/>'),
      minScale: 0,
      hitRadius: S => bigRadius(S) + 4,
      lift: pinHeight,
      draw: symbols(hexagon, pinHeight),
      tip: (data, p) => [p[3], data.type[p[2]]],
      info: (data, p) => panel(p[3], airLines(data, p)) +
        sameSpot(data, p).map(q => '<br><br>' + panel(q[3], airLines(data, q))).join('')
    },
    {
      key: 'protected_trees', name: '受保護樹木',
      swatch: svg('<path d="M8 .8l2 4.7 5.1.4-3.9 3.3 1.2 5-4.400-2.700-4.400 2.700 1.200-5L.9 5.900l5.100-.4z" style="fill:var(--pt1);stroke:var(--pt2);stroke-width:1.4;stroke-linejoin:round"/>'),
      minScale: 0,
      hitRadius: S => bigRadius(S) + 4,
      draw: symbols(star),
      tip: (data, p) => [data.species[p[2]] + '（受保護樹木）', '編號 ' + p[3]],
      info(data, p) {
        const same = sameSpot(data, p);
        return panel(data.species[p[2]], protectedLines(data, p)) +
          same.slice(0, 5).map(q => '<br><br>' + panel(data.species[q[2]], protectedLines(data, q))).join('') +
          (same.length > 5 ? '<br><small>同一位置另有 ' + (same.length - 5) + ' 株</small>' : '');
      }
    }
  ];

  /** 最靠近 (mx, my) 且在 tol 公尺內的點，沒有回傳 null */
  function nearest(pts, mx, my, tol) {
    let hit = null, best = tol * tol;
    for (const p of pts) {
      const q = (p[0] - mx) * (p[0] - mx) + (p[1] - my) * (p[1] - my);
      if (q <= best) { best = q; hit = p; }
    }
    return hit;
  }

  CM.overlays = { LAYERS, nearest };
})(globalThis.CM = globalThis.CM || {});
