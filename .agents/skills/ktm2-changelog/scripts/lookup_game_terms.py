#!/usr/bin/env python3
"""Look up canonical zh_cn / en_us in-game display names across
IsekaiExpansion/language_assemble, IsekaiCore, and optional KubeJS lang files.
Always decodes with utf-8-sig to handle UTF-8 BOM safely.
"""

import argparse
import glob
import json
import os
import re

DEFAULT_EXPANSION_LANG = r"D:\Github Repo\IsekaiExpansion\language_assemble\categories"
DEFAULT_CORE_LANG = r"D:\Github Repo\IsekaiCore\src\main\resources\assets\isekaicore\lang"
DEFAULT_KUBEJS_LANG = r"D:\Modrinth-Data\profiles\[1.20.1]KenToMahou2-TCOU\kubejs\assets\isekaiexpansion\lang"


def load_json_bom(path: str) -> dict:
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def build_index(include_kubejs: bool):
    en_map, zh_map = {}, {}

    if os.path.isdir(DEFAULT_EXPANSION_LANG):
        for cat_dir in sorted(glob.glob(os.path.join(DEFAULT_EXPANSION_LANG, "*"))):
            if not os.path.isdir(cat_dir):
                continue
            cat = os.path.basename(cat_dir)
            ef, zf = os.path.join(cat_dir, "en_us.json"), os.path.join(cat_dir, "zh_cn.json")
            if os.path.exists(ef):
                for k, v in load_json_bom(ef).items():
                    en_map[k] = (cat, v)
            if os.path.exists(zf):
                for k, v in load_json_bom(zf).items():
                    zh_map[k] = (cat, v)

    if os.path.isdir(DEFAULT_CORE_LANG):
        for fn, target in (("en_us.json", en_map), ("zh_cn.json", zh_map)):
            p = os.path.join(DEFAULT_CORE_LANG, fn)
            if os.path.exists(p):
                for k, v in load_json_bom(p).items():
                    target[f"[CORE]{k}"] = ("isekaicore", v)

    if include_kubejs and os.path.isdir(DEFAULT_KUBEJS_LANG):
        for fn, target in (("en_us.json", en_map), ("zh_cn.json", zh_map)):
            p = os.path.join(DEFAULT_KUBEJS_LANG, fn)
            if os.path.exists(p):
                for k, v in load_json_bom(p).items():
                    target[f"[KUBEJS]{k}"] = ("kubejs", v)

    return en_map, zh_map


def main() -> None:
    ap = argparse.ArgumentParser(description="Search canonical KTM2 zh_cn/en_us game terms.")
    ap.add_argument("patterns", nargs="+", help="Regex or substring queries (case-insensitive)")
    ap.add_argument("--limit", type=int, default=25, help="Max matches per query (default: 25)")
    ap.add_argument("--keys-only", action="store_true", help="Match translation keys only")
    ap.add_argument("--kubejs", action="store_true", help="Also include modpack KubeJS lang files")
    args = ap.parse_args()

    en_map, zh_map = build_index(args.kubejs)
    all_keys = sorted(set(en_map) | set(zh_map))
    print(f"Indexed {len(all_keys)} keys (zh_cn={len(zh_map)}, en_us={len(en_map)})")

    for pat in args.patterns:
        rx = re.compile(pat, re.IGNORECASE)
        key_hits, val_hits = [], []
        for k in all_keys:
            c1, ev = en_map.get(k, ("", ""))
            c2, zv = zh_map.get(k, ("", ""))
            if rx.search(k):
                key_hits.append((k, c2 or c1, zv, ev))
            elif not args.keys_only and (rx.search(str(zv)) or rx.search(str(ev))):
                val_hits.append((k, c2 or c1, zv, ev))

        key_hits.sort(key=lambda x: (len(x[0]), x[0]))
        val_hits.sort(key=lambda x: (len(x[0]), x[0]))
        shown = (key_hits + val_hits)[: args.limit]
        print(f"\n=== {pat} (key_hits={len(key_hits)}, val_hits={len(val_hits)}, showing={len(shown)}) ===")
        for k, cat, zv, ev in shown:
            zvs = str(zv).replace("\n", " ")[:100]
            evs = str(ev).replace("\n", " ")[:70]
            print(f"  [{cat}] {k} => ZH: {zvs} | EN: {evs}")


if __name__ == "__main__":
    main()
