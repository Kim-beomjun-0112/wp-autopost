#!/usr/bin/env python3
"""만물상(happylife9004.com)에서 마라톤 글과 마라톤 카테고리를 정리한다 (1회성).
- 기본은 확인만(--apply 가 없으면 아무것도 바꾸지 않고 대상 목록만 출력).
- --apply: 글은 휴지통으로 보낸다(복구 가능), 그다음 마라톤 카테고리를 지운다.
- 마라톤 전용 사이트(marathon.*) 주소면 즉시 중단한다."""
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish as P  # noqa: E402

CAT_ID = 1040
KNOWN_SLUGS = ["buyeo-gooddrae-marathon-2026", "hangang-citizens-marathon-2026", "marathon-recovery-after-race",
               "marathon-race-day-checklist", "sangju-gotgam-marathon-2026", "hanam-autumn-family-marathon-2026",
               "wanju-mangyeong-river-marathon-2026", "marvel-run-seoul-2026-guide", "haenam-ttangkkeut-marathon-2026-guide"]
apply = "--apply" in sys.argv
# 대회가 아직 안 끝난 글(거제 섬꽃마라톤 10/10)은 남긴다. 남기는 글이 있으면 카테고리도 지우지 않는다.
KEEP_IDS = set()
wp = P.WP()
if "//marathon." in wp.base or "happylife9004.com" not in wp.base:
    raise SystemExit(f"❌ 만물상 주소가 아니에요: {wp.base}")
print("접속:", wp.base, "| 사용자:", wp.me().get("name"), "| 모드:", "실제 삭제" if apply else "확인만")

found = {}
for status in ("publish", "draft", "pending", "future", "private"):
    for it in wp._req("GET", f"/posts?categories={CAT_ID}&status={status}&per_page=100&context=edit"):
        found[it["id"]] = it
for slug in KNOWN_SLUGS:
    for it in wp._req("GET", f"/posts?slug={urllib.parse.quote(slug)}&status=publish,draft,pending,future,private&context=edit"):
        if CAT_ID in it.get("categories", []):
            found[it["id"]] = it
        else:
            print(f"  ⚠️ 슬러그는 같지만 마라톤 카테고리가 아니라 건너뜀: id={it['id']} {slug} 카테고리={it.get('categories')}")

print(f"\n대상 글 {len(found)}편:")
for pid, it in sorted(found.items()):
    print(f"  id={pid} · {it['status']} · {it['slug']} · {it['title']['raw']} · {it['link']}")

if not apply:
    print("\n(확인만 했어요. 아무것도 바꾸지 않았습니다.)")
    raise SystemExit(0)

for pid in sorted(found):
    if pid in KEEP_IDS:
        print(f"  ⏭ 남겨둠: id={pid}")
        continue
    r = wp._req("DELETE", f"/posts/{pid}")
    print(f"  🗑 휴지통으로: id={pid} → {r.get('status')}")
try:
    if KEEP_IDS & set(found):
        raise RuntimeError("남겨둔 글이 있어 카테고리는 지우지 않아요")
    wp._req("DELETE", f"/categories/{CAT_ID}?force=true")
    print(f"✅ 마라톤 카테고리 삭제: id={CAT_ID}")
except RuntimeError as e:
    print(f"⚠️ 카테고리 삭제 실패: {str(e)[:200]}")
left = wp._req("GET", f"/posts?categories={CAT_ID}&status=publish,draft&per_page=100")
print(f"남은 마라톤 글(공개·임시): {len(left)}편")
