#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto-generate SystemData_Recipe.csv by matching against SystemData_Item.csv in the same folder.
Run:  python make_recipe.py

Key behaviors:
- ResultIndex = (item Index) + 1  (e.g., 30099 -> 30100)
- Up to 3 materials parsed from DropQuestIndex like "Index_Amount" (comma/space separated).
- RECIPE_MAT_AGG in {"max","sum"} (default "max") to aggregate duplicate materials.
- Price = sum(material_amount * SellPrice(material)) * RECIPE_PRICE_MULT
  Defaults: RECIPE_PRICE_MULT=10, RECIPE_DEFAULT_MAT_UNIT=100, RECIPE_UNLOCK_PRICE=0.
- MakeNeedLevel = Grade (>=1) else 1.
- ComposeIndex>0 used as Recipe Index; otherwise Recipe Index = item Index.
- By default, old rows are NOT preserved. Set RECIPE_PRESERVE_OLD=1 to keep unmatched old rows.
"""

import csv, glob, os, re, sys
from collections import defaultdict

OUT_NAME = "SystemData_Recipe.csv"

def _norm(s): return (s or "").replace("\ufeff","").strip().lower()

def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        rows = list(r)
    if not rows:
        raise RuntimeError("CSV is empty: %s" % path)
    return rows[0], rows[1:]

def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def find_items_csv(base_dir):
    candidates = []
    for p in glob.glob(os.path.join(base_dir, "*.csv")):
        name = os.path.basename(p).lower()
        if any(t in name for t in ("systemdata_item", "itemdb", "item", "items")):
            candidates.append(p)
    all_csv = set(glob.glob(os.path.join(base_dir, "*.csv")))
    scan_list = candidates + [p for p in all_csv if p not in candidates]
    for p in scan_list:
        try:
            hdr, _ = read_csv(p)
            norm = [_norm(h) for h in hdr]
            if "index" in norm and "dropquestindex" in norm:
                return p
        except Exception:
            continue
    return None

def load_items(path):
    hdr, rows = read_csv(path)
    norm = [_norm(h) for h in hdr]
    pos = {h:i for i,h in enumerate(norm)}
    need = ["index","name","category","sellprice","grade","composeindex","dropquestindex"]
    for n in need:
        if n not in pos:
            if n in ("composeindex","grade"):
                continue
            raise SystemExit("[ERROR] items CSV missing required column: %s" % n)
    items = {}
    for r in rows:
        try:
            idx = int(str(r[pos["index"]]).strip())
        except Exception:
            continue
        name = r[pos["name"]] if "name" in pos else ""
        cat  = r[pos["category"]] if "category" in pos else ""
        try: sell = int(str(r[pos["sellprice"]]).strip()) if "sellprice" in pos else 0
        except Exception: sell = 0
        try: grade = int(str(r[pos["grade"]]).strip()) if "grade" in pos else 1
        except Exception: grade = 1
        try: compidx = int(str(r[pos["composeindex"]]).strip()) if "composeindex" in pos else 0
        except Exception: compidx = 0
        dqi = r[pos["dropquestindex"]] if "dropquestindex" in pos else ""
        items[idx] = {
            "Index": idx,
            "Name": name,
            "Category": cat,
            "SellPrice": sell,
            "Grade": max(1, grade),
            "ComposeIndex": compidx,
            "DropQuestIndex": dqi
        }
    return items

def parse_dqi_pairs(s):
    if not s: return []
    s = s.strip().strip('"').strip("'")
    if not s: return []
    out = []
    for tok in re.split(r"[,\s]+", s):
        tok = tok.strip()
        if not tok or "_" not in tok: continue
        a,b = tok.split("_",1)
        try:
            i = int(a); v = int(b)
        except Exception:
            continue
        if i <= 0 or v <= 0: continue
        out.append((i,v))
    return out

def aggregate_materials(pairs, mode="max"):
    bucket = defaultdict(list)
    for i,v in pairs:
        bucket[i].append(v)
    agg = {}
    for i, vs in bucket.items():
        agg[i] = sum(vs) if mode == "sum" else max(vs)
    return sorted(agg.items(), key=lambda t: (-t[1], t[0]))

def build_price(materials, items, price_mult=10, default_unit=100):
    total = 0
    for mi, mv in materials:
        it = items.get(mi)
        sell = (it["SellPrice"] if it else 0) or default_unit
        total += sell * mv
    return total * price_mult

def read_existing_recipe(path):
    try:
        hdr, rows = read_csv(path)
    except FileNotFoundError:
        return {}, []
    norm = [_norm(h) for h in hdr]
    need = ["index","name","price","unlockprice","makeneedlevel","materialindex1","materialvalue1",
            "materialindex2","materialvalue2","materialindex3","materialvalue3","resultindex",
            "resultcount","resulttype"]
    for n in need:
        if n not in norm:
            print("[WARN] Existing %s missing '%s'; ignoring file." % (os.path.basename(path), n))
            return {}, []
    result_pos = norm.index("resultindex")
    m = {}
    for r in rows:
        try: rk = int(str(r[result_pos]).strip())
        except Exception: continue
        m[rk] = r
    return m, rows

def main():
    base_dir = os.path.abspath(os.path.dirname(__file__) or ".")
    items_path = find_items_csv(base_dir)
    if not items_path:
        print("[ERROR] Could not find items CSV with 'Index' and 'DropQuestIndex' in this folder.")
        sys.exit(2)
    print("[INFO] Items CSV:", os.path.basename(items_path))

    items = load_items(items_path)

    agg_mode     = os.environ.get("RECIPE_MAT_AGG", "max").strip().lower()
    price_mult   = int(os.environ.get("RECIPE_PRICE_MULT", "10"))
    default_unit = int(os.environ.get("RECIPE_DEFAULT_MAT_UNIT", "100"))
    unlock_price = int(os.environ.get("RECIPE_UNLOCK_PRICE", "0"))
    preserve_old = os.environ.get("RECIPE_PRESERVE_OLD", "0").strip().lower() not in ("0","false","no","off","")

    exist_map, exist_rows = ({}, [])
    existing_path = os.path.join(base_dir, OUT_NAME)
    if preserve_old:
        exist_map, exist_rows = read_existing_recipe(existing_path)
        if exist_map:
            print("[INFO] Preserving %d existing recipe rows." % len(exist_rows))

    out = []
    skipped = 0
    regen_count = 0

    for idx, it in items.items():
        pairs = parse_dqi_pairs(it.get("DropQuestIndex",""))
        if not pairs:
            skipped += 1
            continue

        mats = aggregate_materials(pairs, mode=agg_mode)
        mats = [(mi,mv) for mi,mv in mats if mi != idx][:3]
        if not mats:
            skipped += 1
            continue

        # Recipe Index (ComposeIndex if present, else item Index)
        recipe_index = it.get("ComposeIndex", 0) or idx

        # ResultIndex is item Index + 1  (e.g., 30099 -> 30100)
        res_idx = idx + 1

        name = it.get("Name","")
        price = build_price(mats, items, price_mult=price_mult, default_unit=default_unit)
        need_level = it.get("Grade", 1)
        mats += [(0,0)] * max(0, 3 - len(mats))

        row = [
            str(recipe_index),
            name,
            str(price),
            str(unlock_price),
            str(need_level),
            str(mats[0][0]), str(mats[0][1]),
            str(mats[1][0]), str(mats[1][1]),
            str(mats[2][0]), str(mats[2][1]),
            str(res_idx), "1", "Item"
        ]

        if preserve_old and res_idx in exist_map:
            regen_count += 1
        out.append(row)

    # Optionally append unmatched old rows
    if preserve_old and exist_map:
        regen_set = set(int(r[11]) for r in out)  # r[11] = ResultIndex
        for rk, r in exist_map.items():
            if rk not in regen_set:
                out.append(r)

    out.sort(key=lambda r: (int(r[0]), int(r[11])))
    write_csv(os.path.join(base_dir, OUT_NAME),
              ["Index","Name","Price","UnlockPrice","MakeNeedLevel",
               "MaterialIndex1","MaterialValue1","MaterialIndex2","MaterialValue2",
               "MaterialIndex3","MaterialValue3","ResultIndex","ResultCount","ResultType"],
              out)

    print("[OK] Wrote %d rows -> %s (regenerated %d, skipped %d items without materials)" %
          (len(out), OUT_NAME, regen_count, skipped))
    print("[INFO] ResultIndex = item Index + 1")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[ABORTED] Keyboard interrupt.")
        sys.exit(130)
