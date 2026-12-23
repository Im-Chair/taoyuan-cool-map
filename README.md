# 桃園涼爽地圖

以互動地圖呈現桃園市 13 個行政區的道路與公園哪裡有樹蔭、哪裡缺樹蔭，並搭配地表溫度分級、涼適點與普查樹木。純靜態網頁，在瀏覽器裡就能看。

- 線上網址：https://im-chair.github.io/taoyuan-cool-map/
- 姊妹網站「桃園市都市林圖資套疊工具」：https://im-chair.github.io/taoyuan-urban-forest-map/

## 怎麼用

- **全市比較頁**：13 區的比較表，點欄位名稱排序，點區名看該區地圖。
- **行政區分頁**：13 區各一頁，可切換「道路」與「公園」兩種檢視。
- **道路檢視的四個圖層**：涼熱綜合、樹蔭比例、行道樹密度、地表溫度。「涼熱綜合」可點圖例隱藏或顯示各分類；點路段或涼適點看細節。
- **普查樹木疊圖**：道路與公園檢視都能疊上普查樹木。
- **網址**：`#city` 是全市比較頁，`#zhongli` 是中壢區道路，`#zhongli-parks` 是中壢區公園（其他區換成各自的代號）。沒有指定時開桃園區。

## 分級怎麼定

樹蔭＝樹高 5 公尺以上的樹冠占比。道路量中心線兩側 10 公尺，公園量範圍內的陸地（扣除水面）。綠覆＝ESA WorldCover 2021 的樹木、灌叢、草地、農地占比。道路量兩側 20 公尺。

### 道路（五類，另有優先降溫與無分級）

| 分類 | 定義 |
|---|---|
| 走得涼 | 樹冠覆蓋路廊（中心線兩側 10 公尺）30% 以上，且地表溫度不高於市府周邊道路平均。 |
| 有些樹蔭 | 樹冠覆蓋路廊 15% 以上，但沒達到「走得涼」。 |
| 旁邊有綠 | 樹冠不到 15%，但道路兩側 20 公尺內綠覆 35% 以上（含農地）。 |
| 一般 | 不屬於其他各級的路段。 |
| 需要涼 | 樹冠不到 10%、綠覆不到 10%，且地表溫度達到市府周邊道路最熱的三分之一。 |
| 優先降溫 | 「需要涼」的路段中，沿街店家與機構密度排全市前 25%。 |
| 無分級 | 沒有地表溫度資料，無法綜合判斷。 |

### 公園（四級）

| 分級 | 定義 |
|---|---|
| 樹蔭多 | 樹冠覆蓋陸地面積 35% 以上。 |
| 有些樹蔭 | 樹冠覆蓋 16% 到 35%。 |
| 有綠、樹蔭少 | 樹冠不到 16%，但綠覆 15% 以上。 |
| 缺蔭也缺綠 | 樹冠不到 16%，綠覆也不到 15%。 |
| 無分級 | 幾乎都是水面或缺資料，無法判斷。 |

熱度是地表溫度分級（0 到 6 級，2016 至 2025 年平均）的平均值，**全市都以市府 5 公里範圍的道路為共用基準**（平均 4.491；最熱三分之一的下限 5.014）。它不是氣溫，也不是度數。復興區沒有地表溫度資料。

分級門檻是本圖自訂，不是官方標準。

## 規模

| 項目 | 全市 |
|---|---|
| 可步行道路 | 約 8,402 公里 |
| 路段 | 94,858 段 |
| 公園與綠地 | 812 座（有名稱 645 座） |
| 有名稱公園各級座數 | 樹蔭多 189、有些樹蔭 164、有綠、樹蔭少 199、缺蔭也缺綠 93 |
| 普查樹木 | 170,630 株 |
| 涼適點 | 1,385 處（室內 1,269、戶外 116） |

## 已知限制

- 樹冠高度是衛星影像推估，不是最新狀況，新種、移除或修剪過的樹可能沒有反映。
- 樹冠資料中的 0 同時代表沒有樹與沒有資料，樹蔭可能低估。
- 「有些樹蔭」是最不穩定的一級，本圖歸進來的路段只有約三分之一在原圖也是這一級。
- 地表溫度分級是全市相對排名，不是氣溫；圖資來源及可否對外引用待向機關確認。
- 復興區沒有地表溫度資料，道路不分級，只顯示樹蔭與綠覆。
- 綠覆把農地算進來，農業區的「旁邊有綠」多半是農田。
- 公園範圍來自開放地圖，不是市府清冊，可能漏掉小公園；森林遊樂區與保護區沒有列入。
- 到公園的距離是直線，不含外縣市的公園。
- 分隔車道的道路兩個方向各算一次長度。
- 普查樹木只含養護工程處列管的樹，沒有樹點不代表沒有樹。
- 分級門檻是本圖自訂，不是官方標準；只在市府周邊與中壢和原圖核對過。

