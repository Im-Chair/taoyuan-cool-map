// 「資料與方法」：index.sources 與 index.method，一般化呈現
(function (CM) {
  'use strict';
  const { esc, has } = CM.fmt;

  // 常見鍵的中文名；不認得的鍵照原樣顯示
  const TITLES = {
    shade: '樹蔭', green: '綠覆', heat: '熱度', priority: '優先降溫', thresholds: '門檻',
    parks: '公園', parks_rule: '公園範圍規則', match: '與原圖的吻合', agreement: '與原圖的吻合',
    limits: '已知限制', overlays: '點位疊圖', forest: '森林圖層', limitations: '已知限制', road: '道路', park: '公園', note: '說明',
    n: '比對數', acc: '吻合率（%）', kappa: 'kappa'
  };
  const title = k => esc(TITLES[k] || k);
  const PENDING = '<p class="hint">資料說明載入中或尚未提供</p>';
  const plain = v => v === null || typeof v !== 'object';

  /** 任意值 → HTML：陣列成清單，物件成鍵值對 */
  function value(v) {
    if (!has(v)) return '—';
    if (Array.isArray(v)) {
      if (v.every(x => typeof x === 'number')) return esc(v.join('、'));
      return '<ul>' + v.map(x => '<li>' + value(x) + '</li>').join('') + '</ul>';
    }
    if (typeof v !== 'object') return esc(v);
    const entries = Object.entries(v);
    // 有 text 欄位：文字直接顯示，其餘參數收合
    if (typeof v.text === 'string') {
      const rest = entries.filter(([k]) => k !== 'text');
      return esc(v.text) + (rest.length ? '<details><summary>參數</summary>' + pairs(rest) + '</details>' : '');
    }
    // 全是單一值的小物件排成一行
    if (entries.length > 1 && entries.every(([, x]) => typeof x === 'number')) {
      return entries.map(([k, x]) => title(k) + ' ' + esc(x)).join('，');
    }
    return pairs(entries);
  }

  const pairs = entries => '<dl>' + entries.map(([k, x]) =>
    '<dt>' + title(k) + '</dt><dd>' + (plain(x) ? (has(x) ? esc(x) : '—') : value(x)) + '</dd>').join('') + '</dl>';

  const safeUrl = u => /^https?:\/\//i.test(u || '') ? u : '';

  function source(s) {
    const url = safeUrl(s.url);
    const name = esc(s.name || '未命名資料');
    const parts = [s.provider, s.version_or_date, s.license].filter(Boolean).map(esc);
    return '<li><strong>' + (url ? '<a href="' + esc(url) + '">' + name + '</a>' : name) + '</strong>' +
      (parts.length ? '：' + parts.join('，') : '') + (s.attribution ? '<br>' + esc(s.attribution) : '') +
      (Array.isArray(s.links) ? '<ul>' + s.links.filter(l => safeUrl(l.url)).map(l => '<li><a href="' + esc(l.url) + '">' + esc(l.name) + '</a></li>').join('') + '</ul>' : '') + '</li>';
  }

  function html(index) {
    const sources = Array.isArray(index.sources) && index.sources.length ? '<ul>' + index.sources.map(source).join('') + '</ul>' : PENDING;
    const method = index.method && typeof index.method === 'object' ? value(index.method) : PENDING;
    return '<h2>資料與方法</h2><h3>資料來源</h3>' + sources + '<h3>方法與限制</h3>' + method;
  }

  CM.method = { render: (index, el) => { el.innerHTML = html(index); } };
})(globalThis.CM = globalThis.CM || {});
