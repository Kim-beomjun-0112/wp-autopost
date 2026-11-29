#!/usr/bin/env python3
"""알쓸생활(life.happylife9004.com) 초기 정리 — 여러 번 돌려도 안전.
사이트 제목·한 줄 소개 설정, 카테고리 4개 생성, 워드프레스 샘플 글/페이지 삭제."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from publish_life import WP, CONFIG

wp = WP()
s = wp.req("POST", "/wp/v2/settings", {"title": CONFIG["site_label"], "description": CONFIG["site_tagline"]})
print(f"✅ 제목: {s['title']} / 소개: {s['description']}")

have = {c["slug"]: c["id"] for c in wp.req("GET", "/wp/v2/categories?per_page=100")}
for slug, name in CONFIG["categories"].items():
    if slug in have:
        print(f"  카테고리 이미 있음: {name} ({slug}) id={have[slug]}")
        continue
    c = wp.req("POST", "/wp/v2/categories", {"name": name, "slug": slug})
    print(f"✅ 카테고리 생성: {name} ({slug}) id={c['id']}")

for kind, items in (("posts", wp.req("GET", "/wp/v2/posts?per_page=20&context=edit")),
                    ("pages", wp.req("GET", "/wp/v2/pages?per_page=20&status=publish,draft&context=edit"))):
    for it in items:
        title = it["title"]["raw"]
        if (kind == "posts" and title == "안녕하세요!") or (kind == "pages" and title == "예제 페이지"):
            wp.req("DELETE", f"/wp/v2/{kind}/{it['id']}?force=true")
            print(f"✅ 샘플 삭제: {title} (id={it['id']})")
print("끝.")
