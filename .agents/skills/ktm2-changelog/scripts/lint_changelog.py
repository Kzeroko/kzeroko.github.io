#!/usr/bin/env python3
"""Audit the topmost changelog entry in src/data/ktm2changelog-wip.md for:
1. Stray spaces between Chinese characters and ASCII letters/digits/symbols
2. AI-slop ' · ' (spaced middle-dot) chained phrasing
3. Excessive exclamation marks inside body bullets
4. Known mistranslated / wrong KTM2 in-game terms
5. Required section headers and blank-line spacing
"""

import argparse
import os
import re
import sys

DEFAULT_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "src", "data", "ktm2changelog-wip.md")
)

KNOWN_WRONG_TERMS = [
    ("苍穹之露", "寰宇露滴"),
    ("火焰吐息", "炎龙吐息"),
    ("星界彗星", "星界彗流"),
    ("灵衣", "灵力缠身"),
    ("重装战士", "重战士"),
    ("游侠", "射手"),
    ("制革匠", "鞣匠"),
    ("龙裔", "龙人族"),
    ("领主水晶", "帝王水晶"),
    ("钢制投料斗", "四格钢制料斗"),
    ("盾牌天赋", "盾牌精通"),
    ("圣盾领域", "王域·不落神盾"),
    ("护甲穿透", "护甲贯通"),
    ("饥饿值", "饱食度"),
    ("拒死", "不屈根性"),
    ("奇迹裁决", "神圣裁断"),
    ("水伤害", "水属性伤害"),
    ("大地伤害", "土属性伤害"),
    ("职业精通", "职业专精"),
    ("机甲球", "魔导火球"),
    ("园舍", "花园宅"),
    ("宅邸", "宅院"),
]

DATE_RE = re.compile(r"^\d{4}/\d{2}/\d{2}$")
# CJK followed by space followed by ASCII word/digit/symbol, or vice versa
CJK_SPACE_ASCII = re.compile(
    r"([\u4e00-\u9fff\u3000-\u303f\uff00-\uffef｢｣「」])\s+([A-Za-z0-9%+\-~→])"
    r"|([A-Za-z0-9%+\-~→])\s+([\u4e00-\u9fff\u3000-\u303f\uff00-\uffef｢｣「」])"
)
AI_DOT_RE = re.compile(r"\s·\s")


def main() -> None:
    ap = argparse.ArgumentParser(description="Lint the newest changelog entry in ktm2changelog-wip.md.")
    ap.add_argument("path", nargs="?", default=DEFAULT_FILE, help="Path to ktm2changelog-wip.md")
    ap.add_argument("--max-body-exclamations", type=int, default=3)
    args = ap.parse_args()

    with open(args.path, "r", encoding="utf-8-sig") as f:
        lines = [l.rstrip("\r\n") for l in f.readlines()]

    date_indices = [i for i, l in enumerate(lines) if DATE_RE.match(l.strip())]
    if not date_indices:
        print("ERROR: No YYYY/MM/DD entry header found.")
        sys.exit(1)

    start = date_indices[0]
    end = date_indices[1] if len(date_indices) > 1 else len(lines)
    entry = lines[start:end]
    print(f"Auditing topmost entry: lines {start + 1}..{end} ({entry[0]})")

    errors = 0
    warnings = 0

    # Check required headers
    joined = "\n".join(entry)
    for req in ("【✨新增内容】", "【🔧修复与调整】", "【🚀启动器调整】"):
        if req not in joined:
            print(f"[ERROR] Missing required section header: {req}")
            errors += 1

    # Check 3 blank lines before previous entry
    if len(date_indices) > 1:
        trailing_blanks = 0
        for l in reversed(entry):
            if l.strip() == "":
                trailing_blanks += 1
            else:
                break
        if trailing_blanks != 3:
            print(f"[WARN] Expected 3 blank lines before next entry ({lines[end]}), found {trailing_blanks}")
            warnings += 1

    # Inspect body bullets & lines
    body_exclamations = 0
    for offset, line in enumerate(entry):
        lno = start + offset + 1
        if line.startswith("- "):
            body = line[2:]

            # 1. CJK-ASCII stray spaces
            for m in CJK_SPACE_ASCII.finditer(body):
                ctx_s = max(0, m.start() - 6)
                ctx_e = min(len(body), m.end() + 6)
                print(f"[ERROR] L{lno} CJK-ASCII space: [{body[ctx_s:ctx_e]}]")
                errors += 1

            # 2. Spaced middle-dot AI slop
            for m in AI_DOT_RE.finditer(body):
                ctx_s = max(0, m.start() - 8)
                ctx_e = min(len(body), m.end() + 8)
                print(f"[ERROR] L{lno} AI-slop ' · ': [{body[ctx_s:ctx_e]}]")
                errors += 1

            # 3. Exclamation marks in bullets
            cnt = body.count("！") + body.count("!")
            if cnt:
                body_exclamations += cnt
                print(f"[INFO]  L{lno} exclamation ({cnt}): {body[:90]}")

            # 4. Known wrong terms
            for wrong, right in KNOWN_WRONG_TERMS:
                if wrong in body:
                    print(f"[ERROR] L{lno} wrong game term '{wrong}' -> should be '{right}'")
                    errors += 1

    if body_exclamations > args.max_body_exclamations:
        print(
            f"[ERROR] Too many exclamation marks in body bullets: {body_exclamations} "
            f"(limit {args.max_body_exclamations})"
        )
        errors += 1

    print(f"\nSummary: {errors} error(s), {warnings} warning(s), {body_exclamations} body exclamation(s).")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
