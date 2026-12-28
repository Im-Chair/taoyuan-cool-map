// 道路檢視：四個圖層、分類開關、涼適點、清單與資訊面板
(function (CM) {
  'use strict';
  const { esc, has, int, dist, km, pct, heat } = CM.fmt;

  const KIND = { primary: '主要道路', secondary: '次要道路', tertiary: '地區道路', residential: '住宅街道', unclassified: '一般道路', living_street: '生活街道', alley: '巷弄', pedestrian: '行人徒步區', footway: '步道', path: '小徑', cycleway: '自行車道', track: '產業道路' };
  const WIDTH = { primary: 3, secondary: 2.6, tertiary: 2.1 };
  const THIN = 1.25;
  const widthOf = r => WIDTH[r[1]] || THIN;
  const CAT_VAR = { 0: '--c0', 1: '--c1', 2: '--c2', 3: '--c3', 4: '--c4', pri: '--c5', none: '--c0' };
  const CAT_ORDER = ['pri', 4, 1, 2, 3, 0];          // 圖例順序
  const CAT_DRAW = ['none', 0, 3, 4, 2, 'pri', 1];   // 疊畫順序，後者在上
  const LAYERS = [['cat', '涼熱綜合'], ['shade', '樹蔭比例'], ['trees', '行道樹密度'], ['heat', '地表溫度']];
  const NEEDS_HEAT = ['cat', 'heat'];
  const DEFAULT_BREAKS = { road_shade_breaks: [10, 40, 75], road_tree_per100_breaks: [.1, 5, 10, 20], road_heat_diff_breaks: [-1.5, -.5, .5, 1.5] };

  function breaks(index, key) {
    const b = index.display && index.display[key];
    if (Array.isArray(b) && b.length === DEFAULT_BREAKS[key].length) return b;
    CM.text.warn('display.' + key);
    return DEFAULT_BREAKS[key];
  }
  const binOf = (v, b) => { let i = 0; while (i < b.length && v >= b[i]) i++; return i; };

  /** 每個圖層：色階 [名稱, 顏色變數]、路段落在哪一階、疊畫順序 */
  function scales(index, labels) {
    const base = CM.text.heatBase(index);
    const s = breaks(index, 'road_shade_breaks');
    const t = breaks(index, 'road_tree_per100_breaks');
    const h = breaks(index, 'road_heat_diff_breaks');
    const per = v => v < 1 ? '' : v;
    return {
      cat: {
        items: CAT_ORDER.map(k => ({ key: k, name: labels[k].name, color: CAT_VAR[k] })),
        bin: r => r[2] === null ? 'none' : r[3] ? 'pri' : r[2],
        order: CAT_DRAW,
        hint: '點分類可以隱藏或顯示。點地圖上的路段或涼適點看細節。'
      },
      shade: {
        items: [['不到 ' + s[0] + '%', '--c5'], [s[0] + '–' + s[1] + '%', '--c4'], [s[1] + '–' + s[2] + '%', '--c2'], [s[2] + '% 以上', '--c1']].map(([name, color], i) => ({ key: i, name, color })),
        bin: r => has(r[4]) ? binOf(r[4], s) : 'none',
        order: ['none', 0, 1, 2, 3],
        hint: '道路與兩側範圍內的樹蔭占比。' + CM.text.shadeMeaning(index)
      },
      trees: {
        items: [[per(t[0]) ? '不到 ' + t[0] + ' 株' : '沒有普查行道樹', '--c0'], [(per(t[0]) ? t[0] + '–' : '不到 ') + t[1] + ' 株', '--c4'], [t[1] + '–' + t[2] + ' 株', '--c3'], [t[2] + '–' + t[3] + ' 株', '--c2'], [t[3] + ' 株以上', '--c1']].map(([name, color], i) => ({ key: i, name, color })),
        bin: r => has(r[10]) ? binOf(r[10], t) : 'none',
        order: ['none', 0, 1, 2, 3, 4],
        hint: '每百公尺道路旁列管的普查行道樹株數。沒有紀錄不代表沒有樹。'
      },
      heat: {
        items: [['低 ' + -h[0] + ' 級以上', '--c1'], ['低 ' + -h[1] + '–' + -h[0] + ' 級', '--c2'], ['相差 ' + h[2] + ' 級內', '--c0'], ['高 ' + h[2] + '–' + h[3] + ' 級', '--c4'], ['高 ' + h[3] + ' 級以上', '--c5']].map(([name, color], i) => ({ key: i, name, color })),
        bin: r => has(r[6]) ? binOf(r[6], h) : 'none',
        order: ['none', 2, 1, 3, 4, 0],
        hint: '與' + base + '比較的地表溫度分級差（不是溫度數值，也不是氣溫）。'
      }
    };
  }

  /* 跨區保留的偏好：圖層與涼適點篩選 */
  const prefs = { layer: 'cat', indoor: true, outdoor: true, water: false };

  function createRoadView(ctx) {
    const { index, map, ui } = ctx;
    const labels = CM.text.roadLabels(index);
    const scale = scales(index, labels);
    const base = CM.text.heatBase(index);
    let d, roads = [], cool = [], off = {}, sel = null, selName = '', layer = 'cat';

    const trees = () => ctx.trees();
    const coolVisible = p => (p[3] ? prefs.outdoor : prefs.indoor) && (!prefs.water || p[5]);
    const coolRadius = () => Math.max(2.2, Math.min(8, map.S * 32));
    const shown = r => layer !== 'cat' || !off[scale.cat.bin(r)];
    const colorOf = r => {
      const k = scale[layer].bin(r), item = scale[layer].items.find(i => i.key === k);
      return map.col[item ? item.color : '--c0'];
    };

    /* ---------- 繪圖 ---------- */
    function draw() {
      const { cx, col, S, X, Y, W, H } = map;
      const k = Math.min(3.2, Math.max(.75, S * 7));
      const groups = {}, visible = roads.filter(r => map.visible(r.box));
      for (const r of visible) {
        if (!shown(r)) continue;
        (groups[scale[layer].bin(r) + '|' + widthOf(r)] ||= []).push(r);
      }
      for (const b of scale[layer].order) {
        const item = scale[layer].items.find(i => i.key === b);
        for (const w of [THIN, 2.1, 2.6, 3]) {
          const g = groups[b + '|' + w];
          if (!g) continue;
          cx.strokeStyle = col[item ? item.color : '--c0'];
          cx.lineWidth = w * k * (b === 'none' || (layer === 'cat' && b === 0) ? .6 : 1);
          cx.beginPath(); for (const r of g) map.line(r[9]); cx.stroke();
        }
      }
      if (selName || sel && sel.box) {
        const g = selName ? visible.filter(r => r[0] === selName) : [sel];
        const m = Math.max(1, k * .8);
        for (const [color, width] of [['--ink', 7 * m + 1], ['--bg', 4 * m]]) {
          cx.strokeStyle = col[color]; cx.lineWidth = width;
          cx.beginPath(); for (const r of g) map.line(r[9]); cx.stroke();
        }
        for (const r of g) { cx.strokeStyle = colorOf(r); cx.lineWidth = 2.6 * m; cx.beginPath(); map.line(r[9]); cx.stroke(); }
      }
      if (ctx.treeState.on && trees()) CM.trees.draw(cx, trees().groups, col, S, X, Y, W, H, ctx.treeState.bad);
      ctx.drawOverlays();
      drawCool();
    }

    function drawCool() {
      const { cx, col, S, X, Y, W, H } = map, q = coolRadius();
      cx.fillStyle = col['--p']; cx.strokeStyle = col['--bg']; cx.lineWidth = q > 4 ? 2 : 1;
      for (const p of cool) {
        if (!coolVisible(p)) continue;
        const x = p[1] * S + X, y = p[2] * S + Y;
        if (x < -9 || y < -9 || x > W + 9 || y > H + 9) continue;
        const z = p === sel ? q + 3 : q;
        cx.beginPath();
        if (p[3]) { cx.moveTo(x, y - z * 1.1); cx.lineTo(x + z, y + z * .8); cx.lineTo(x - z, y + z * .8); cx.closePath(); }
        else cx.arc(x, y, z, 0, 7);
        cx.stroke(); cx.fill();
      }
    }

    function labelRoads(put) {
      const { S, X, Y, col } = map;
      const level = S > .35 ? 3 : S > .16 ? 2 : S > .085 ? 1 : 0;
      if (!level) return;
      const seen = {};
      for (const w of [3, 2.6, 2.1, THIN]) {
        if (w < 2.6 && level < 2 || w < 2 && level < 3) continue;
        for (const r of roads) {
          if (widthOf(r) !== w || !r[0] || seen[r[0]] > 1 || r[7] < 50 || !map.visible(r.box)) continue;
          if (put(r[0], (r.box[0] + r.box[2]) / 2 * S + X, (r.box[1] + r.box[3]) / 2 * S + Y, 13, col['--sub'])) {
            seen[r[0]] = (seen[r[0]] || 0) + 1;
          }
        }
      }
    }

    /* ---------- 資訊面板 ---------- */
    const species = list => list.map(([s, c]) => esc(trees().species[s]) + ' ' + c).join('、');
    const noTree = '<br><small>普查行道樹：無紀錄</small>';

    function showRoad(r) {
      const bin = scale.cat.bin(r), t = trees() && trees().road[r.i];
      let tree = '';
      if (trees()) tree = t ? '<br>普查行道樹：' + t[0] + ' 株（每百公尺 ' + t[1] + ' 株）<br>主要樹種：' + species(t[2]) : noTree;
      const cat = bin === 'none' ? '<small>本區無涼熱分類</small>' : '<i style="color:var(' + (bin === 0 ? '--sub' : CAT_VAR[bin]) + ')">' + labels[bin].name + '</i>';
      ctx.showInfo('<b>' + esc(r[0] || '未命名' + (KIND[r[1]] || '道路')) + '</b><br>' + cat + '・' + (KIND[r[1]] || '道路') + '・這段約 ' + r[7] + ' 公尺<br>' +
        '樹蔭 ' + pct(r[4]) + '，綠覆蓋 ' + pct(r[5]) + '<br>' +
        (has(r[6]) ? heat(r[6], base) + '<br>' : '無地表溫度資料<br>') +
        '沿街 40 公尺內 ' + r[8] + ' 處店家與機構' + tree);
    }

    function showName(name, group) {
      let total = 0, len = 0, shade = 0, shadeLen = 0, heatSum = 0, heatLen = 0;
      const found = new Map();
      for (const r of group) {
        len += r[7];
        if (has(r[4])) { shade += r[4] * r[7]; shadeLen += r[7]; }
        if (has(r[6])) { heatSum += r[6] * r[7]; heatLen += r[7]; }
        const t = trees() && trees().road[r.i];
        if (!t) continue;
        total += t[0];
        for (const [s, c] of t[2]) found.set(s, (found.get(s) || 0) + c);
      }
      let tree = '';
      if (trees()) tree = total ? '<br>普查行道樹：共 ' + int(total) + ' 株<br>主要樹種：' + species([...found].sort((a, b) => b[1] - a[1]).slice(0, 3)) : noTree;
      ctx.showInfo('<b>' + esc(name) + '</b><br>本區內長度 ' + km(len) + '<br>' +
        (shadeLen ? '平均樹蔭 ' + pct(shade / shadeLen) + '<br>' : '') +
        (heatLen ? heat(heatSum / heatLen, base) + '<br>' : '') +
        '點路上任一段看細節' + tree);
    }

    function showCool(p) {
      const has4 = [[4, '冷氣'], [5, '飲水機'], [6, '座位'], [7, '廁所']].filter(k => p[k[0]]).map(k => k[1]);
      ctx.showInfo('<b>' + esc(p[0]) + '</b><br><i style="color:var(--p)">' + (p[3] ? '戶外涼適點' : '室內涼適點') + '</i>' +
        (has4.length ? '・' + has4.join('、') : '') + '<br>' + esc(p[8] || '') + '<br>' + esc(p[9] || '開放時間未提供'));
    }

    function pick(x, y) {
      const { S, X, Y } = map, mx = (x - X) / S, my = (y - Y) / S;
      if (S > .07) {
        let hit = null, best = Math.max(12, coolRadius() + 5) / S;
        for (const p of cool) {
          const q = Math.hypot(p[1] - mx, p[2] - my);
          if (coolVisible(p) && q < best) { best = q; hit = p; }
        }
        if (hit) { selName = ''; sel = hit; showCool(hit); map.redraw(); return; }
      }
      if (ctx.overlayPick(x, y)) { selName = ''; sel = null; map.redraw(); return; }
      let hit = null, best = 16 / S;
      for (const r of roads) {
        if (!shown(r)) continue;
        const b = r.box;
        if (mx < b[0] - best || mx > b[2] + best || my < b[1] - best || my > b[3] + best) continue;
        const p = r[9];
        for (let i = 0; i < p.length - 2; i += 2) {
          const dx = p[i + 2] - p[i], dy = p[i + 3] - p[i + 1];
          const t = Math.max(0, Math.min(1, ((mx - p[i]) * dx + (my - p[i + 1]) * dy) / (dx * dx + dy * dy || 1)));
          const q = Math.hypot(mx - p[i] - t * dx, my - p[i + 1] - t * dy);
          if (q < best) { best = q; hit = r; }
        }
      }
      selName = ''; sel = hit;
      if (hit) showRoad(hit); else if (!ctx.areaPick(x, y)) ctx.hideInfo();
      map.redraw();
    }

    function selectName(name) {
      const g = roads.filter(r => r[0] === name);
      if (!g.length) return;
      sel = null; selName = name; off = {};
      renderControls();
      map.touched = true;
      map.fit(Math.min(...g.map(r => r.box[0])), Math.min(...g.map(r => r.box[1])), Math.max(...g.map(r => r.box[2])), Math.max(...g.map(r => r.box[3])), 40);
      showName(name, g);
      ctx.scrollToMap();
    }

    /* ---------- 控制列 ---------- */
    function renderControls() {
      ui.tabs.innerHTML = LAYERS.map(([k, name]) => '<button type="button" data-v="' + k + '" aria-pressed="' + (layer === k) + '"' +
        (d.noHeat && NEEDS_HEAT.includes(k) ? ' disabled' : '') + '>' + name + '</button>').join('');
      ui.note.hidden = !d.noHeat;
      ui.note.textContent = d.noHeat ? d.name + '沒有地表溫度資料，「涼熱綜合」與「地表溫度」兩個圖層停用。' : '';
      const sc = scale[layer];
      ui.legend.innerHTML = sc.items.map(i => {
        const swatch = '<u style="background:var(' + i.color + ')"></u>' + esc(i.name);
        return layer === 'cat' ? '<button type="button" data-c="' + i.key + '" aria-pressed="' + !off[i.key] + '">' + swatch + '</button>' : '<span>' + swatch + '</span>';
      }).join('');
      const dot = '<svg viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="6"/></svg>';
      const tri = '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M7 1l6 12H1z"/></svg>';
      ui.filters.innerHTML = [['indoor', dot + '室內涼適點'], ['outdoor', tri + '戶外涼適點'], ['water', '只看有飲水機']]
        .map(([k, html]) => '<button type="button" data-f="' + k + '" aria-pressed="' + prefs[k] + '">' + html + '</button>').join('');
      ui.hint.textContent = sc.hint;
    }

    function onTab(k) { layer = prefs.layer = k; renderControls(); map.redraw(); }
    function onLegend(b) {
      off[b.dataset.c] = !off[b.dataset.c];
      b.setAttribute('aria-pressed', !off[b.dataset.c]);
      map.redraw();
    }
    function onFilter(b) {
      const k = b.dataset.f;
      prefs[k] = !prefs[k];
      b.setAttribute('aria-pressed', prefs[k]);
      map.redraw();
    }

    /* ---------- 地圖下方的小節 ---------- */
    function shareSection() {
      const s = d.sum;
      if (!s.cat_pct) {
        return '<section><div class="w"><h2>這一區只看樹蔭</h2><p class="lead">' + esc(d.name) + '沒有地表溫度資料，無法分出涼熱類別。道路兩側樹蔭長度加權平均 ' + pct(s.shade) + '，綠覆蓋 ' + pct(s.green) + '。</p></div></section>';
      }
      const order = [4, 0, 3, 2, 1];
      return '<section><div class="w"><h2>' + esc(d.name) + '的路，各類占多少</h2><p class="lead">依道路長度計算。需要涼包含優先降溫路段' +
        (s.pri_m ? '（' + km(s.pri_m) + '）' : '') + '。</p><div class="stack">' +
        order.map(i => '<i style="width:' + s.cat_pct[i] + '%;background:var(' + CAT_VAR[i] + ')" title="' + esc(labels[i].name) + ' ' + s.cat_pct[i] + '%"></i>').join('') +
        '</div><ul class="share">' + order.map(i => '<li><u style="background:var(' + CAT_VAR[i] + ')"></u>' + esc(labels[i].name) + ' ' + s.cat_pct[i] + '%</li>').join('') + '</ul></div></section>';
    }

    function listSection() {
      const block = (title, lead, rows, cls) => '<div><h2>' + title + '</h2><p class="lead">' + lead + '</p>' +
        (rows && rows.length ? '<ul class="ls ' + cls + '">' + rows.map(([name, level, full, shade, diff]) =>
          '<li><button type="button" data-n="' + esc(name) + '"><b>' + esc(name) + '</b><strong>' + dist(level) + '</strong><small>本區內全長 ' + dist(full) + '，平均樹蔭 ' + pct(shade) +
          (has(diff) ? '，' + heat(diff, base) : '') + '</small></button></li>').join('') + '</ul>'
          : '<p class="hint">沒有這一類的具名道路。</p>') + '</div>';
      if (!d.sum.cat_pct) return '';
      return '<section><div class="w two" id="road-lists">' +
        block('走得涼的路', '依走得涼的長度排序。點一下，地圖會跳過去。', d.sum.cool_top, 'cool') +
        block('需要涼的路', '依需要涼的長度排序。', d.sum.need_top, 'need') + '</div></section>';
    }

    function noteSection() {
      const s = d.sum, para = (t, x) => '<p><strong>' + esc(t) + '</strong>：' + esc(x) + '</p>';
      let html = '';
      if (!d.noHeat) html += [1, 2, 3, 4, 'pri', 0].map(k => para(labels[k].name, labels[k].def)).join('');
      html += para('樹蔭比例', CM.text.shadeMeaning(index));
      if (CM.text.methodText(index, 'green')) html += para('綠覆蓋', CM.text.methodText(index, 'green'));
      html += para('行道樹密度', '路段旁每百公尺的普查行道樹株數。');
      if (!d.noHeat) html += para('地表溫度', CM.text.methodText(index, 'heat') || '衛星地表溫度分成 0–6 級，是全市相對排名；圖上顯示與' + base + '的級差，不是溫度數值。');
      if (!d.noHeat) html += para('跨區比較', '熱度一律和' + base + '比，外圍區「需要涼」很少，只代表比這個基準涼，不代表有樹蔭。');
      return '<section><div class="w"><h2>這張圖怎麼看</h2><div class="notes">' + html +
        '<p><strong>涼適點</strong>：本區戶外 ' + int(s.cool_out) + ' 處、室內 ' + int(s.cool_in) + ' 處，其中 ' + int(s.cool_water) + ' 處有飲水機。</p>' +
        '<p id="tree-note"></p>' + para('校園樹木', CM.text.schoolNote(d)) + para('受保護樹木與淨化區', CM.text.pointNote(d)) + para('喬木觀察紀錄', CM.text.obsNote(d)) + para('森林圖層', CM.text.forestNote(d)) + '</div></div></section>';
    }

    function treeNote() {
      const el = document.getElementById('tree-note');
      if (!el) return;
      const s = d.sum, gt = s.trees_gt || [];
      const bad = gt.slice(1).reduce((a, b) => a + b, 0);
      let text = '<strong>普查樹木</strong>：本區共 ' + int(s.trees) + ' 株養護工程處列管的普查樹木，其中有狀況（枯死、斷頭、不良、危木）' + int(bad) + ' 株。指派到路段的有 ' + int(s.trees_road) + ' 株。';
      const t = trees();
      if (t && roads.length) {
        let n = 0, len = 0, total = 0;
        for (const r of roads) { total += r[7]; if (t.road[r.i]) { n++; len += r[7]; } }
        const share = v => v > 0 && v < .01 ? '不到 1%' : Math.round(v * 100) + '%';
        text += '旁邊有普查行道樹的路段占 ' + share(n / roads.length) + '（占道路總長 ' + share(len / total) + '）。';
      }
      el.innerHTML = text + '沒有紀錄不代表沒有樹。';
    }

    function renderSections() {
      ui.sections.innerHTML = shareSection() + listSection() + noteSection();
      const lists = document.getElementById('road-lists');
      if (lists) lists.onclick = e => { const b = e.target.closest('button'); if (b) selectName(b.dataset.n); };
      treeNote();
    }

    return {
      title: district => CM.text.roadTitle(district),
      subtitle: district => CM.text.roadSubtitle(district),
      mapLabel: district => district.name + '涼爽路段地圖，方向鍵移動，加減鍵縮放',
      /** 進入某區：重置選取與分類開關，不需要資料的部分先畫好 */
      enter(district) {
        d = district; roads = []; cool = []; off = {}; sel = null; selName = '';
        layer = d.noHeat && NEEDS_HEAT.includes(prefs.layer) ? 'shade' : prefs.layer;
        renderControls();
        renderSections();
      },
      load: () => CM.data.roads(d.key),
      ready(data) { roads = data; treeNote(); },
      /** 附屬資料晚到也沒關係 */
      extras: () => [[CM.data.cool(d.key), v => { cool = v; }, '涼適點']],
      treesReady: treeNote,
      clearSelection() { sel = null; selName = ''; map.redraw(); },
      onTab, onLegend, onFilter,
      draw, pick,
      labels(m, put) {
        for (const [text, x, y] of sortLabels(m.base.label)) put(text, x * m.S + m.X, y * m.S + m.Y, 13, m.col['--ink'], 1);
        labelRoads(put);
      }
    };
  }

  /** 地標優先順序：車站、機關、里名、公園 */
  function sortLabels(list) {
    const rank = { s: 0, o: 1, v: 2, p: 3 };
    return [...(list || [])].sort((a, b) => rank[a[3]] - rank[b[3]]);
  }

  CM.roads = { create: createRoadView, sortLabels };
})(globalThis.CM = globalThis.CM || {});
