// 普查樹木：分組與繪製（畫法、配色、形狀沿用原兩頁）；校園樹木另用黃色空心圓環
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

  /* ---------- 校園樹木：黃色圓環加深色外框，中心透空，和普查樹木的實心形狀分開 ---------- */
  const schoolRadius = S => Math.max(2.8, Math.min(6.5, S * 8));
  let sprite = null, spriteKey = '';

  /** 圓環先畫在小畫布上，之後逐點貼圖（株數多時比逐點描邊快） */
  function ringSprite(r, ratio, col) {
    const key = [r, ratio, col['--s1'], col['--s2']].join();
    if (key !== spriteKey) {
      const lw = Math.max(1.6, r * .45), size = Math.ceil((r + lw / 2 + 1.5) * 2);
      sprite = document.createElement('canvas');
      sprite.width = sprite.height = Math.ceil(size * ratio);
      sprite.size = sprite.width / ratio;
      const c = sprite.getContext('2d');
      c.setTransform(ratio, 0, 0, ratio, 0, 0);
      c.beginPath(); c.arc(sprite.size / 2, sprite.size / 2, r, 0, 7);
      c.strokeStyle = col['--s2']; c.lineWidth = lw + 2; c.stroke();
      c.strokeStyle = col['--s1']; c.lineWidth = lw; c.stroke();
      spriteKey = key;
    }
    return sprite;
  }

  function drawSchool(cx, pts, col, S, X, Y, W, H, selected) {
    const r = schoolRadius(S), img = ringSprite(r, cx.getTransform().a, col), half = img.size / 2;
    const cell = r * .7, seen = new Set(); // 縮小時同一小格只畫一個（格線跟著地圖走，平移不閃動）
    for (const p of pts) {
      const x = p[0] * S + X, y = p[1] * S + Y;
      if (x < -10 || y < -10 || x > W + 10 || y > H + 10) continue;
      if (r < 5) {
        const c = Math.floor(p[0] * S / cell) * 100003 + Math.floor(p[1] * S / cell);
        if (seen.has(c)) continue;
        seen.add(c);
      }
      cx.drawImage(img, x - half, y - half, img.size, img.size);
    }
    if (selected) {
      const x = selected[0] * S + X, y = selected[1] * S + Y;
      cx.beginPath(); cx.arc(x, y, r + 5, 0, 7);
      cx.strokeStyle = col['--bg']; cx.lineWidth = 5; cx.stroke();
      cx.strokeStyle = col['--ink']; cx.lineWidth = 2.5; cx.stroke();
    }
  }

  CM.trees = { NAMES, bucket, draw, drawSchool, schoolRadius };
})(globalThis.CM = globalThis.CM || {});
