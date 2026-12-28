# -*- coding: utf-8 -*-
"""把流程輸出（預設 ../city/site-data）複製到本 repo 的 data/（資料重算後重跑即可）。

用法：python -I tools/site/sync_data.py [來源資料夾] [目的資料夾]
只複製網站會用到的檔案（index.json 與 d/<區>/ 下的十四個檔），並刪除目標端多出的檔案。
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "city" / "site-data"
DST = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data"
FILES = ["roads.json", "parks.json", "base.json", "cool.json", "trees.json", "school_trees.json", "protected_trees.json", "air_zones.json", "tree_obs.json", "protection_forest.json", "plantation.json", "forest_type.json", "forest_compartment.json", "veg.png"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    index = json.loads((SRC / "index.json").read_text(encoding="utf-8"))
    wanted = ["index.json"] + ["d/%s/%s" % (d["key"], f) for d in index["districts"] for f in FILES]
    missing = [w for w in wanted if not (SRC / w).is_file()]
    if missing:
        sys.exit("來源缺檔，未複製：" + ", ".join(missing))
    for rel in wanted:
        target = DST / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC / rel, target)
    for old in [p for p in DST.rglob("*") if p.is_file()]:
        if old.relative_to(DST).as_posix() not in wanted:
            old.unlink()
    bad = [w for w in wanted if sha(SRC / w) != sha(DST / w)]
    if bad:
        sys.exit("雜湊不一致（來源可能正在改寫，請重跑）：" + ", ".join(bad))
    total = sum((DST / w).stat().st_size for w in wanted)
    print("已同步 %d 個檔，共 %.1f MB" % (len(wanted), total / 1e6))


if __name__ == "__main__":
    main()
