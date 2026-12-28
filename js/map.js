// 共用 Canvas 地圖：平移縮放、底圖、地名標籤。
// 畫什麼由 layer 決定：layer.draw(map)、layer.pick(x, y)、layer.labels(map, put)
(function (CM) {
  'use strict';
  const COLOR_VARS = ['ink', 'bg', 'sub', 'land', 'out', 'water', 'rail', 'mw', 'road', 'line',
    'c0', 'c1', 'c2', 'c3', 'c4', 'c5', 'p', 't1', 't2', 't3', 't4', 't5', 'g1', 'g2', 'g3', 'g4', 'g5', 's1', 's2', 'pt1', 'pt2', 'az1', 'az2', 'ob', 'ob2',
    'fp', 'fa', 'fc', 'ft1', 'ft2', 'ft3', 'ft4', 'ft5', 'ft6', 'ft7'];
  const MAX_SCALE = 3;

  function createMap(box, canvas) {
    const cx = canvas.getContext('2d');
    const view = {
      cx, S: .05, X: 0, Y: 0, W: 1, H: 1, col: {},
      district: null, base: null, veg: null, layer: null, dim: false,
      touched: false, lastFrameMs: 0
    };
    let frame = 0;

    function readColors() {
      const probe = document.createElement('i');
      probe.style.display = 'none';
      document.body.append(probe);
      for (const name of COLOR_VARS) {
        probe.style.color = 'var(--' + name + ')';
        view.col['--' + name] = getComputedStyle(probe).color;
      }
      probe.remove();
    }

    view.redraw = () => {
      if (frame) return;
      frame = requestAnimationFrame(() => { frame = 0; view.render(); });
    };

    /** 把攤平座標加進目前路徑 */
    view.line = p => {
      const { S, X, Y } = view;
      cx.moveTo(p[0] * S + X, p[1] * S + Y);
      for (let i = 2; i < p.length; i += 2) cx.lineTo(p[i] * S + X, p[i + 1] * S + Y);
    };
    view.visible = b => b[2] * view.S + view.X > -20 && b[0] * view.S + view.X < view.W + 20 &&
      b[3] * view.S + view.Y > -20 && b[1] * view.S + view.Y < view.H + 20;

    function strokeLines(lines, color, width, dash) {
      if (!lines || !lines.length) return;
      cx.strokeStyle = color; cx.lineWidth = width; cx.setLineDash(dash || []);
      cx.beginPath(); for (const p of lines) view.line(p); cx.stroke();
      cx.setLineDash([]);
    }

    function drawBase() {
      const { base, col, S } = view;
      cx.fillStyle = col['--land'];
      cx.beginPath(); for (const r of base.edge) view.line(r); cx.fill('evenodd');
      cx.globalAlpha = view.dim ? .45 : 1;
      if (view.veg) {
        const [x0, y0, x1, y1] = base.veg || view.district.veg;
        cx.drawImage(view.veg, x0 * S + view.X, y0 * S + view.Y, (x1 - x0) * S, (y1 - y0) * S);
      }
      cx.fillStyle = col['--water'];
      cx.beginPath(); for (const p of base.water || []) view.line(p); cx.fill('nonzero');
      cx.lineCap = cx.lineJoin = 'round';
      strokeLines(base.river, col['--water'], Math.max(1.5, 14 * S));
      strokeLines(base.motorway, col['--mw'], Math.max(3, 18 * S));
      strokeLines(base.rail, col['--rail'], 1.5, [6, 4]);
      strokeLines(base.neigh, col['--sub'], 1, [2, 4]);
      strokeLines(base.edge, col['--sub'], 1.5);
    }

    /** 回傳放標籤用的函式：超出畫面或重疊就不畫 */
    function labeler() {
      const used = [];
      return (text, x, y, size, color, dot) => {
        cx.font = (size > 13 ? 700 : 500) + ' ' + size + 'px "Noto Sans TC","PingFang TC",sans-serif';
        const half = cx.measureText(text).width / 2 + 5, ty = dot ? y - 14 : y;
        if (x - half < 0 || x + half > view.W || ty < 10 || ty > view.H - 8) return false;
        if (used.some(b => Math.abs(b[0] - x) < b[2] + half && Math.abs(b[1] - ty) < size + 5)) return false;
        used.push([x, ty, half]);
        if (dot) {
          cx.fillStyle = view.col['--ink']; cx.strokeStyle = view.col['--bg']; cx.lineWidth = 2;
          cx.beginPath(); cx.arc(x, y, 4, 0, 7); cx.stroke(); cx.fill();
        }
        cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.lineWidth = 4;
        cx.strokeStyle = view.col['--bg']; cx.strokeText(text, x, ty);
        cx.fillStyle = color; cx.fillText(text, x, ty);
        return true;
      };
    }

    view.render = () => {
      if (!box.clientWidth) return;
      const t0 = performance.now();
      const ratio = canvas.width / view.W;
      cx.setTransform(ratio, 0, 0, ratio, 0, 0);
      cx.fillStyle = view.col['--out'];
      cx.fillRect(0, 0, view.W, view.H);
      if (view.base && view.layer) {
        drawBase();
        cx.globalAlpha = 1;
        if (view.under) view.under(view); // 森林面圖層
        view.layer.draw(view);
        view.layer.labels(view, labeler());
      }
      view.lastFrameMs = performance.now() - t0;
    };

    /* ---------- 視角 ---------- */
    const bounds = () => view.district ? view.district.bounds : [-5000, -5000, 5000, 5000];
    function minScale() {
      const b = bounds();
      return Math.min(view.W / (b[2] - b[0]), view.H / (b[3] - b[1])) * .8;
    }
    function clamp() {
      const b = bounds(), { W, H } = view;
      view.S = Math.min(MAX_SCALE, Math.max(minScale(), view.S));
      view.X = Math.min(W / 2 - b[0] * view.S, Math.max(W / 2 - b[2] * view.S, view.X));
      view.Y = Math.min(H / 2 - b[1] * view.S, Math.max(H / 2 - b[3] * view.S, view.Y));
    }
    view.zoom = (factor, x = view.W / 2, y = view.H / 2) => {
      const old = view.S;
      view.S = Math.min(MAX_SCALE, Math.max(minScale(), view.S * factor));
      const f = view.S / old;
      view.X = x - (x - view.X) * f;
      view.Y = y - (y - view.Y) * f;
      clamp(); view.redraw();
    };
    view.pan = (dx, dy) => { view.X += dx; view.Y += dy; clamp(); view.redraw(); };
    view.fit = (x0, y0, x1, y1, pad = 20, max = 1.2) => {
      view.S = Math.min(max, (view.W - 2 * pad) / Math.max(60, x1 - x0), (view.H - 2 * pad) / Math.max(60, y1 - y0));
      view.X = view.W / 2 - (x0 + x1) / 2 * view.S;
      view.Y = view.H / 2 - (y0 + y1) / 2 * view.S;
      clamp(); view.redraw();
    };
    view.whole = () => view.fit(...bounds(), 10);

    /** 換區：回到全區；同一區切換檢視則保留視角 */
    view.setDistrict = district => {
      if (view.district !== district) {
        view.district = district;
        view.touched = false;
      }
      view.base = view.veg = view.layer = null;
      size();
    };

    function size() {
      if (!box.clientWidth) return;
      const dpr = Math.min(2, devicePixelRatio || 1);
      const mx = (view.W / 2 - view.X) / view.S, my = (view.H / 2 - view.Y) / view.S;
      view.W = box.clientWidth; view.H = box.clientHeight;
      canvas.width = view.W * dpr; canvas.height = view.H * dpr;
      if (view.touched) {
        view.X = view.W / 2 - mx * view.S; view.Y = view.H / 2 - my * view.S;
        view.redraw();
      } else view.whole();
    }

    /* ---------- 操作 ---------- */
    const pointers = new Map();
    let moved = 0, pinch = null;
    const position = e => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    canvas.addEventListener('pointerdown', e => {
      canvas.setPointerCapture(e.pointerId);
      if (!pointers.size) moved = 0;
      pointers.set(e.pointerId, position(e));
      pinch = null; view.touched = true;
    });
    // 滑鼠停在地圖上（未按住）時回報位置；view.onHover(null) 表示收起提示
    const hover = (x, y) => view.onHover && view.onHover(x, y);
    canvas.addEventListener('pointerleave', () => hover(null));
    canvas.addEventListener('pointerdown', () => hover(null));
    canvas.addEventListener('wheel', () => hover(null), { passive: true });
    canvas.addEventListener('pointermove', e => {
      if (e.pointerType === 'mouse' && !pointers.size) hover(...position(e));
      const old = pointers.get(e.pointerId);
      if (!old) return;
      const now = position(e);
      if (pointers.size === 1) {
        view.X += now[0] - old[0]; view.Y += now[1] - old[1];
        moved += Math.hypot(now[0] - old[0], now[1] - old[1]);
      }
      pointers.set(e.pointerId, now);
      if (pointers.size === 2) {
        moved = 99;
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]), x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
        if (pinch) { view.X += x - pinch[1]; view.Y += y - pinch[2]; view.zoom(d / pinch[0], x, y); }
        pinch = [d, x, y];
      }
      clamp(); view.redraw();
    });
    const up = e => {
      if (!pointers.delete(e.pointerId)) return;
      pinch = null;
      if (e.type === 'pointerup' && !pointers.size && moved < 8 && view.layer) {
        const [x, y] = position(e);
        view.layer.pick(x, y);
      }
    };
    canvas.addEventListener('pointerup', up);
    canvas.addEventListener('pointercancel', up);
    canvas.addEventListener('wheel', e => {
      e.preventDefault(); view.touched = true;
      view.zoom(Math.exp(-e.deltaY * .0016), ...position(e));
    }, { passive: false });
    box.addEventListener('keydown', e => {
      if (e.target !== box) return;
      const step = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
      if (step) view.pan(...step);
      else if (e.key === '+' || e.key === '=') view.zoom(1.4);
      else if (e.key === '-') view.zoom(1 / 1.4);
      else return;
      view.touched = true; e.preventDefault();
    });

    new ResizeObserver(size).observe(box);
    const recolor = () => { readColors(); view.redraw(); };
    view.recolor = recolor;
    new MutationObserver(recolor).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    matchMedia('(prefers-color-scheme:dark)').addEventListener('change', recolor);
    document.fonts && document.fonts.ready.then(view.redraw);
    readColors();
    return view;
  }

  CM.createMap = createMap;
})(globalThis.CM = globalThis.CM || {});
