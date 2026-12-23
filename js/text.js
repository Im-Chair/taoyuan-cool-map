// 由資料產生的標題、定義與說明句（不依賴 DOM，node 也可載入檢查）
(function (CM) {
  'use strict';
  const { has, int, dist, km, pct } = CM.fmt;

  /* ---------- 大標題：回傳 [分句, 分句?]，每句一個 <span> 方便換行 ---------- */

  function roadTitle(d) {
    const s = d.sum, n = d.name;
    if (d.noHeat || !s.cat_pct) return [n + '的道路兩側，', '樹蔭平均 ' + pct(s.shade)];
    const c = s.cat_pct, cool = c[1], green = c[3], need = c[4];
    if (need >= 50) return [n + '超過一半的路需要涼'];
    if (need >= 35) return [n + '有 ' + pct(need) + ' 的路需要涼'];
    if (need >= 20) return [n + '有 ' + pct(need) + ' 的路需要涼，', '走得涼的占 ' + pct(cool)];
    // 需要涼很少只代表比基準範圍涼，不代表有樹蔭，所以改講走得涼或樹蔭
    if (Math.round(cool) >= 20 && cool > need) return [n + '有 ' + pct(cool) + ' 的路走得涼，', '需要涼的只有 ' + pct(need)];
    if (green >= 30) return [n + '道路樹蔭平均只有 ' + pct(s.shade) + '，', pct(green) + ' 的路是旁邊有綠、樹蔭少'];
    if (s.shade < 15) return [n + '道路兩側的樹蔭，', '平均只有 ' + pct(s.shade)];
    return [n + '需要涼的路只占 ' + pct(need)];
  }

  function parkTitle(d) {
    const s = d.sum, n = d.name, a = s.d_any, b = s.d_shade;
    if (!has(a)) return [n + '的公園與綠地'];
    if (!has(b)) return [n + '最近的公園約 ' + dist(a) + '，', '附近找不到樹蔭多的公園'];
    if (Math.abs(b - a) <= Math.max(50, a * 0.1)) return [n + '最近的公園和濃蔭公園，', '距離都約 ' + dist(a)];
    if (a >= 1000) return [n + '連最近的公園也要 ' + dist(a) + '，', '濃蔭公園要 ' + dist(b)];
    if (b >= a * 2) return [n + '最近的公園約 ' + dist(a) + '，', '最近的濃蔭公園要 ' + dist(b)];
    return [n + '最近的公園約 ' + dist(a) + '，', '濃蔭公園約 ' + dist(b)];
  }

  /* ---------- 副標（含少量 <strong>） ---------- */

  function roadSubtitle(d) {
    const s = d.sum, total = d.name + '約 ' + km(s.road_m) + '可步行道路。';
    if (d.noHeat || !s.cat_pct) {
      return total + '本區沒有地表溫度資料，所以不分涼熱等級，地圖只看樹蔭與行道樹。';
    }
    const pri = s.pri_m >= 50 ? '其中 ' + km(s.pri_m) + '最該先降溫。' : '';
    const caveat = s.cat_pct[4] < 20 ? '需要涼的路少，只代表地表比市府周邊涼，不代表樹蔭夠。' : '';
    const red = s.pri_m >= 50 ? '<strong>紅色</strong>是最該先降溫的路段，' : '';
    return total + pri + red + '<strong>藍色</strong>是現在就走得涼的路。' + caveat;
  }

  function parkSubtitle(d) {
    const s = d.sum;
    return '距離是從住宅街道量到公園邊界的直線距離（中位數）。圖上有 ' + int(s.parks_named) +
      ' 座有名稱的公園與綠地，<strong>深綠</strong>是樹蔭多的，<strong>橘紅</strong>是缺樹蔭也缺綠的。';
  }

  function walkHeadline(s) {
    if (!has(s.in500_any) || !has(s.in500_shade)) return '走得到的公園';
    if (s.in500_any < 40) return '多數住宅街道走不到公園';
    if (s.in500_shade < s.in500_any * 0.6) return '公園夠近，濃蔭不夠近';
    return '走得到公園的街道，多半也走得到濃蔭';
  }

  function citySummary(c) {
    const p = c.cat_pct || [];
    return '全市約 ' + km(c.road_m) + '可步行道路中，需要涼占 ' + pct(p[4]) + '、走得涼占 ' + pct(p[1]) +
      '，優先降溫路段約 ' + km(c.pri_m) + '。有名稱的公園與綠地 ' + int(c.parks_named) +
      ' 座；住宅街道到最近一座的直線距離中位數約 ' + dist(c.d_any) + '，到樹蔭多的公園約 ' + dist(c.d_shade) +
      '。普查樹木 ' + int(c.trees) + ' 株，涼適點 ' + int((c.cool_in || 0) + (c.cool_out || 0)) + ' 處。';
  }

  /* ---------- 等級名稱與定義：index.labels 優先，缺少時用資料規格的定義 ---------- */

  const warned = new Set();
  function warn(key) {
    if (warned.has(key)) return;
    warned.add(key);
    console.warn('index.json 缺少 ' + key + '，改用預設值');
  }

  const at = (name, def) => ({ name, def });

  /** 道路熱度差是跟誰比（rules.heat.basis） */
  function heatBase(index) {
    const basis = (index.rules && index.rules.heat && index.rules.heat.basis) || '';
    return /市府/.test(basis) ? '市府周邊道路平均' : '全市道路平均';
  }

  /** index.method.<key>.text，沒有就回傳 '' */
  const methodText = (index, key) => (index.method && index.method[key] && index.method[key].text) || '';

  /** 道路分類：鍵 0–4 與 'pri'（優先降溫） */
  function roadLabels(index) {
    const rules = index.rules || {};
    const t = (rules.road && rules.road.thresholds) || {};
    if (!rules.road || !rules.road.thresholds) warn('rules.road.thresholds');
    const v = k => has(t[k]) ? t[k] + '%' : '門檻';
    const share = rules.priority && rules.priority.top_share;
    const out = {
      0: at('一般', '不符合下列任何一類。'),
      1: at('走得涼', '樹蔭 ' + v('tree_30') + ' 以上，而且熱度分級不高於' + heatBase(index) + '。'),
      2: at('有些樹蔭', '樹蔭 ' + v('tree_15') + ' 以上，但沒有達到「走得涼」。'),
      3: at('旁邊有綠', '綠覆蓋 ' + v('green_40') + ' 以上，但樹蔭不到 ' + v('tree_15') + '。'),
      4: at('需要涼', '樹蔭不到 ' + v('tree_10') + '、綠覆蓋不到 ' + v('green_20') + '，而且熱度屬於最熱的一群。'),
      pri: at('優先降溫', '需要涼的路段中，沿街店家與機構密度排在前 ' + (has(share) ? Math.round(share * 100) + '%' : '段') + '。這是相對排名，不是官方標準。')
    };
    const given = index.labels && index.labels.road;
    if (given) {
      for (const k of Object.keys(out)) {
        const g = k === 'pri' ? (given.pri || given.priority || given['5']) : given[k];
        if (g) out[k] = at(g.name || out[k].name, g.def || out[k].def);
      }
    } else warn('labels.road');
    return out;
  }

  /** 公園分級：鍵 1–4 與 'none'（無法判斷） */
  function parkLabels(index) {
    const t = (index.rules && index.rules.park && index.rules.park.thresholds) || {};
    if (!index.rules || !index.rules.park || !index.rules.park.thresholds) warn('rules.park.thresholds');
    const v = k => has(t[k]) ? t[k] + '%' : '門檻';
    const out = {
      1: at('樹蔭多', '樹蔭 ' + v('tree_30') + ' 以上。'),
      2: at('有些樹蔭', '樹蔭 ' + v('tree_15') + ' 以上、不到 ' + v('tree_30') + '。'),
      3: at('有綠、樹蔭少', '樹蔭不到 ' + v('tree_15') + '，但綠覆蓋 ' + v('green_50') + ' 以上。'),
      4: at('缺蔭也缺綠', '樹蔭不到 ' + v('tree_15') + '，綠覆蓋也不到 ' + v('green_50') + '。'),
      none: at('無法判斷', '資料不足，無法分級。')
    };
    const given = index.labels && index.labels.park;
    if (given) {
      for (const k of Object.keys(out)) {
        const g = given[k] || (k === 'none' ? given['null'] : null);
        if (g) out[k] = at(g.name || out[k].name, g.def || out[k].def);
      }
    } else warn('labels.park');
    return out;
  }

  /** 「樹蔭」欄位實際代表什麼 */
  function shadeMeaning(index) {
    if (methodText(index, 'shade')) return methodText(index, 'shade');
    const field = index.rules && index.rules.road && index.rules.road.shade_field;
    return field === 'tree'
      ? '樹蔭指衛星分類中樹木覆蓋的面積占比，不是樹冠遮蔽的實測比例。'
      : '樹蔭指樹冠覆蓋的面積占比。';
  }

  CM.text = {
    roadTitle, parkTitle, roadSubtitle, parkSubtitle, walkHeadline, citySummary,
    roadLabels, parkLabels, shadeMeaning, heatBase, methodText, warn
  };
})(globalThis.CM = globalThis.CM || {});
