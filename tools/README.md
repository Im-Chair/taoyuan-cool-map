# 資料流程

重算 `data/` 用的腳本。輸入資料、樹冠圖磚與中間產物都不在本 repo 裡，需依下面的說明自行準備。流程主體不連網（下載另由 `fetch/`、`chm/download.sh` 處理）。輸出欄位定義見 [`docs/data_spec.md`](../docs/data_spec.md)，方法與門檻見 [`docs/method.md`](../docs/method.md)。

## 資料放哪裡
設定檔 `build/config.json` 的相對路徑以 repo 根目錄為準，預設值是 repo 旁邊的資料夾（`../city/…` 等），可改成任何位置（含絕對路徑）：

```
<上層資料夾>/
  本 repo/
  city/         raw/、overture/、gov/、c_extract/、work/、site-data/
  c-site/       g10.bin、index.html
  itree-data/   tree_inventory_detailed.csv
  edutree-data/ taoyuan_school_trees.csv
  gov-tree-data/ protected-trees/、air-purify-zones/raw/
  tree-obs-data/ taoyuan_tree_observations.csv
  forest-data/  protection_forest、plantation、forest_type、forest_compartment 四個 .geojson
  ab-site/      兩張原地圖的網站資料
  ab-data/      calibration.json
  venv-chm/     Python 虛擬環境（numpy、rasterio）
```

## 需要的輸入資料

| 資料 | 取得方式 | 放置位置 |
|---|---|---|
| Overture Maps 2026-12-16.0 | `fetch/overture_azure.py <../city/raw/overture> <暫存夾>`（需 pyarrow；`fetch/overture_download.sh` 為使用官方 CLI 的另一種下載方式），再執行 `fetch/overture_convert.py ../city`（需 numpy、pyarrow、shapely；自我檢查段落會讀公廁 CSV，先完成政府資料下載） | `../city/overture/*.jsonl` |
| 政府開放資料（data.gov.tw 資料集 30794、177893、148726、156398） | 先把各資料集的 `https://data.gov.tw/api/v2/rest/dataset/<編號>` 回應存成暫存夾的 `api<編號>.json`，再依序執行 `fetch/gov_fetch.py ../city/raw/gov <暫存夾>`、`fetch/gov_inventory.py ../city/raw/gov`、`fetch/gov_clean.py ../city` | `../city/raw/gov/`、`../city/gov/` |
| Meta CHM v2 樹冠高度圖磚（4 個，約 1 GB） | `sh tools/chm/download.sh ..`（參數是含 `city/` 的上層資料夾） | `../city/raw/chm/` |
| 10 公尺像元資料 `g10.bin`（含綠覆、地表溫度分級等） | 桃園市都市林圖資套疊工具 | `../c-site/g10.bin` |
| 行政區、村里界與村里統計 | `python -I tools/extract_c.py ../c-site/index.html ../city/c_extract`（`index.html` 為上述工具的頁面） | `../city/c_extract/` |
| 樹木普查清冊 | 桃園市樹木普查資料庫 https://itree.oram.gov.tw （本 repo 不含擷取腳本） | `../itree-data/tree_inventory_detailed.csv` |
| 校園樹木清冊 `taoyuan_school_trees.csv` | 教育部校園樹木資訊平台 https://edutreemap.moe.edu.tw/trees/ （本 repo 不含資料與擷取腳本，需另外取得；平台未載明授權條款） | `../edutree-data/taoyuan_school_trees.csv` |
| 桃園市受保護樹木 | https://data.gov.tw/dataset/26129 （整理成含 `tree_id`、`species`、`district`、`height_m`、`dbh_m`、`girth_m`、`lon`、`lat` 的 UTF-8 CSV） | `../gov-tree-data/protected-trees/taoyuan_protected_trees.csv` |
| 桃園市空氣品質淨化區 | https://data.gov.tw/dataset/25970 （原始 cp950 CSV；檔名不同時改 `air_zones_csv`） | `../gov-tree-data/air-purify-zones/raw/` |
| 喬木觀察紀錄 `taoyuan_tree_observations.csv` | 國道植物生態調查資料 https://data.gov.tw/dataset/31289 與 https://www.gbif.org/ 的紀錄（CC BY-NC 4.0、CC0、CC BY 4.0；CC BY-NC 者不得作商業使用）整理而成（本 repo 不含資料與整理腳本）；欄位 `source`、`record_id`、`scientific_name`、`zh_name`、`lon`、`lat`、`date`、`license`、`note` | `../tree-obs-data/taoyuan_tree_observations.csv` |
| 森林面圖層（4 個 GeoJSON，WGS84） | 農業部林業及自然保育署 https://data.gov.tw/dataset/9928 、/173018 、/57873 、/172388 ，先依 13 區切分，每個圖徵帶 `district`（區代碼）與 `area_ha`（本 repo 不含切分腳本） | `../forest-data/` |
| 兩張原地圖（原市府 5 公里涼爽地圖、原中壢區公園地圖）與原點校準檔 | 本 repo 未收錄 | `../ab-site/`、`../ab-data/` |

`35_school_trees.py` 用到的欄位（UTF-8，一列一棵樹）：`tree_no`、`school_id`、`school_name`、`district`、`species_name`、`lon`、`lat`（WGS84）、`note`。

`30_trees.py` 用到的清冊欄位：`no`、`lon`、`lat`、`county`（行政區）、`road`、`locaType`、`growingType`、`speciesName`、`carbonFixation`、`source`。

缺兩張原地圖時，`60_method.py`、`90_verify.py`、`95_calibrate.py` 無法執行（前者負責在 `index.json` 寫入方法、來源與圖例文字）。

