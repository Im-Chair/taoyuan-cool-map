// 普查樹木：分組與繪製（畫法、配色、形狀沿用原兩頁）
(function (CM) {
  'use strict';
  const NAMES = ['良好', '枯死', '斷頭', '不良', '危木'];

  /** 依生長狀況分成五組，每組是攤平的 [x,y,…] */
  function bucket(pts) {
    const g = [[], [], [], [], []];
    for (const p of pts) (g[p[2] - 1] || g[3]).push(p[0], p[1]);
    return g;
  }

  // 放大時的形狀：0 圓、1 叉、2 三角、3 菱形、4 方形
  function shape(cx, k, x, y, r) {
    if (k === 0) { cx.moveTo(x + r, y); cx.arc(x, y, r, 0, 7); }
    else if (k === 1) { cx.moveTo(x - r, y - r); cx.lineTo(x + r, y + r); cx.moveTo(x + r, y - r); cx.lineTo(x - r, y + r); }
    else if (k === 2) { cx.moveTo(x, y - r * 1.2); cx.lineTo(x + r * 1.15, y + r * .8); cx.lineTo(x - r * 1.15, y + r * .8); cx.closePath(); }
    else if (k === 3) { cx.moveTo(x, y - r * 1.3); cx.lineTo(x + r * 1.3, y); cx.lineTo(x, y + r * 1.3); cx.lineTo(x - r * 1.3, y); cx.closePath(); }
    else cx.rect(x - r * .9, y - r * .9, r * 1.8, r * 1.8);
  }

  /** 良好的先畫（小、中性色），有狀況的最後畫（1.6 倍、至少 3px、描邊） */
  function draw(cx, groups, col, S, X, Y, W, H, badOnly) {
    const q = Math.max(1.2, Math.min(5.5, S * 8)), w = Math.max(3, q * 1.6), shaped = w >= 5;
    const x0 = (-8 - X) / S, x1 = (W + 8 - X) / S, y0 = (-8 - Y) / S, y1 = (H + 8 - Y) / S;
    const cw = Math.ceil(W) + 18;
    const seen = q < 2.5 ? new Uint8Array(cw * (Math.ceil(H) + 18)) : null; // 縮小時每個螢幕像素只畫一個良好點
    groups.forEach((a, k) => {
      if (badOnly && !k) return;
      const v = [], d = k ? w : q;
      for (let i = 0; i < a.length; i += 2) {
        const x = a[i], y = a[i + 1];
        if (x > x0 && x < x1 && y > y0 && y < y1) {
          const px = x * S + X, py = y * S + Y;
          if (seen && !k) {
            const c = (px + 9 | 0) + cw * (py + 9 | 0);
            if (seen[c]) continue;
            seen[c] = 1;
          }
          v.push(px, py);
        }
      }
      const c = col['--g' + (k + 1)];
      if (shaped) {
        const t = k === 1 ? Math.max(1.8, d * .3) : 0;
        for (let j = 0; j < v.length; j += 200) { // 分批畫，避免單一路徑過大
          cx.beginPath();
          for (let i = j; i < j + 200 && i < v.length; i += 2) shape(cx, k, v[i], v[i + 1], d / 2);
          cx.strokeStyle = col['--bg']; cx.lineWidth = t + 2; cx.stroke();
          if (t) { cx.strokeStyle = c; cx.lineWidth = t; cx.stroke(); }
          else { cx.fillStyle = c; cx.fill(); }
        }
      } else {
        if (k || q >= 2.5) {
          cx.fillStyle = col['--bg'];
          for (let i = 0; i < v.length; i += 2) cx.fillRect(v[i] - d / 2 - 1, v[i + 1] - d / 2 - 1, d + 2, d + 2);
        }
        cx.fillStyle = c;
        for (let i = 0; i < v.length; i += 2) cx.fillRect(v[i] - d / 2, v[i + 1] - d / 2, d, d);
      }
    });
  }

  CM.trees = { NAMES, bucket, draw };
})(globalThis.CM = globalThis.CM || {});
