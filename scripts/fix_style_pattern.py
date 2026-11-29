#!/usr/bin/env python3
"""
'autopost-style' 재사용 블록(패턴)의 CSS가 오래돼서 일부 카테고리(cafe, pharmacy,
acupoint, handwriting-font, travel, healthy-life, money-info, it-info, festival 등)의
--ap 색상 변수가 비어 있는 문제를 고친다.

publish.py의 style_css()가 지금 config.json 기준으로 만드는 최신 CSS를
워드프레스에 저장된 패턴 내용과 비교해서, 다르면 패턴을 최신 CSS로 덮어쓴다.

사용법: python3 scripts/fix_style_pattern.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publish import CONFIG, STYLE_PATTERN_TITLE, WP, style_css  # noqa: E402


def main():
    wp = WP()
    pid = wp.find_pattern(STYLE_PATTERN_TITLE)
    if not pid:
        raise SystemExit(f"❌ 패턴 '{STYLE_PATTERN_TITLE}' 을 찾을 수 없어요.")

    block = wp._req("GET", f"/blocks/{pid}?context=edit")
    old_content = block["content"]["raw"]

    new_css = style_css()
    new_content = f"<!-- wp:html -->\n<style>{new_css}</style>\n<!-- /wp:html -->"

    old_cats = set(re.findall(r"\.ap-c-([a-z-]+)\{", old_content))
    new_cats = set(CONFIG["categories"].keys())
    missing = new_cats - old_cats

    print(f"  기존 패턴(id={pid})에 들어있던 카테고리: {sorted(old_cats)}")
    print(f"  config.json 기준 전체 카테고리: {sorted(new_cats)}")
    print(f"  누락돼서 색이 안 입혀지던 카테고리: {sorted(missing) or '없음'}")

    if old_content.strip() == new_content.strip():
        print("  ✅ 이미 최신 상태예요. 변경 없음.")
        return

    wp._req("POST", f"/blocks/{pid}", json.dumps({"content": new_content}).encode(),
             {"Content-Type": "application/json"})
    print(f"  ✅ 패턴 업데이트 완료 (id={pid}) — 이제 {len(new_cats)}개 카테고리 전부 색상이 적용돼요.")


if __name__ == "__main__":
    main()
