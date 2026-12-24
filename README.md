# 桃園涼爽地圖

以互動地圖呈現桃園市 13 個行政區的道路與公園哪裡有樹蔭、哪裡缺樹蔭，並搭配地表溫度分級、涼適點、普查樹木、校園樹木、受保護樹木、空氣品質淨化區與喬木觀察紀錄。純靜態網頁，在瀏覽器裡就能看。

- 線上網址：https://im-chair.github.io/taoyuan-cool-map/
- 姊妹網站「桃園市都市林圖資套疊工具」：https://im-chair.github.io/taoyuan-urban-forest-map/

## 怎麼用

- **全市比較頁**：13 區的比較表，點欄位名稱排序，點區名看該區地圖。
- **行政區分頁**：13 區各一頁，可切換「道路」與「公園」兩種檢視。
- **道路檢視的四個圖層**：涼熱綜合、樹蔭比例、行道樹密度、地表溫度。「涼熱綜合」可點圖例隱藏或顯示各分類；點路段或涼適點看細節。
- **普查樹木疊圖**：道路與公園檢視都能疊上普查樹木。
- **校園樹木疊圖**：道路與公園檢視都能疊上校園樹木（黃色圓環），滑鼠移到或點樹可看校名、樹種與備註。只供參考，不影響分類與樹蔭比例。
- **受保護樹木與空氣品質淨化區疊圖**：受保護樹木是青綠色星形，淨化區是藍色六角形路標；點符號看細節。同樣只供參考。
- **喬木觀察紀錄疊圖**：倒三角（淺色模式深棕、深色模式米膚色），一個座標一個標記；是某時某地有人記錄到這種樹，不是單株普查。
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
| 校園樹木 | 63,123 株（264 所學校有樹木點位） |
| 受保護樹木 | 595 株 |
| 空氣品質淨化區 | 158 處（含準淨化區） |
| 喬木觀察紀錄 | 7,409 筆、6,215 個點（清冊 7,876 筆，另 467 筆落在市界外未上圖） |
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
- 校園樹木取自教育部平台的地圖點位，沒有樹高與胸徑；龍華科技大學在平台統計有 3,695 株，地圖上只有 62 株；另有約 360 株的位置離所屬學校超過 1 公里，可能是校外基地或座標登錄有誤。各區的學校數以樹木點位落在該區為準，跨區的學校會在兩區各算一次。
- 受保護樹木的座標基準來源未註明，本圖視為 WGS84；空氣品質淨化區的核定面積單位來源未明示，照原值顯示。
- 喬木觀察紀錄是觀察紀錄，不是單株普查，沒有紀錄不代表沒有樹；是否為喬木含人工判斷；高速公路局的調查是 2009–2018 年的。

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
| [校園樹木](https://edutreemap.moe.edu.tw/trees/) | 教育部校園樹木資訊平台 | 2026-12-24 取得 | 授權條款未載明 | 桃園市 273 校中 264 校有樹木點位，共 63,123 株。平台未載明授權條款，可否對外引用待向教育部確認。 |
| [桃園市受保護樹木](https://data.gov.tw/dataset/26129) | 桃園市政府農業局 | 2026-12-24 取得 | 政府資料開放授權條款第1版 | 桃園市受保護樹木資料，共 595 株。座標基準來源未註明，視為 WGS84。 |
| [桃園市空氣品質淨化區](https://data.gov.tw/dataset/25970) | 桃園市政府環境保護局 | 2026-12-24 取得 | 政府資料開放授權條款第1版 | 共 158 處。核定面積單位來源未明示，照原值顯示。 |
| [喬木觀察紀錄](https://data.gov.tw/dataset/31289)（另見 [GBIF](https://www.gbif.org/)） | 交通部高速公路局、GBIF | 2026-12-24 取得 | 政府資料開放授權條款第1版；CC BY-NC 4.0、CC0、CC BY 4.0 | 國道植物生態調查資料 1,162 筆，GBIF 植物出現紀錄 6,714 筆（CC BY-NC 4.0 6,053 筆、CC0 340 筆、CC BY 4.0 321 筆；主要來自 iNaturalist Research-grade Observations）。只挑出喬木，含人工判斷。標示 CC BY-NC 的紀錄不得作商業使用；每筆 GBIF 紀錄附原始連結。 |
| [行政區與村里界](https://im-chair.github.io/taoyuan-urban-forest-map/) | 內政部國土測繪中心（經桃園市都市林圖資套疊工具） | 115 年 8 月版（529 里） | 未註明 | 內政部國土測繪中心村里界 115 年 8 月版 |

道路、公園、水域等取自 Overture Maps／OpenStreetMap 的衍生資料，依 Open Database License（ODbL）提供。

地表溫度分級圖層的來源註記為：「機關提供之熱點分級圖，圖資來源及可否對外引用待向機關確認」。

本 repo 的 `data/d/*/tree_obs.json` 含 CC BY-NC 4.0 授權的紀錄，再利用時不得作商業使用，並須標示來源。

## 喬木觀察紀錄的資料集

GBIF 紀錄來自下列資料集，網頁上每一筆 GBIF 紀錄另附原始紀錄連結：
- [iNaturalist Research-grade Observations](https://www.gbif.org/dataset/50c9509d-22c7-4a22-a47d-8c48425ef4a7)
- [Alien plant presence dataset from the point-radius plot surveys in 2010-2015 in Taiwan](https://www.gbif.org/dataset/e1f3be55-9f45-474c-8374-502b236e0ad0)
- [台灣中油_生態地圖APP成果 The result of the ecological map APP from CPC Corporation Taiwan](https://www.gbif.org/dataset/c507b38c-4650-4db0-931d-43363f273578)
- [Pl@ntNet automatically identified occurrences](https://www.gbif.org/dataset/14d5676a-2c54-4f94-9023-1e8dcd822aa0)
- [Pl@ntNet observations](https://www.gbif.org/dataset/7a3679ef-5582-4aaa-81f0-8c2545cafc81)
- [A global database for the distributions of crop wild relatives](https://www.gbif.org/dataset/07044577-bd82-4089-9f3a-f4a9d2170b2e)

## 已蒐集但沒有座標、未上圖的資料

- 僑務委員會「愛臺十二建設-綠色造林」植栽統計（https://data.gov.tw/dataset/7029），桃園相關 6 列。
- 僑務委員會「海外僑胞百校植樹愛臺灣計畫」植栽統計（https://data.gov.tw/dataset/7030），含「桃園」的 11 列。

兩者皆為政府資料開放授權條款第1版；植樹年份來源未註明。

## 這次沒能取得的資料

- 農業部全臺保安林分布概略圖（dataset 9928）、第四次森林資源調查林型分布圖（57873）、國有林事業區林班地籍圖（172388）、國有林造林地籍圖（173018）：2026-12-24 主機 data.moa.gov.tw 拒絕連線。
- 交通部公路局省道常見樹種（108268）：主機回 502。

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