`fetch/osm_fetch.py`、`fetch/osm_merge.py` 是 OpenStreetMap（Overpass）的下載與整理腳本，主流程沒有讀它們的輸出。

## 執行順序

除步驟 25 與校準腳本外，只用 Python 標準函式庫（3.9 測過）。第一次重建時，需先跑完步驟 10、20，並執行 `95_calibrate.py` 產生 `work/canopy_calibration.json`，步驟 60 才能執行。

```
python -I tools/build/run_all.py                 # 全部步驟
python -I tools/build/run_all.py --from 50       # 只重跑分級與輸出
python -I tools/build/50_output.py 其他設定.json   # 單一步驟、換設定檔
python -I tools/site/sync_data.py                # 把 ../city/site-data 複製到 data/
```

全流程約 73 秒（不含下載）。

| 步驟 | 輸入 | 輸出 | 需要 numpy／rasterio |
|---|---|---|---|
| `10_parks.py` | green、water、公廁、涼適點、市府清單、g10.bin | `work/parks_<區>.json` | 否 |
| `20_roads.py` | roads、places、g10.bin、步驟 10（步道命名用） | `work/roads_<區>.jsonl` | 否 |
| `25_canopy.py` | 樹冠圖磚、步驟 10、20 | `work/canopy_road_<區>.csv`、`canopy_park_<區>.csv` | **是** |
| `30_trees.py` | 普查清冊、步驟 10、20 | `work/trees_<區>.json`、`tree_assign.json` | 否 |
| `35_school_trees.py` | 校園樹木 CSV、界線 | `site-data/d/<區>/school_trees.json`、`work/school_trees_assign.json` | 否 |
| `36_point_layers.py` | 受保護樹木 CSV、空氣品質淨化區 CSV、喬木觀察紀錄 CSV、界線 | `site-data/d/<區>/protected_trees.json`、`air_zones.json`、`tree_obs.json`、`work/point_layers.json` | 否 |
| `37_forest_layers.py` | 森林面圖層 GeoJSON、界線 | `site-data/d/<區>/protection_forest.json`、`plantation.json`、`forest_type.json`、`forest_compartment.json`、`work/forest_layers.json` | 否 |
| `40_base.py` | 界線、水域、鐵路、g10.bin、步驟 10 | `site-data/d/<區>/base.json`、`veg.png`、`cool.json` | 否 |
| `50_output.py` | 步驟 10–40 | `roads.json`、`parks.json`、`trees.json`、`index.json` | 否 |
| `60_method.py` | 輸出、兩張原地圖、`canopy_calibration.json`、`sources.json` | 在 `index.json` 補 `method`、`sources`、`labels` | 否 |
| `90_verify.py` | 全部輸出、兩張原地圖 | 只印結果；有錯時結束碼 1 | 否 |

`run_all.py` 用設定檔的 `venv_python` 執行步驟 25（Linux／macOS 請改成 `../venv-chm/bin/python`）。找不到時會沿用既有的 `canopy_*.csv`；若道路或公園規則改過、id 對不上，步驟 50 會停下。

其他檔案：`build/common.py` 是共用函式，`build/canopy.py` 讀樹冠圖磚，`build/compare.py` 與原地圖比對；`metrics.py` 是像元指標與分級規則，`g10.py` 讀 `g10.bin`。`build/95_calibrate.py`（需要 numpy、rasterio，不在 `run_all.py` 內）重算樹蔭來源與門檻的校準。`chm/analyze.py`、`extra.py`、`fetch.py` 是選定樹蔭資料時的試算腳本（需要 numpy、rasterio），不屬於主流程。

## 設定檔 `build/config.json`
門檻、採用欄位、緩衝、別名、著色建議都在這裡。`road.thresholds` 的鍵名沿用 `metrics.py`（`tree_10`、`tree_15`、`tree_30` 是樹蔭的三個門檻，公園的值與鍵名不同）。
- `heat.mean`／`hot_min`：目前固定為市府 5 公里範圍基準 4.491／5.014；填 `null` 改由全市道路自動定出。
- `priority.top_share`：全市「需要涼」路段中，依長度取密度最高的比例。

## 換樹蔭來源
目前用 1 公尺樹冠高度：道路 `c5_10`（5 m 以上、兩側 10 m），公園 `c5_land`（5 m 以上、分母扣水面）。改用同一批 CSV 的其他欄位只需改 `shade_field`。要接新的資料：

1. 由中間表取幾何與 id 計算新樹蔭。道路 `roads_<區>.jsonl` 每行一段：`id`、`g`（TWD97 折線）；公園 `parks_<區>.json`：`id`、`rings`。
2. 各寫一個 CSV（UTF-8），第一欄 `id`，其餘欄位為數值，空白表示缺值。例：`id,new`。
3. 設定檔：`extra.road`、`extra.park` 填 CSV 路徑；`road.shade_field`、`park.shade_field` 改成新欄位名；改 `thresholds`（道路 `tree_10`、`tree_15`、`tree_30`；公園 `tree_15`、`tree_30`）。
4. `run_all.py --from 50`（`60_method.py` 的說明文字只適用樹冠高度欄位，換別的資料要一併改）。

## 中間表欄位
道路：`id`（Overture id#段序）、`n` 名稱、`c` 類別、`L` 長度、`m` 中點、`g` 折線、`poi` 店家機構數，其餘為 `metrics.line_metrics` 的回傳（像元數改名 `px`）。
公園：`id`、`n`、`c`、`k` 區、`area`、`rings`、`pt` 代表點、`parts` 合併塊數、`water` 水面%、`wc`、`wca`、`outc`、`din`、`dwd`、`play`、`court`、`info`，其餘為 `polygon_metrics` 的回傳。
