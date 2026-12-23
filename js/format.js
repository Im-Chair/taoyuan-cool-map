// 數字與文字格式化（不依賴 DOM）
(function (CM) {
  'use strict';

  const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
  const has = v => v !== null && v !== undefined;
  const int = n => Math.round(n).toLocaleString('en-US');

  /** 距離或長度：未滿 1 公里取 10 公尺，超過取 0.1 公里 */
  function dist(m) {
    if (!has(m)) return '—';
    if (m < 995) return Math.round(m / 10) * 10 + ' 公尺';
    return (m / 1000).toFixed(1).replace(/\.0$/, '') + ' 公里';
  }

  /** 道路總長：以公里表示 */
  function km(m) {
    if (!has(m)) return '—';
    const k = m / 1000;
    return (k >= 10 ? int(k) : k.toFixed(1)) + ' 公里';
  }

  function area(m2) {
    if (m2 >= 1000) return (m2 / 1e4).toFixed(m2 >= 1e5 ? 0 : 1) + ' 公頃';
    return Math.round(m2 / 10) * 10 + ' 平方公尺';
  }

  const pct = v => !has(v) ? '—' : v > 0 && v < .5 ? '不到 1%' : Math.round(v) + '%';

  /** 熱度是分級差（不是溫度），base 是比較基準 */
  function heat(d, base) {
    if (!has(d)) return '無地表溫度資料';
    if (Math.abs(d) < 0.05) return '熱度與' + base + '相同';
    return '熱度分級比' + base + (d > 0 ? '高 ' : '低 ') + Math.abs(d).toFixed(1) + ' 級';
  }

  CM.fmt = { esc, has, int, dist, km, area, pct, heat };
})(globalThis.CM = globalThis.CM || {});
