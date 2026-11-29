#!/usr/bin/env python3
"""
'autopost-ad-display', 'autopost-ad-multiplex' 패턴에 들어있던 광고(ca-pub-9705278233317075,
본인 계정)가 happylife9004.com의 ads.txt(ca-pub-8138876695859224, happylife9004용 계정)에
등록되지 않은 판매자로 처리되는 문제를 고친다.

A안: 두 패턴의 내용을 빈 블록으로 바꾼다. 이미 본문에 happylife9004용 계정(8138...) 광고가
WPCode 등 다른 경로로 상단/중단/하단에 들어가 있으므로, 패턴 자리는 비워도
글마다 광고 3개(8138...)가 그대로 남는다. 패턴 자체는 지우지 않는다 — publish.py가
패턴이 없으면 발행을 멈추기 때문.

사용법: python3 scripts/fix_ad_patterns.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publish import AD_PATTERN_TITLES, WP  # noqa: E402

EMPTY_CONTENT = "<!-- wp:paragraph -->\n<p></p>\n<!-- /wp:paragraph -->"


def main():
    wp = WP()
    for kind, title in AD_PATTERN_TITLES.items():
        pid = wp.find_pattern(title)
        if not pid:
            print(f"  ⚠️ 패턴 '{title}' 을 찾을 수 없어요 — 건너뜀")
            continue
        block = wp._req("GET", f"/blocks/{pid}?context=edit")
        old_content = block["content"]["raw"]
        print(f"  패턴 '{title}' (id={pid}) 기존 내용 길이: {len(old_content)}자")
        if "ca-pub-9705278233317075" not in old_content:
            print(f"    이미 9705... 계정이 없어요 — 변경 없음")
            continue
        wp._req("POST", f"/blocks/{pid}", json.dumps({"content": EMPTY_CONTENT}).encode(),
                 {"Content-Type": "application/json"})
        print(f"    ✅ 빈 블록으로 교체 완료 (id={pid})")


if __name__ == "__main__":
    main()
