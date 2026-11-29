#!/usr/bin/env python3
"""이미 올라간 글에서 카드 '이미지 저장·열기' 버튼(eco-save)을 지운다. 여러 번 실행해도 안전."""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from publish_eco import WP

PAT = re.compile(r'\n?<p class="eco-save".*?</p>', re.S)
wp = WP()
posts = wp.req("GET", "/wp/v2/posts?context=edit&per_page=50&status=publish,draft")
for p in posts:
    raw = p["content"]["raw"]
    new, n = PAT.subn("", raw)
    if n:
        wp.req("POST", f"/wp/v2/posts/{p['id']}", {"content": new})
    print(f"글 {p['id']}: 버튼 {n}개 제거")
