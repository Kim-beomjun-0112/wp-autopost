"""
이미 발행된 글의 썸네일이 카드에서 잘려 보이는 문제(좌우 크롭)를 고친 뒤,
지정된 글들의 대표 이미지를 새로 만든 썸네일로 교체하는 일회성 스크립트.

사용법: python scripts/fix_thumbnails.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import publish as P  # noqa: E402

OUT = ROOT / "out_fix"
OUT.mkdir(exist_ok=True)

# 교체할 글들: slug, 카테고리, 썸네일 제목
TARGETS = [
    {"slug": "handwriting-font-install-pc", "category": "it-info", "thumb_title": "손글씨 폰트 컴퓨터 설치 방법"},
    {"slug": "handwriting-font-install-ios", "category": "it-info", "thumb_title": "아이폰·아이패드 손글씨 폰트 설치"},
    {"slug": "handwriting-font-install-galaxy", "category": "it-info", "thumb_title": "갤럭시 손글씨 폰트 적용 방법"},
    {"slug": "handwriting-font-install-android", "category": "it-info", "thumb_title": "안드로이드 손글씨 폰트 적용 방법"},
]


def main():
    wp = P.WP()
    for t in TARGETS:
        found = wp._req("GET", f"/posts?slug={t['slug']}&status=publish,draft,future,pending,private&context=edit")
        if not found:
            print(f"  ⚠️ 못 찾음 · {t['slug']}")
            continue
        post = found[0]
        thumb = P.make_thumbnail(
            {"category": t["category"], "thumb_title": t["thumb_title"], "cta_url": None},
            OUT / f"{t['slug']}-thumb-fixed.png",
        )
        thumb_id, _ = wp.upload(thumb, t["thumb_title"])
        wp._req("POST", f"/posts/{post['id']}", ("{" + f'"featured_media": {thumb_id}' + "}").encode(),
                 {"Content-Type": "application/json"})
        print(f"  ✅ 썸네일 교체 · {t['slug']} · id={post['id']} · new_media={thumb_id}")


if __name__ == "__main__":
    main()
