// 啟動、hash 路由與行政區頁的共用外框
(function (CM) {
  'use strict';
  const DEFAULT_HASH = 'taoyuan';
  const $ = id => document.getElementById(id);

  const ui = {
    boot: $('boot'), cityPage: $('page-city'), page: $('page-district'), title: $('title'), subtitle: $('subtitle'),
    box: $('map'), load: $('load'), info: $('info'), infoBody: $('info-body'),
    tabs: $('mode-tabs'), note: $('mode-note'), legend: $('legend'), filters: $('filters'), hint: $('hint'),
    treeBar: $('tree-bar'), treeOn: $('tree-on'), treeBad: $('tree-bad'), treeLegend: $('tree-legend'),
    overlayLegend: $('overlay-legend'), tip: $('tip'), forestBar: $('forest-bar'), forestLegend: $('forest-legend'),
    sections: $('sections'), districtNav: $('district-nav'), viewNav: $('view-nav')
  };

  // 樹木開關是跨區、跨檢視保留的偏好
  const treeState = { on: false, bad: false };
  const overlayOn = {};
  const areaOn = {}; // 森林面圖層，預設全關

  function start(index) {
    const map = CM.createMap(ui.box, $('cv'));
    let current = null;   // 目前的檢視控制器
    let district = null;
    let trees = null;
    const { LAYERS, nearest, AREAS, areasAt, FOREST_TYPES } = CM.overlays;
    let areaData = {};    // 本區已載入的森林面圖層
    let areaState = {};   // 'loading'｜'error'
    let areaInfo = false; // 資訊面板正在顯示森林面圖層
    let loaded = {};      // 本區已載入的點位疊圖（打開才下載）
    let picked = null;    // 資訊面板正在顯示的疊圖點 { key, p }
    let token = 0;        // 換頁後丟棄舊的非同步結果

    const ctx = {
      index, map, ui, treeState,
      trees: () => trees,
      showInfo(html) { picked = null; areaInfo = false; ui.infoBody.innerHTML = html; ui.info.hidden = false; ui.info.scrollTop = 0; },
      hideInfo() { picked = null; ui.info.hidden = true; ui.infoBody.innerHTML = ''; },
      /** 疊在普查樹木之上 */
      drawOverlays() {
        for (const layer of LAYERS) {
          if (!active(layer)) continue;
          layer.draw(map.cx, loaded[layer.key], map, picked && picked.key === layer.key ? picked.p : null);
        }
      },
      /** 點到疊圖的點就開資訊面板並回傳 true */
      overlayPick(x, y) {
        const hit = overlayAt(x, y);
        if (!hit) { picked = null; return false; }
        ctx.showInfo(hit.layer.info(loaded[hit.layer.key], hit.p));
        picked = { key: hit.layer.key, p: hit.p };
        return true;
      },
      /** 點到森林面圖層就開資訊面板並回傳 true；道路、公園、點位都沒點到才會呼叫 */
      areaPick(x, y) {
        const mx = (x - map.X) / map.S, my = (y - map.Y) / map.S, parts = [];
        for (const layer of [...AREAS].reverse()) {
          if (!areaActive(layer)) continue;
          for (const f of areasAt(areaData[layer.key], mx, my)) parts.push(layer.info(f[0]));
        }
        if (!parts.length) return false;
        ctx.showInfo(parts.join('<br><br>'));
        areaInfo = true;
        return true;
      },
      scrollToMap() {
        ui.box.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
      }
    };
    /* ---------- 森林面圖層 ---------- */
    const areaActive = layer => !!areaOn[layer.key] && !!areaData[layer.key];
    map.under = () => { for (const layer of AREAS) if (areaActive(layer)) layer.paint(map, areaData[layer.key]); };
    function loadArea(key) {
      if (!areaOn[key] || !district || !district.sum[key] || areaData[key] || areaState[key] === 'loading') return;
      const mine = token;
      areaState[key] = 'loading';
      syncAreas();
      CM.data.overlay(district.key, key).then(d => {
        if (mine !== token) return;
        areaData[key] = d;
        delete areaState[key];
        syncTrees();
      }).catch(e => {
        console.warn(key + ' 載入失敗', e);
        if (mine !== token) return;
        areaState[key] = 'error';
        syncAreas();
      });
    }
    const areaButtons = AREAS.map(layer => {
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.area = layer.key;
      b.onclick = () => {
        const key = layer.key;
        if (areaState[key] === 'error') delete areaState[key]; // 重試
        else {
          areaOn[key] = !areaOn[key];
          if (!areaOn[key] && areaInfo) ctx.hideInfo();
        }
        syncTrees();
        loadArea(key);
      };
      ui.forestBar.append(b);
      return b;
    });
    function syncAreas() {
      if (!district) return;
      areaButtons.forEach((b, i) => {
        const { key, name, swatch } = AREAS[i], none = !district.sum[key], state = areaState[key];
        b.disabled = none;
        b.setAttribute('aria-pressed', !none && !!areaOn[key]);
        b.setAttribute('aria-busy', state === 'loading');
        b.innerHTML = swatch + name + (none ? '（本區無資料）' : state === 'loading' ? '（載入中…）' : state === 'error' ? '（載入失敗，點此重試）' : '');
      });
      const shown = AREAS.filter(areaActive);
      ui.forestLegend.hidden = !shown.length;
      ui.forestLegend.innerHTML = shown.map(layer => {
        if (layer.key !== 'forest_type') return '<span>' + layer.swatch + layer.name + '</span>';
        const has = district.sum.forest_type_by || {};
        return FOREST_TYPES.filter(t => t[0] in has).map(([type, color, dot]) =>
          '<span><u' + (dot ? ' class="dot" style="--dot:var(' + dot + ');background-color:var(' + color + ')"' : ' style="background:var(' + color + ')"') +
          '></u>林型：' + type + '</span>').join('');
      }).join('');
    }

    /* ---------- 點位疊圖 ---------- */
    const active = layer => !!overlayOn[layer.key] && !!loaded[layer.key];
    /** 畫面座標附近的疊圖點；上層優先 */
    function overlayAt(x, y) {
      for (let i = LAYERS.length - 1; i >= 0; i--) {
        const layer = LAYERS[i];
        if (!active(layer) || map.S < layer.minScale) continue;
        const lift = layer.lift ? layer.lift(map.S) : 0; // 路標符號畫在實際位置上方
        const p = nearest(loaded[layer.key].pts, (x - map.X) / map.S, (y + lift - map.Y) / map.S, layer.hitRadius(map.S) / map.S);
        if (p) return { layer, p };
      }
      return null;
    }
    map.onHover = (x, y) => {
      const hit = x === null ? null : overlayAt(x, y);
      ui.tip.hidden = !hit;
      if (!hit) return;
      ui.tip.textContent = hit.layer.tip(loaded[hit.layer.key], hit.p).join('\n');
      ui.tip.style.left = Math.max(8, Math.min(x + 14, map.W - ui.tip.offsetWidth - 8)) + 'px';
      ui.tip.style.top = Math.max(8, y + 16 + ui.tip.offsetHeight > map.H ? y - ui.tip.offsetHeight - 10 : y + 16) + 'px';
    };
    function loadOverlays() {
      for (const layer of LAYERS) {
        const key = layer.key;
        if (!overlayOn[key] || !district || loaded[key] || !district.sum[key]) continue;
        const mine = token;
        CM.data.overlay(district.key, key).then(t => {
          if (mine !== token) return;
          loaded[key] = t;
          syncTrees();
        }).catch(e => {
          console.warn(layer.name + '載入失敗', e);
          if (mine !== token) return;
          overlayOn[key] = false; // 讓按鈕彈回，再按一次即可重試
          syncTrees();
        });
      }
    }
    const overlayButtons = LAYERS.map(layer => {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = layer.name; b.dataset.layer = layer.key; b.hidden = true;
      b.style.order = layer.order || 0;
      b.onclick = () => {
        overlayOn[layer.key] = !overlayOn[layer.key];
        ui.tip.hidden = true;
        if (!overlayOn[layer.key] && picked && picked.key === layer.key) ctx.hideInfo();
        syncTrees();
        loadOverlays();
      };
      ui.treeBar.append(b);
      return b;
    });

    const views = { roads: CM.roads.create(ctx), parks: CM.parks.create(ctx) };

    /* ---------- 導覽 ---------- */
    ui.districtNav.innerHTML = '<a data-key="city" href="#city">全市</a>' +
      index.districts.map(d => '<a data-key="' + d.key + '" href="#' + d.key + '">' + CM.fmt.esc(d.name) + '</a>').join('');

    function parseHash() {
      const h = location.hash.slice(1);
      if (h === 'city') return { key: 'city', kind: 'city' };
      const m = /^([a-z]+)(-parks)?$/.exec(h);
      const d = m && index.districts.find(x => x.key === m[1]);
      if (d) return { key: d.key, kind: m[2] ? 'parks' : 'roads', district: d };
      const fallback = index.districts.find(x => x.key === DEFAULT_HASH) || index.districts[0];
      return { key: fallback.key, kind: 'roads', district: fallback };
    }

    function updateNav(route) {
      const suffix = route.kind === 'parks' ? '-parks' : '';
      for (const a of ui.districtNav.children) {
        const key = a.dataset.key;
        if (key !== 'city') a.href = '#' + key + suffix; // 換區時停留在同一種檢視
        if (key === route.key) {
          a.setAttribute('aria-current', 'page');
          const nav = ui.districtNav, n = nav.getBoundingClientRect(), r = a.getBoundingClientRect();
          nav.scrollLeft += (r.left + r.width / 2) - (n.left + n.width / 2);
        } else a.removeAttribute('aria-current');
      }
      ui.viewNav.hidden = route.kind === 'city';
      for (const a of ui.viewNav.children) {
        a.href = '#' + route.key + (a.dataset.kind === 'parks' ? '-parks' : '');
        if (a.dataset.kind === route.kind) a.setAttribute('aria-current', 'page');
        else a.removeAttribute('aria-current');
      }
    }

    /* ---------- 樹木疊圖開關 ---------- */
    function syncTrees() {
      // 本區沒有資料的圖層不顯示按鈕
      const has = LAYERS.map(layer => !!(district && district.sum[layer.key]));
      ui.treeBar.hidden = !trees && !has.some(Boolean);
      ui.treeOn.hidden = !trees;
      overlayButtons.forEach((b, i) => {
        b.hidden = !has[i];
        b.setAttribute('aria-pressed', !!overlayOn[LAYERS[i].key]);
      });
      const shown = LAYERS.filter(active);
      ui.overlayLegend.hidden = !shown.length;
      ui.overlayLegend.innerHTML = shown.map(l => '<span>' + l.swatch + l.name + '</span>').join('');
      ui.treeOn.setAttribute('aria-pressed', treeState.on);
      ui.treeBad.setAttribute('aria-pressed', treeState.bad);
      ui.treeBad.hidden = !trees || !treeState.on;
      ui.treeLegend.hidden = !trees || !treeState.on;
      syncAreas();
      map.dim = !!trees && treeState.on || shown.length > 0 || AREAS.some(areaActive);
      map.redraw();
    }
    ui.treeOn.onclick = () => { treeState.on = !treeState.on; syncTrees(); };
    ui.treeBad.onclick = () => { treeState.bad = !treeState.bad; syncTrees(); };
    /* ---------- 共用控制 ---------- */
    ui.tabs.onclick = e => { const b = e.target.closest('button'); if (b && !b.disabled && current) current.onTab(b.dataset.v); };
    ui.legend.onclick = e => { const b = e.target.closest('button'); if (b && current) current.onLegend(b); };
    ui.filters.onclick = e => { const b = e.target.closest('button'); if (b && current) current.onFilter(b); };
    ui.infoBody.onclick = e => { const b = e.target.closest('button'); if (b && current && current.onInfoClick) current.onInfoClick(b); };
    $('info-close').onclick = () => { ctx.hideInfo(); if (current) current.clearSelection(); };
    $('zoom-in').onclick = () => { map.touched = true; map.zoom(1.6); };
    $('zoom-out').onclick = () => { map.touched = true; map.zoom(1 / 1.6); };
    $('zoom-all').onclick = () => { map.touched = false; map.whole(); };

    function showLoading(text, retry) {
      ui.load.hidden = false;
      ui.load.textContent = text;
      if (retry) {
        const b = document.createElement('button');
        b.type = 'button'; b.textContent = '重試'; b.onclick = retry;
        ui.load.append(b);
      }
    }

    /** 進入行政區頁：文字與控制列立即呈現，地圖資料載入後再畫 */
    function loadDistrict(view, d) {
      const mine = token;
      const stale = () => mine !== token;
      showLoading('地圖載入中…');
      Promise.all([CM.data.base(d.key), view.load()]).then(([base, data]) => {
        if (stale()) return;
        map.base = base;
        map.layer = view;
        view.ready(data);
        ui.load.hidden = true;
        map.redraw();
        loadOverlays();
        AREAS.forEach(layer => loadArea(layer.key));

        CM.data.veg(d.key).then(im => { if (!stale()) { map.veg = im; map.redraw(); } })
          .catch(e => console.warn('綠覆蓋底圖載入失敗', e));
        for (const [promise, apply, what] of view.extras()) {
          promise.then(v => { if (!stale()) { apply(v); map.redraw(); } })
            .catch(e => console.warn(what + '載入失敗', e));
        }
        CM.data.trees(d.key).then(t => {
          if (stale()) return;
          trees = t;
          syncTrees();
          view.treesReady();
        }).catch(e => console.warn('普查樹木載入失敗', e));
      }).catch(err => {
        if (stale()) return;
        console.warn(err);
        showLoading('地圖資料載入失敗。', () => route());
      });
    }

    function route() {
      token++;
      const r = parseHash();
      ctx.hideInfo();
      document.body.dataset.view = r.kind;
      ui.cityPage.hidden = r.kind !== 'city';
      ui.page.hidden = r.kind === 'city';
      updateNav(r);
      trees = null;
      loaded = {};
      areaData = {};
      areaState = {};
      current = null;
      ui.tip.hidden = true;

      if (r.kind === 'city') {
        district = null;
        map.layer = null;
        CM.city.render(index, $('city-table'), $('city-summary'));
        CM.method.render(index, $('city-method'));
        document.body.dataset.ready = 'city';
        return;
      }

      district = r.district;
      const view = current = views[r.kind];
      ui.title.innerHTML = view.title(district).map(t => '<span>' + CM.fmt.esc(t) + '</span>').join('');
      ui.subtitle.innerHTML = view.subtitle(district);
      ui.box.setAttribute('aria-label', view.mapLabel(district));
      map.recolor();           // 兩種檢視配色不同
      map.setDistrict(district);
      view.enter(district);
      CM.method.render(index, $('district-method'));
      syncTrees();
      loadDistrict(view, district);
      document.body.dataset.ready = r.key + '-' + r.kind;
    }

    ui.boot.hidden = true;
    if (index.dates && index.dates.updated) $('updated').textContent = '資料最後更新：' + index.dates.updated;
    addEventListener('hashchange', () => { route(); scrollTo(0, 0); });
    route();
    CM.debug = { map }; // 除錯與效能量測用
  }

  function boot() {
    ui.boot.textContent = '資料載入中…';
    CM.data.index().then(start).catch(err => {
      console.warn(err);
      ui.boot.textContent = '資料載入失敗。';
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = '重試'; b.onclick = boot;
      ui.boot.append(' ', b);
    });
  }
  boot();
})(globalThis.CM);
