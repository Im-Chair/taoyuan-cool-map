# -*- coding: utf-8 -*-
"""步驟 5b：在 index.json 補上 method（方法、門檻、吻合度、限制）、sources、labels。須接在 50_output.py 之後。"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import compare  # noqa: E402

cfg = load_config()
P, rc, pc, pr = cfg['paths'], cfg['road'], cfg['park'], cfg['priority']
_, _, org = load_districts(cfg)
IXP = P['site'] + '/index.json'
ix = jload(IXP)
with contextlib.redirect_stdout(io.StringIO()):
    m = compare.run(cfg, org, {k: tuple(jload(P['site'] + '/d/%s/%s.json' % (k, f)) for f in ('roads', 'parks')) for k in KEYS})
cal = jload(P['work'] + '/canopy_calibration.json')
s = re.match(r'c(\d+)_(\d+)$', rc['shade_field'])
q = re.match(r'c(\d+)_land$', pc['shade_field'])
if not s or not q:
    sys.exit('60_method.py 的文字只適用樹冠高度欄位（c<h>_<緩衝>、c<h>_land）')
h, b, hp = int(s.group(1)), int(s.group(2)), int(q.group(1))
t, tp, heat = rc['thresholds'], pc['thresholds'], ix['rules']['heat']
kr, kp = 'h%d_b%d' % (h, b), 'h%d' % hp


def g(v):
    return '%g' % v


TH_TEXT = (
    '道路：樹蔭 %s%% 以上、且地表溫度不高於市府周邊道路平均，算走得涼；其餘樹蔭 %s%% 以上算有些樹蔭；'
    '樹蔭不到 %s%% 但綠覆 %s%% 以上算旁邊有綠；樹蔭不到 %s%%、綠覆不到 %s%%，且地表溫度達到市府周邊道路最熱的三分之一，算需要涼；其他為一般。'
    '公園：樹蔭 %s%% 以上算樹蔭多，%s%% 以上、不到 %s%% 算有些樹蔭；樹蔭不到 %s%% 時，綠覆 %s%% 以上算有綠、樹蔭少，不到 %s%% 算缺蔭也缺綠。'
) % tuple(g(v) for v in (t['tree_30'], t['tree_15'], t['tree_15'], t['green_40'], t['tree_10'], t['green_20'],
                         tp['tree_30'], tp['tree_15'], tp['tree_30'], tp['tree_15'], tp['green_50'], tp['green_50']))
MATCH_TEXT = (
    '和原本的市府 5 公里圖比，同一路段分到同一類的占 %.1f%%（%s 段）；優先降溫有沒有標記，兩邊相同的占 %.1f%%（多數路段本來就沒有標記，所以偏高）。'
    '和原本的中壢公園圖比，公園分級相同的占 %.1f%%（%s 座，不計原圖標為近年大變動的公園）。'
    '樹蔭數值的排序相關（1 為完全一致）：道路 %.2f、公園 %.2f。'
) % (m['road']['acc'], format(m['road']['n'], ','), m['priority']['acc'], m['park']['acc'], format(m['park']['n'], ','),
     cal['road_sp'][kr][0], cal['park_sp'][kp][0])

ix['method'] = {
    'shade': {'text': '樹蔭＝樹高 %d 公尺以上的樹冠占比。道路量中心線兩側 %d 公尺，公園量範圍內的陸地（扣除水面）。' % (h, b),
              'road_height_m': h, 'road_buffer_m': b, 'park_height_m': hp, 'dataset': 'Meta Canopy Height Maps v2（約 1 公尺）'},
    'green': {'text': '綠覆＝ESA WorldCover 2021 的樹木、灌叢、草地、農地占比。道路量兩側 %d 公尺。' % rc['buffer_m']},
    'heat': {'text': '熱度＝地表溫度分級（0 到 6 級，2016 至 2025 年平均）的平均值，全市都和市府 5 公里範圍的道路比。它不是氣溫，也不是度數。',
             'mean': heat['mean'], 'hot_min': heat['hot_min'], 'basis': '原圖市府 5 公里範圍可步行道路，依長度加權'},
    'thresholds': {'text': TH_TEXT, 'road': t, 'park': tp},
    'priority': {'text': '優先降溫＝「需要涼」的路段中，沿街店家與機構密度在全市排前 %d%%（依長度）。' % round(100 * pr['top_share']),
                 'poi_buffer_m': pr['poi_buffer_m'], 'poi_min_confidence': pr['poi_min_confidence'], 'length_offset_m': pr['length_offset_m'],
                 'top_share': pr['top_share'], 'density_min': ix['rules']['priority']['density_min']},
    'parks': {'text': '公園取自 Overture Maps 的公園與有名稱的休憩用地，%d 平方公尺以上；同名且相距 %d 公尺內合併為一座。' % (pc['min_area_m2'], pc['merge_same_name_m'])},
    'match': {'text': MATCH_TEXT, 'road': m['road'], 'park': m['park'], 'priority': m['priority']},
    'limits': [
        '樹冠高度是衛星影像推估，不是最新狀況，新種、移除或修剪過的樹可能沒有反映。',
        '樹冠資料中的 0 同時代表沒有樹與沒有資料，樹蔭可能低估。',
        '「有些樹蔭」是最不穩定的一級，本圖歸進來的路段只有約三分之一在原圖也是這一級。',
        '地表溫度分級：機關提供之熱點分級圖，原始地表溫度資料由國立中央大學提供（Landsat 8／9 熱紅外影像，2016–2025年10年平均，原始解析度約30公尺；依第5、10、25、75、90、95百分位分成0–6級）；為相對排名，不是氣溫。授權條款未載明，對外引用前請先向提供單位確認。',
        '復興區沒有地表溫度資料，道路不分級，只顯示樹蔭與綠覆。',
        '綠覆把農地算進來，農業區的「旁邊有綠」多半是農田。',
        '公園範圍來自開放地圖，不是市府清冊，可能漏掉小公園；森林遊樂區與保護區沒有列入。',
        '到公園的距離是直線，不含外縣市的公園。',
        '分隔車道的道路兩個方向各算一次長度。',
        '普查樹木只含養護工程處列管的樹，沒有樹點不代表沒有樹。',
        '校園樹木取自教育部平台的地圖點位，沒有樹高與胸徑；龍華科技大學在平台統計有 3,695 株，地圖上只有 62 株；另有約 360 株的位置離所屬學校超過 1 公里，可能是校外基地或座標登錄有誤。各區的學校數以樹木點位落在該區為準，跨區的學校會在兩區各算一次。',
        '受保護樹木的座標基準來源未註明，本圖視為 WGS84；空氣品質淨化區的核定面積單位來源未明示，照原值顯示。',
        '喬木觀察紀錄是觀察紀錄，不是單株普查，沒有紀錄不代表沒有樹；是否為喬木含人工判斷；高速公路局（高公局）的紀錄是 2009–2010 年的調查，距今已久，只代表當時在該處記錄到該樹種，不代表現況；座標是樣線上的記錄點，不是單株位置；標示 CC BY-NC 的紀錄不得作商業使用。',
        '林型圖是全國尺度的調查，邊界經 25 公尺簡化，不適合宗地層級判讀。',
        '林班界由地籍宗地合併而成，不含宗地編號，不是官方林班圖；小於 1 公頃的碎片不顯示。森林圖層的面積是幾何簡化前的數字。',
        '分級門檻是本圖自訂，不是官方標準；只在市府周邊與中壢和原圖核對過。']}
ix['method']['overlays'] = {'text': '受保護樹木、空氣品質淨化區與喬木觀察紀錄是地圖上的點位疊圖，依座標分區，不參與道路與公園的分級與樹蔭計算。'}
C = ix['city']
ix['method']['forest'] = {'text': (
    '保安林、造林地、林型、林班是農業部林業及自然保育署的面圖層（data.gov.tw 資料集 9928、173018、57873、172388，%s 下載），依區分檔，只供地圖套疊參考，'
    '沒有納入涼爽路線與公園分級的計算。全市面積：保安林 %s 公頃、國有林造林地 %s 公頃、林型 %s 公頃、國有林事業區林班 %s 公頃。'
    '林型圖是全國尺度調查、邊界經 25 公尺簡化，不適合宗地層級判讀；林班界由地籍宗地合併而來、不含宗地編號；面積是幾何簡化前的數字。')
    % ((cfg['dates']['forest'],) + tuple(format(C[a + '_ha'], ',.1f') for a in ('protection_forest', 'plantation', 'forest_type', 'forest_compartment')))}
for k, v in ix['method'].items():       # 前端對沒有 text 的物件會把鍵名原樣印出
    if isinstance(v, dict) and not v.get('text'):
        sys.exit('method.%s 缺 text' % k)
ix['sources'] = jload(os.path.join(HERE, 'sources.json'))
R = '路廊（中心線兩側 %d 公尺）' % b
ix['labels'] = {
    'road': {
        '1': {'name': '走得涼', 'def': '樹冠覆蓋%s%s%% 以上，且地表溫度不高於市府周邊道路平均。' % (R, g(t['tree_30']))},
        '2': {'name': '有些樹蔭', 'def': '樹冠覆蓋路廊 %s%% 以上，但沒達到「走得涼」。' % g(t['tree_15'])},
        '3': {'name': '旁邊有綠', 'def': '樹冠不到 %s%%，但道路兩側 %d 公尺內綠覆 %s%% 以上（含農地）。' % (g(t['tree_15']), rc['buffer_m'], g(t['green_40']))},
        '0': {'name': '一般', 'def': '不屬於其他各級的路段。'},
        '4': {'name': '需要涼', 'def': '樹冠不到 %s%%、綠覆不到 %s%%，且地表溫度達到市府周邊道路最熱的三分之一。' % (g(t['tree_10']), g(t['green_20']))},
        'priority': {'name': '優先降溫', 'def': '「需要涼」的路段中，沿街店家與機構密度排全市前 %d%%。' % round(100 * pr['top_share'])},
        'null': {'name': '無分級', 'def': '沒有地表溫度資料，無法綜合判斷。'}},
    'park': {
        '1': {'name': '樹蔭多', 'def': '樹冠覆蓋陸地面積 %s%% 以上。' % g(tp['tree_30'])},
        '2': {'name': '有些樹蔭', 'def': '樹冠覆蓋 %s%% 到 %s%%。' % (g(tp['tree_15']), g(tp['tree_30']))},
        '3': {'name': '有綠、樹蔭少', 'def': '樹冠不到 %s%%，但綠覆 %s%% 以上。' % (g(tp['tree_15']), g(tp['green_50']))},
        '4': {'name': '缺蔭也缺綠', 'def': '樹冠不到 %s%%，綠覆也不到 %s%%。' % (g(tp['tree_15']), g(tp['green_50']))},
        'null': {'name': '無分級', 'def': '幾乎都是水面或缺資料，無法判斷。'}}}
log('index.json', jdump(ix, IXP), {k: dict(m[k]) for k in ('road', 'park', 'priority')})
