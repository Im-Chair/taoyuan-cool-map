# Usage: bash overture_download.sh <overturemaps.exe> <out_dir>
CLI="$1"; OUT="$2"  # release: CLI default (latest); -r is broken in overturemaps 0.18.0
mkdir -p "$OUT"
for t in segment land_use land water infrastructure place; do
  f="$OUT/$t.parquet"
  [ -s "$f" ] && continue
  s=$SECONDS
  if "$CLI" download --bbox=120.98,24.58,121.49,25.13 --type=$t -f geoparquet -o "$f.tmp"; then
    mv "$f.tmp" "$f"; echo "OK $t $(stat -c %s "$f") bytes $((SECONDS-s))s"
  else echo "FAIL $t"; fi
done
echo DONE