## 資料來源與授權標示

| 名稱 | 提供者 | 版本或日期 | 授權 | 標示文字 |
|---|---|---|---|---|
| [Overture Maps（道路、公園範圍、水域、軌道、店家機構、車站）](https://docs.overturemaps.org/attribution/) | Overture Maps Foundation | 2026-12-16.0 | 道路、公園、水域、軌道為 ODbL；店家機構為 CDLA Permissive 2.0、Apache 2.0、CC0 1.0（依來源） | © OpenStreetMap contributors, Overture Maps Foundation. Available under the Open Database License. Data from TomTom. Places: Data from Meta, Microsoft, PinMeTo, Krick, RenderSEO, DAC, BrightQuery, Birdeye, Uberall, OpenTravel Alliance; Foursquare (Copyright 2024 Foursquare Labs, Inc. All rights reserved.); AllThePlaces. |
| [Meta Canopy Height Maps v2（樹冠高度，約 1 公尺）](https://data.source.coop/tge-labs/meta-chm-v2/) | Meta（Data for Good）與 World Resources Institute | v2；2026-12-23 下載 | CC BY 4.0 | Meta（Data for Good）與 World Resources Institute；鏡像由 Taylor Geospatial Engine Labs 提供 |
| [ESA WorldCover 2021（10 公尺土地覆蓋，計算綠覆）](https://esa-worldcover.org/) | European Space Agency | 2021 | CC BY 4.0 | © ESA WorldCover project 2021／Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium |
| [10 公尺地表溫度分級（0–6 級，2016–2025 年平均）](https://im-chair.github.io/taoyuan-urban-forest-map/) | 桃園市都市林圖資套疊工具（機關提供之熱點分級圖） | 2016–2025 年平均；工具資料日期 2026-12-10 | 未註明 | 機關提供之熱點分級圖，圖資來源及可否對外引用待向機關確認 |
| [Cool map 涼適點點位](https://data.gov.tw/dataset/177893) | 環境部氣候變遷署 | 2026-12-23 更新、同日下載 | 政府資料開放授權條款-第1版 | 環境部氣候變遷署「Cool map涼適點點位」 |
| [全國公廁建檔資料](https://data.gov.tw/dataset/30794) | 環境部環境管理署 | 2026-12-23 更新、同日下載 | 政府資料開放授權條款-第1版 | 環境部環境管理署「全國公廁建檔資料」 |
| [桃園市公園（埤塘公園、特色遊戲場）](https://data.gov.tw/dataset/148726) | 桃園市政府工務局 | 2026-12-20 更新、2026-12-23 下載 | 政府資料開放授權條款-第1版 | 桃園市政府工務局「桃園市公園」 |
| [桃園市公園（寵物公園）](https://data.gov.tw/dataset/156398) | 桃園市政府工務局 | 2026-12-20 更新、2026-12-23 下載 | 政府資料開放授權條款-第1版 | 桃園市政府工務局「桃園市公園(特遊種)」 |
| [桃園市樹木普查資料庫](https://itree.oram.gov.tw) | 桃園市政府養護工程處 | 2026-12-23 擷取，170,640 株 | 依該網站「政府網站資料開放宣告」 | 桃園市政府養護工程處「桃園市樹木普查資料庫」 |
| [行政區與村里界](https://im-chair.github.io/taoyuan-urban-forest-map/) | 內政部國土測繪中心（經桃園市都市林圖資套疊工具） | 115 年 8 月版（529 里） | 未註明 | 內政部國土測繪中心村里界 115 年 8 月版 |

道路、公園、水域等取自 Overture Maps／OpenStreetMap 的衍生資料，依 Open Database License（ODbL）提供。

地表溫度分級圖層的來源註記為：「機關提供之熱點分級圖，圖資來源及可否對外引用待向機關確認」。

## 本機預覽

在本資料夾執行：

```
python -m http.server
```

再用瀏覽器開 http://localhost:8000/ 。直接雙擊 `index.html` 無法載入資料。

## 資料夾結構

```
index.html、style.css、js/   網頁
data/                        網頁讀取的資料（index.json 與 13 區各自的檔案）
docs/                        方法、資料規格、門檻
tools/                       重算資料用的腳本
```

重建資料請看 [tools/README.md](tools/README.md)（輸入資料不在本 repo，需另行取得）；方法見 [docs/method.md](docs/method.md)，資料格式見 [docs/data_spec.md](docs/data_spec.md)。
