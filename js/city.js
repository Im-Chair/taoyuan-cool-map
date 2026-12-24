// 全市頁：13 區比較表（可依欄位排序）
(function (CM) {
  'use strict';
  const { esc, has, int, dist, pct } = CM.fmt;

  const kmNumber = m => m >= 10000 ? int(m / 1000) : (m / 1000).toFixed(1);
  const sum = (a, b) => (a || 0) + (b || 0);

  // [欄名, 取值, 顯示]
  const COLUMNS = [
    ['可步行道路（公里）', s => s.road_m, kmNumber],
    ['需要涼', s => s.cat_pct && s.cat_pct[4], pct],
    ['走得涼', s => s.cat_pct && s.cat_pct[1], pct],
    ['優先降溫（公里）', s => s.pri_m, kmNumber],
    ['有名稱公園（座）', s => s.parks_named, int],
    ['住宅街道到最近公園（中位數）', s => s.d_any, dist],
    ['普查樹木（株）', s => s.trees, int],
    ['校園樹木（株）', s => s.school_trees, int],
    ['受保護樹木（株）', s => s.protected_trees, int],
    ['涼適點（處）', s => sum(s.cool_in, s.cool_out), int]
  ];

  let sortColumn = -1, ascending = false; // -1：依分頁原順序

  function render(index, table, summary) {
    summary.textContent = CM.text.citySummary(index.city);
    const max = COLUMNS.map(([, get]) => Math.max(0, ...index.districts.map(d => get(d.sum) || 0)));
    const rows = [...index.districts];
    if (sortColumn === 0) rows.sort((a, b) => (ascending ? 1 : -1) * a.name.localeCompare(b.name, 'zh-Hant'));
    else if (sortColumn > 0) {
      const get = COLUMNS[sortColumn - 1][1];
      rows.sort((a, b) => {
        const x = get(a.sum), y = get(b.sum);
        if (!has(x) || !has(y)) return has(x) ? -1 : has(y) ? 1 : 0; // 缺值永遠排最後
        return (ascending ? 1 : -1) * (x - y);
      });
    }
    const aria = i => sortColumn === i ? ' aria-sort="' + (ascending ? 'ascending' : 'descending') + '"' : '';
    const head = ['行政區', ...COLUMNS.map(c => c[0])].map((name, i) =>
      '<th scope="col"' + aria(i) + '><button type="button" data-col="' + i + '">' + name + (sortColumn === i ? (ascending ? ' ▲' : ' ▼') : '') + '</button></th>').join('');
    const body = rows.map(d => '<tr><th scope="row" style="padding:8px 10px"><a href="#' + d.key + '">' + esc(d.name) + '</a></th>' +
      COLUMNS.map(([, get, show], i) => {
        const v = get(d.sum);
        if (!has(v)) return '<td>—</td>';
        return '<td>' + show(v) + '<span class="bar" style="width:' + (max[i] ? v / max[i] * 100 : 0).toFixed(1) + '%"></span></td>';
      }).join('') + '</tr>').join('');
    table.innerHTML = '<thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody>';
    table.onclick = e => {
      const b = e.target.closest('button[data-col]');
      if (!b) return;
      const i = +b.dataset.col;
      ascending = sortColumn === i ? !ascending : i === 0;
      sortColumn = i;
      render(index, table, summary);
    };
  }

  CM.city = { render };
})(globalThis.CM = globalThis.CM || {});
