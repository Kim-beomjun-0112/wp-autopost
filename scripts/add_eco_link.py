#!/usr/bin/env python3
"""
이미 공개된 economy 글 끝에 '오늘의 경제 뉴스 보기' 한 줄을 한 번 추가한다.
- 대상: log.csv 에서 category=economy, status=publish 인 글(wp_id)
- 위치: 마지막 광고 블록(멀티플렉스) 바로 앞, 카테고리 안내 문단 뒤
- 이미 들어 있으면(ap-extra-link) 건너뜀 → 여러 번 실행해도 안전
- --dry-run: 바뀔 내용만 출력하고 쓰지 않음
"""
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publish import CONFIG, WP, extra_link_html, to_block  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main():
    dry = "--dry-run" in sys.argv
    line = extra_link_html(CONFIG["categories"]["economy"])
    if not line:
        raise SystemExit("config.json economy.extra_link 가 없어요")
    block = to_block(line, "economy")
    ids = []
    with open(ROOT / "log.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["category"] == "economy" and r["status"] == "publish" and r["wp_id"]:
                ids.append((int(r["wp_id"]), r["link"]))
    wp = WP()
    for pid, link in ids:
        post = wp._req("GET", f"/posts/{pid}?context=edit")
        raw = post["content"]["raw"]
        if "ap-extra-link" in raw:
            print(f"  {pid} 이미 있음 — 건너뜀 ({link})")
            continue
        refs = list(re.finditer(r"<!-- wp:block \{\"ref\":\d+\} /-->", raw))
        if refs:
            i = refs[-1].start()
            new = raw[:i] + block + "\n\n" + raw[i:]
        else:
            new = raw.rstrip() + "\n\n" + block + "\n"
        print(f"  {pid} {'(미리보기)' if dry else '추가'} — {link}")
        if not dry:
            wp._req("POST", f"/posts/{pid}", json.dumps({"content": new}).encode(),
                    {"Content-Type": "application/json"})


if __name__ == "__main__":
    main()
