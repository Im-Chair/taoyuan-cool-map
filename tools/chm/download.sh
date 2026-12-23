#!/bin/sh
# usage: sh download.sh <WORK>   下載涵蓋桃園的 4 個 Meta CHM v2 圖磚（續傳；每磚最多 3 次），並寫 SOURCE.txt
W="$1"; D="$W/city/raw/chm"; mkdir -p "$D"
B=https://data.source.coop/tge-labs/meta-chm-v2/chm
for t in 1321231220:82711986 1321231221:257005357 1321231222:313954557 1321231223:343554809; do
  q=${t%:*}; want=${t#*:}; n=0; s=$(date +%s)
  while [ "$(stat -c %s "$D/$q.tif" 2>/dev/null || echo 0)" != "$want" ]; do
    n=$((n+1)); [ $n -gt 3 ] && { echo "FAIL $q"; exit 1; }
    curl -sS -f -L -C - --connect-timeout 30 --speed-limit 1000 --speed-time 60 -o "$D/$q.tif" "$B/$q.tif" || echo "try $n failed: $q"
  done
  echo "OK $q $(stat -c %s "$D/$q.tif") bytes $(( $(date +%s) - s )) s, tries $n"
done
{
echo "資料集: Meta Canopy Height Maps v2（全球樹冠高度，約 1 公尺）"
echo "版本: v2（meta-chm-v2）"
echo "提供者: Meta（Data for Good）與 World Resources Institute"
echo "授權: CC BY 4.0（Creative Commons Attribution 4.0 International）"
echo "應標示文字: Meta（Data for Good）與 World Resources Institute；鏡像由 Taylor Geospatial Engine Labs 提供"
echo "鏡像網址: $B/<quadkey>.tif"
echo "下載時間: $(date '+%Y-%m-%d %H:%M:%S %z')"
echo "格式: COG、EPSG:3857、像元 1.194 m（桃園地面約 1.08 m）、uint8 公尺；0 同時代表無樹與無資料"
echo "檔案（位元組 SHA-256 檔名）:"
for q in 1321231220 1321231221 1321231222 1321231223; do echo "  $(stat -c %s "$D/$q.tif") $(sha256sum "$D/$q.tif" | cut -d' ' -f1 | tr -d '\\') $q.tif"; done
} > "$D/SOURCE.txt"
cat "$D/SOURCE.txt"
