// 公園檢視：兩種著色、等級與設施篩選、搜尋排序、資訊面板
(function (CM) {
  'use strict';
  const { esc, has, int, dist, area, pct, heat } = CM.fmt;

  // parks.json 欄位索引
  const F = { name: 0, cls: 1, m2: 2, shade: 3, green: 4, diff: 5, water: 6, toilet: 7, accessible: 8, outdoor: 9, indoorM: 10, dispenserM: 11, play: 12, court: 13, x: 14, y: 15, rings: 16, feature: 17, heatAvg: 18, cityDiff: 19 };
  const CLASS_VAR = { 1: '--c1', 2: '--c2', 3: '--c3', 4: '--c4', none: '--c5' };
  const FACILITY = [[F.toilet, '有公廁'], [F.outdoor, '有戶外涼適點'], [F.play, '有遊戲場'], [F.court, '有球場']];
  const ROAD_RANK = { primary: 0, secondary: 1, tertiary: 2 };
  const DEFAULT_HEAT_BREAKS = [-1, -.3, .3, 1];
  const DEFAULT_HINT = '點公園看細節。點空白處，找離那裡最近的公園。';

  const prefs = { mode: 'shade' };
  const cls = p => has(p[F.cls]) ? p[F.cls] : 'none';

  function createParkView(ctx) {
    const { index, map, ui } = ctx;
    const labels = CM.text.parkLabels(index);
    let breaks = index.display && index.display.park_heat_diff_breaks;
    if (!Array.isArray(breaks) || breaks.length !== 4) { CM.text.warn('display.park_heat_diff_breaks'); breaks = DEFAULT_HEAT_BREAKS; }
    const [b0, b1, b2, b3] = breaks;
    const HEAT = [['低 ' + -b0 + ' 級以上', '--t1'], ['低 ' + -b1 + '–' + -b0 + ' 級', '--t2'], ['差不多', '--t3'], ['高 ' + b2 + '–' + b3 + ' 級', '--t4'], ['高 ' + b3 + ' 級以上', '--t5']];
    const heatBin = v => v <= b0 ? 0 : v <= b1 ? 1 : v < b2 ? 2 : v < b3 ? 3 : 4;

    let d, parks = [], streets = [], off = {}, fac = {}, sel = null, pin = null, mode = 'shade', showAll = false, query = '', sort = 'area';

    const trees = () => ctx.trees();
    const treeCount = p => (trees() && trees().park[p.i] && trees().park[p.i][0]) || 0;
    const facOk = p => FACILITY.every(([i]) => !fac[i] || p[i]);
    const anyFacility = () => Object.values(fac).some(Boolean);
    const visible = p => facOk(p) && (p[F.name] || !anyFacility()) && !(mode === 'shade' && p[F.name] && off[cls(p)]);
    const colorVar = p => !p[F.name] ? '--c0' : mode === 'shade' ? CLASS_VAR[cls(p)] : has(p[F.diff]) ? HEAT[heatBin(p[F.diff])][1] : '--c0';
    const named = () => parks.filter(p => p[F.name]);

    /* ---------- 幾何 ---------- */
    function inside(p, x, y) {
      let c = false;
      for (const r of p[F.rings]) {
        for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
          if ((r[i + 1] > y) !== (r[j + 1] > y) && x < (r[j] - r[i]) * (y - r[i + 1]) / (r[j + 1] - r[i + 1]) + r[i]) c = !c;
        }
      }
      return c;
    }
    /** 點到公園邊界的距離（園內為 0） */
    function distanceTo(p, x, y) {
      if (inside(p, x, y)) return 0;
      let best = 1e12;
      for (const r of p[F.rings]) {
        for (let i = 0, n = r.length; i < n; i += 2) {
          const j = (i + 2) % n, dx = r[j] - r[i], dy = r[j + 1] - r[i + 1];
          const t = Math.max(0, Math.min(1, ((x - r[i]) * dx + (y - r[i + 1]) * dy) / (dx * dx + dy * dy || 1)));
          best = Math.min(best, Math.hypot(x - r[i] - t * dx, y - r[i + 1] - t * dy));
        }
      }
      return best;
    }

    /* ---------- 繪圖 ---------- */
    function path(p) {
      const cx = map.cx;
      cx.beginPath();
      for (const r of p[F.rings]) { map.line(r); cx.closePath(); }
    }

    function drawStreets() {
      const { cx, col, S } = map;
      cx.strokeStyle = col['--road']; cx.lineCap = cx.lineJoin = 'round';
      const widths = [Math.max(2.5, 20 * S), Math.max(1.3, 13 * S), Math.max(.8, 9 * S), Math.max(.7, 6 * S)];
      for (let k = 3; k >= 0; k--) {
        if (k === 3 && S < .09) continue;
        cx.lineWidth = widths[k];
        cx.beginPath();
        for (const r of streets) if ((ROAD_RANK[r[1]] ?? 3) === k && map.visible(r.box)) map.line(r[9]);
        cx.stroke();
      }
    }

    function draw() {
      const { cx, col, S, X, Y, W, H } = map;
      cx.globalAlpha = map.dim ? .45 : 1;
      drawStreets();
      for (const p of parks) {
        if (!visible(p)) continue;
        cx.fillStyle = col[colorVar(p)];
        if (map.visible(p.box)) { path(p); cx.fill('evenodd'); }
        const radius = Math.sqrt(p[F.m2] / 3.14) * S;
        if (p[F.name] && radius < 4) { cx.beginPath(); cx.arc(p[F.x] * S + X, p[F.y] * S + Y, 4, 0, 7); cx.fill(); }
      }
      cx.globalAlpha = 1;
      if (sel) { cx.strokeStyle = col['--ink']; cx.lineWidth = 3; path(sel); cx.stroke(); }
      if (ctx.treeState.on && trees()) CM.trees.draw(cx, trees().groups, col, S, X, Y, W, H, ctx.treeState.bad);
      ctx.drawOverlays();
      if (pin) {
        cx.fillStyle = col['--p']; cx.strokeStyle = col['--bg']; cx.lineWidth = 3;
        cx.beginPath(); cx.arc(pin[0] * S + X, pin[1] * S + Y, 8, 0, 7); cx.stroke(); cx.fill();
      }
    }

    function labelMap(m, put) {
      const { S, X, Y, col } = m;
      if (sel && sel[F.name]) put(sel[F.name], sel[F.x] * S + X, sel[F.y] * S + Y, 15, col['--ink']);
      for (const [text, x, y, kind] of CM.roads.sortLabels(m.base.label)) {
        if (kind !== 'p') put(text, x * S + X, y * S + Y, 13, col['--ink'], 1);
      }
      for (const p of parks) {
        if (!p[F.name] || !visible(p) || Math.sqrt(p[F.m2]) * S <= (S > .3 ? 8 : 13)) continue;
        const radius = Math.sqrt(p[F.m2] / 3.14) * S;
        put(p[F.name], p[F.x] * S + X, p[F.y] * S + Y + (radius < 16 ? radius + 9 : 0), 14, col['--ink']);
      }
      if (S <= .13) return;
      const seen = {};
      for (const r of streets) {
        if (!r[0] || S < .25 && (ROAD_RANK[r[1]] ?? 3) > 1 || seen[r[0]] > 1 || r[7] < 50 || r[1] === 'footway' || r[1] === 'path' || !map.visible(r.box)) continue;
        if (put(r[0], (r.box[0] + r.box[2]) / 2 * S + X, (r.box[1] + r.box[3]) / 2 * S + Y, 13, col['--sub'])) seen[r[0]] = (seen[r[0]] || 0) + 1;
      }
    }

    /* ---------- 資訊面板 ---------- */
    const near = m => !has(m) ? '無資料' : m < 30 ? '園內或緊鄰' : '約 ' + dist(m);

    function treeBlock(p) {
      if (!trees()) return '';
      const t = trees().park[p.i];
      if (!t) return '<br><small>普查樹木：無紀錄</small>';
      const [n, kinds, carbon, species, growth] = t;
      return '<br><i>普查樹木</i>：' + int(n) + ' 株、' + kinds + ' 種<br>主要樹種：' +
        species.map(([s, c]) => esc(trees().species[s]) + ' ' + c).join('、') +
        '<br>生長狀況：' + growth.map((c, i) => c ? CM.trees.NAMES[i] + ' ' + c : '').filter(Boolean).join('、') +
        (has(carbon) ? '<br>固碳量（來源值）：' + int(carbon) : '');
    }

    function show(p) {
      sel = p;
      const facilities = [p[F.toilet] ? '公廁' + (p[F.accessible] ? '（含無障礙）' : '') : '', p[F.outdoor] ? '戶外涼適點' : '', p[F.play] ? '遊戲場' : '', p[F.court] ? '球場' : ''].filter(Boolean).join('、');
      let thermal = '';
      if (has(p[F.diff])) thermal = heat(p[F.diff], '本區公園平均') + '<br>' + (has(p[F.cityDiff]) ? heat(p[F.cityDiff], '全市公園平均') + '<br>' : '');
      else thermal = '無地表溫度資料<br>';
      ctx.showInfo('<b>' + esc(p[F.name] || '未命名綠地') + '</b>・' + area(p[F.m2]) + '<br>' +
        (p[F.name] ? '<i>' + esc(labels[cls(p)].name) + '</i>・' : '') + '樹蔭 ' + pct(p[F.shade]) + '，綠覆蓋 ' + pct(p[F.green]) +
        (p[F.water] >= 5 ? '，水面占 ' + p[F.water] + '%' : '') + '<br>' + thermal +
        (facilities ? '設施：' + facilities + '<br>' : '') + (p[F.feature] ? '市府介紹：' + esc(p[F.feature]) + '<br>' : '') +
        '最近的室內涼適點：' + near(p[F.indoorM]) + '<br>最近有飲水機的涼適點：' + near(p[F.dispenserM]) + treeBlock(p));
      map.redraw();
    }

    function showNearest(x, y) {
      pin = [x, y]; sel = null;
      const list = named().map(p => [distanceTo(p, x, y), p]).sort((a, b) => a[0] - b[0]);
      const picks = [];
      for (const [title, found] of [
        ['最近的公園', list.find(q => facOk(q[1]))],
        ['最近' + labels[2].name + '以上', list.find(q => q[1][F.cls] === 1 || q[1][F.cls] === 2)],
        ['最近' + labels[1].name, list.find(q => q[1][F.cls] === 1)]]) {
        if (found && !picks.some(v => v[1] === found)) picks.push([title, found]);
      }
      if (!picks.length) { ctx.showInfo('<b>本區沒有有名稱的公園</b>'); map.redraw(); return; }
      ctx.showInfo('<b>離這裡最近（本區內）</b>' + picks.map(([title, [m, p]]) =>
        '<button type="button" class="near" data-i="' + p.i + '"><i>' + esc(p[F.name]) + '</i>・' + dist(m) + '<br>' + title + '，樹蔭 ' + pct(p[F.shade]) + '</button>').join('') + '<small>直線距離</small>');
      map.redraw();
    }

    function go(p, keepPin) {
      if (!keepPin) pin = null;
      map.touched = true;
      const b = [...p.box];
      if (keepPin && pin) { b[0] = Math.min(b[0], pin[0]); b[1] = Math.min(b[1], pin[1]); b[2] = Math.max(b[2], pin[0]); b[3] = Math.max(b[3], pin[1]); }
      map.fit(b[0], b[1], b[2], b[3], 70, .8);
      show(p);
    }

    function pick(px, py) {
      if (!parks.length) return;
      if (ctx.overlayPick(px, py)) { pin = null; sel = null; map.redraw(); return; }
      const x = (px - map.X) / map.S, y = (py - map.Y) / map.S;
      let hit = null, best = 12 / map.S;
      for (const p of parks) {
        if (!visible(p)) continue;
        const q = Math.min(distanceTo(p, x, y), Math.max(0, Math.hypot(p[F.x] - x, p[F.y] - y) - 4 / map.S));
        if (q < best || q === 0 && best === 0 && p[F.m2] < hit[F.m2]) { best = q; hit = p; }
      }
      if (hit) { pin = null; show(hit); }
      else if (ctx.areaPick(px, py)) { pin = null; sel = null; map.redraw(); }
      else showNearest(x, y);
    }

    /* ---------- 控制列 ---------- */
    function classKeys() {
      return named().some(p => !has(p[F.cls])) ? [1, 2, 3, 4, 'none'] : [1, 2, 3, 4];
    }

    function renderControls() {
      ui.tabs.innerHTML = [['shade', '樹蔭分級'], ['heat', '地表溫度']].map(([k, name]) =>
        '<button type="button" data-v="' + k + '" aria-pressed="' + (mode === k) + '"' + (k === 'heat' && d.noHeat ? ' disabled' : '') + '>' + name + '</button>').join('');
      ui.note.hidden = !d.noHeat;
      ui.note.textContent = d.noHeat ? d.name + '沒有地表溫度資料，只提供樹蔭分級。' : '';
      ui.legend.innerHTML = mode === 'shade'
        ? classKeys().map(k => '<button type="button" data-c="' + k + '" aria-pressed="' + !off[k] + '"><u style="background:var(' + CLASS_VAR[k] + ')"></u>' + esc(labels[k].name) + '</button>').join('')
        : HEAT.map(([name, v]) => '<span><u style="background:var(' + v + ')"></u>' + name + '</span>').join('');
      ui.filters.innerHTML = FACILITY.map(([i, name]) => '<button type="button" data-f="' + i + '" aria-pressed="' + !!fac[i] + '">' + name + '</button>').join('');
      updateHint();
    }

    function updateHint() {
      const n = named().filter(facOk).length;
      let text = anyFacility() ? (n ? '符合的有 ' + n + ' 座，清單也同步篩選。' : '沒有同時符合的公園，請少選一項。') : DEFAULT_HINT;
      if (mode === 'heat') text += ' 顏色是與本區公園平均比較的熱度分級差，不是溫度數值。';
      ui.hint.textContent = text;
    }

    function onTab(k) { mode = prefs.mode = k; renderControls(); map.redraw(); }
    function onLegend(b) {
      off[b.dataset.c] = !off[b.dataset.c];
      b.setAttribute('aria-pressed', !off[b.dataset.c]);
      map.redraw();
    }
    function onFilter(b) {
      const k = b.dataset.f;
      fac[k] = !fac[k];
      b.setAttribute('aria-pressed', !!fac[k]);
      updateHint(); renderList(); map.redraw();
    }

    /* ---------- 地圖下方的小節 ---------- */
    const item = (p, value) => {
      const detail = [value.includes('%') || value.includes('株') || value === '無紀錄' ? area(p[F.m2]) : '樹蔭 ' + pct(p[F.shade]), has(p[F.diff]) ? heat(p[F.diff], '本區公園平均') : ''].filter(Boolean).join('，');
      return '<li><button type="button" class="dot" data-i="' + p.i + '"><u style="background:var(' + CLASS_VAR[cls(p)] + ')"></u><b>' + esc(p[F.name]) + '</b><strong>' + value + '</strong><small>' + detail + '</small></button></li>';
    };

    function renderSections() {
      const s = d.sum;
      const bar = (title, v, color) => has(v) ? '<div class="dist"><span>' + title + '</span><b>' + pct(v) + '</b><div style="background:linear-gradient(90deg,var(' + color + ') ' + v + '%,var(--line) ' + v + '%)"></div></div>' : '';
      const para = k => '<p><strong>' + esc(labels[k].name) + '</strong>：' + esc(labels[k].def) + '</p>';
      const walkM = (index.rules && index.rules.walk && index.rules.walk.within_m) || 500;
      ui.sections.innerHTML =
        '<section><div class="w"><h2>' + CM.text.walkHeadline(s) + '</h2><p class="lead">住宅街道直線 ' + walkM + ' 公尺內有公園的長度占比。可跨區計算，不含外縣市。</p>' +
          bar('任何有名稱的公園', s.in500_any, '--c2') + bar(esc(labels[1].name) + '的公園', s.in500_shade, '--c1') + '</div></section>' +
        '<section><div class="w two"><div><h2>走得涼：樹蔭多的公園</h2><p class="lead" id="cool-lead"></p><ul class="ls" id="park-cool"></ul></div>' +
          '<div><h2>需要涼：大片缺蔭的公園</h2><p class="lead" id="need-lead"></p><ul class="ls" id="park-need"></ul></div></div></section>' +
        '<section><div class="w"><h2>找公園</h2><p class="lead" id="park-count"></p><div class="find"><input id="park-q" type="search" placeholder="輸入公園名稱" aria-label="公園名稱">' +
          '<select id="park-sort" aria-label="排序"><option value="area">面積大到小</option><option value="shade">樹蔭多到少</option>' +
          (d.noHeat ? '' : '<option value="temp">溫度低到高</option>') + '<option value="trees">普查株數</option></select></div>' +
          '<ul class="ls" id="park-list"></ul><button type="button" class="more" id="park-more">顯示全部</button></div></section>' +
        '<section><div class="w"><h2>這張圖怎麼看</h2><div class="notes">' + [1, 2, 3, 4].map(para).join('') +
          '<p><strong>樹蔭</strong>：' + esc(CM.text.shadeMeaning(index)) + (CM.text.methodText(index, 'shade') ? '' : '公園以扣除水面後的面積計算。') + '</p>' +
          (d.noHeat ? '' : '<p><strong>地表溫度</strong>：衛星地表溫度的全市分級，圖上顯示與本區有名稱公園平均的級差，不是溫度數值，也不是氣溫。</p>') +
          '<p><strong>公園範圍</strong>：共 ' + int(s.parks) + ' 塊，其中 ' + int(s.parks - s.parks_named) + ' 塊沒有名稱，以淡色顯示，不列入清單與統計。範圍不是市府清冊，可能漏掉小公園。設施沒有標示不代表沒有。</p>' +
          '<p id="park-tree-note"></p><p><strong>校園樹木</strong>：' + esc(CM.text.schoolNote(d)) + '</p><p><strong>受保護樹木與淨化區</strong>：' + esc(CM.text.pointNote(d)) + '</p><p><strong>喬木觀察紀錄</strong>：' + esc(CM.text.obsNote(d)) + '</p><p><strong>森林圖層</strong>：' + esc(CM.text.forestNote(d)) + '</p></div></div></section>';

      const byId = id => document.getElementById(id);
      byId('park-q').oninput = e => { query = e.target.value.trim(); renderList(); };
      byId('park-sort').onchange = e => { sort = e.target.value; renderList(); };
      byId('park-more').onclick = () => { showAll = true; renderList(); };
      for (const id of ['park-cool', 'park-need', 'park-list']) {
        byId(id).onclick = e => {
          const b = e.target.closest('button');
          if (!b) return;
          const p = parks[b.dataset.i];
          off = {};
          if (!facOk(p)) fac = {};
          renderControls(); renderList();
          go(p);
          ctx.scrollToMap();
        };
      }
    }

    function renderFeatured() {
      const all = named(), t = (index.rules && index.rules.park && index.rules.park.thresholds) || {};
      const top = (lead, listId, leadId, filter, minArea, order, value, empty) => {
        let list = all.filter(filter), min = minArea;
        if (list.filter(p => p[F.m2] >= min).length) list = list.filter(p => p[F.m2] >= min); else min = 0;
        document.getElementById(leadId).textContent = (min ? (min / 1e4) + ' 公頃以上，' : '') + lead;
        document.getElementById(listId).innerHTML = list.sort(order).slice(0, 10).map(p => item(p, value(p))).join('') || '<li class="hint">' + empty + '</li>';
      };
      top('依樹蔭比例排序。點一下，地圖會跳過去。', 'park-cool', 'cool-lead', p => p[F.cls] === 1, 5000, (a, b) => b[F.shade] - a[F.shade], p => pct(p[F.shade]), '本區沒有樹蔭多的公園。');
      top((has(t.tree_15) ? '樹蔭不到 ' + t.tree_15 + '%，' : '') + '而且綠覆蓋也少，依面積排序。', 'park-need', 'need-lead', p => p[F.cls] === 4, 3000, (a, b) => b[F.m2] - a[F.m2], p => area(p[F.m2]), '本區沒有這一類的公園。');
    }

    function renderList() {
      const el = document.getElementById('park-list');
      if (!el || !parks.length) return;
      const last = v => has(v) ? v : Infinity;
      const orders = {
        area: (a, b) => b[F.m2] - a[F.m2],
        shade: (a, b) => (has(b[F.shade]) ? b[F.shade] : -1) - (has(a[F.shade]) ? a[F.shade] : -1),
        temp: (a, b) => last(a[F.diff]) - last(b[F.diff]),
        trees: (a, b) => treeCount(b) - treeCount(a)
      };
      const value = p => sort === 'trees' ? (treeCount(p) ? int(treeCount(p)) + ' 株' : '無紀錄') : sort === 'shade' ? pct(p[F.shade]) : area(p[F.m2]);
      const list = named().filter(p => facOk(p) && p[F.name].includes(query)).sort(orders[sort]);
      el.innerHTML = list.slice(0, showAll || query ? 999 : 12).map(p => item(p, value(p))).join('') || '<li class="hint">找不到符合的公園，換個名稱或取消篩選。</li>';
      document.getElementById('park-more').hidden = showAll || !!query || list.length <= 12;
      document.getElementById('park-count').textContent = int(list.length) + ' 座有名稱的公園與綠地';
    }

    function treeNote() {
      const el = document.getElementById('park-tree-note');
      if (!el) return;
      const s = d.sum, t = trees();
      let text = '<strong>公園裡的普查樹木</strong>：本區指派到公園範圍的有 ' + int(s.trees_park) + ' 株。';
      if (t && parks.length) {
        const withTrees = parks.filter(treeCount).sort((a, b) => treeCount(b) - treeCount(a));
        text += parks.length + ' 個公園與綠地範圍中，' + withTrees.length + ' 個有普查樹木。';
        const top = withTrees.filter(p => p[F.name]).slice(0, 3);
        if (top.length) text += '株數最多的是' + top.map(p => esc(p[F.name]) + '（' + int(treeCount(p)) + ' 株）').join('、') + '。';
      }
      el.innerHTML = text + '沒有紀錄不代表沒有樹；固碳量為來源值。';
    }

    return {
      title: district => CM.text.parkTitle(district),
      subtitle: district => CM.text.parkSubtitle(district),
      mapLabel: district => district.name + '公園地圖，方向鍵移動，加減鍵縮放',
      enter(district) {
        d = district; parks = []; streets = []; off = {}; fac = {}; sel = null; pin = null; showAll = false; query = ''; sort = 'area';
        mode = d.noHeat ? 'shade' : prefs.mode;
        renderControls();
        renderSections();
      },
      load: () => CM.data.parks(d.key),
      ready(data) { parks = data; renderControls(); renderFeatured(); renderList(); treeNote(); },
      // 道路只當背景與路名用，晚到沒關係
      extras: () => [[CM.data.roads(d.key), v => { streets = v; }, '道路底圖']],
      treesReady() { renderList(); treeNote(); },
      clearSelection() { sel = null; pin = null; map.redraw(); },
      onTab, onLegend, onFilter,
      onInfoClick(b) { if (b.dataset.i !== undefined) go(parks[b.dataset.i], true); },
      draw, pick, labels: labelMap
    };
  }

  CM.parks = { create: createParkView };
})(globalThis.CM = globalThis.CM || {});
