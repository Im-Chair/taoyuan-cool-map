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
    sections: $('sections'), districtNav: $('district-nav'), viewNav: $('view-nav')
  };

  // 樹木開關是跨區、跨檢視保留的偏好
  const treeState = { on: false, bad: false };

  function start(index) {
    const map = CM.createMap(ui.box, $('cv'));
    let current = null;   // 目前的檢視控制器
    let district = null;
    let trees = null;
    let token = 0;        // 換頁後丟棄舊的非同步結果

    const ctx = {
      index, map, ui, treeState,
      trees: () => trees,
      showInfo(html) { ui.infoBody.innerHTML = html; ui.info.hidden = false; ui.info.scrollTop = 0; },
      hideInfo() { ui.info.hidden = true; ui.infoBody.innerHTML = ''; },
      scrollToMap() {
        ui.box.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
      }
    };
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

    /* ---------- 普查樹木開關 ---------- */
    function syncTrees() {
      ui.treeBar.hidden = !trees;
      ui.treeOn.setAttribute('aria-pressed', treeState.on);
      ui.treeBad.setAttribute('aria-pressed', treeState.bad);
      ui.treeBad.hidden = !treeState.on;
      ui.treeLegend.hidden = !trees || !treeState.on;
      map.dim = !!trees && treeState.on;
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
      current = null;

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
