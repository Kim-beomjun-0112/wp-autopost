"""
raw/ 폴더의 완성된 HTML 글(이미 형식이 다 갖춰진 것)을 그대로 워드프레스에 발행하는
일회성 스크립트. publish.py의 자동 꾸미기·광고 삽입 로직은 타지 않는다
(이 글들은 이미 완성된 형태로 만들어졌고, 광고는 워드프레스 쪽 플러그인이 알아서 넣어주므로).

사용법: python scripts/publish_raw.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import publish as P  # noqa: E402  (WP 클래스·make_thumbnail·CONFIG 재사용)

CATEGORY = "it-info"  # 컴퓨터와 핸드폰
OUT = ROOT / "out_raw"
OUT.mkdir(exist_ok=True)

POSTS = [
    {
        "file": "1_pc.html",
        "title": "내 손글씨 폰트 컴퓨터에 설치하는 법 (윈도우·맥, 워드·파워포인트·한글에서 쓰기)",
        "slug": "handwriting-font-install-pc",
        "excerpt": "손글씨 폰트를 컴퓨터(윈도우·맥)에 설치하는 방법을 정리했어요. 폰트 설치부터 워드·파워포인트·한글에서 쓰는 법, 문서 보낼 때 글꼴 깨짐 없이 보내는 법까지 담았어요.",
        "keyword": "폰트 설치 방법",
        "thumb_title": "손글씨 폰트 컴퓨터 설치 방법",
        "placeholder": "__URL_PC__",
    },
    {
        "file": "2_ios.html",
        "title": "아이폰·아이패드 손글씨 폰트 설치 방법 (iFont, AnyFont, 굿노트에서 쓰기)",
        "slug": "handwriting-font-install-ios",
        "excerpt": "아이폰 폰트 설치 방법을 iFont와 AnyFont 앱으로 순서대로 정리했어요. 프로파일 설치, 굿노트·Pages에서 쓰는 법, 안 될 때 확인할 점까지 담았어요.",
        "keyword": "아이폰 폰트 설치",
        "thumb_title": "아이폰·아이패드 손글씨 폰트 설치",
        "placeholder": "__URL_IOS__",
    },
    {
        "file": "3_galaxy.html",
        "title": "갤럭시 폰트 적용 방법 (One UI 8.5·9, 2026년 9월 기준) 막혔던 zFont 다시 되나?",
        "slug": "handwriting-font-install-galaxy",
        "excerpt": "갤럭시 폰트 적용이 막혔던 One UI 8.5·9에서 다시 가능해진 최신 방법을 정리했어요. zFont 3 우회 방법과 삼성 클라우드 백업·복원 방식, 주의할 점까지 확인해요.",
        "keyword": "갤럭시 폰트 적용",
        "thumb_title": "갤럭시 손글씨 폰트 적용 방법",
        "placeholder": "__URL_GALAXY__",
    },
    {
        "file": "4_android.html",
        "title": "샤오미·오포·비보 폰트 적용 방법 (삼성 아닌 안드로이드, zFont 3 사용법)",
        "slug": "handwriting-font-install-android",
        "excerpt": "샤오미·오포·비보 등 삼성이 아닌 안드로이드 폰트 적용 방법을 zFont 3 기준으로 정리했어요. 브랜드별 지원 범위와 안 될 때 확인할 점까지 담았어요.",
        "keyword": "안드로이드 폰트 적용",
        "thumb_title": "안드로이드 손글씨 폰트 적용 방법",
        "placeholder": "__URL_ANDROID__",
    },
    {
        "file": "5_netflix.html",
        "title": "넷플릭스 자막을 내 손글씨 폰트로 바꾸는 법 (아이폰·아이패드)",
        "slug": "handwriting-font-netflix-subtitle",
        "excerpt": "내 손글씨 폰트를 넷플릭스 자막에 적용하는 방법을 아이폰·아이패드 기준으로 정리했어요. 자막 스타일 만들기, 비디오 오버라이드 끄기, 안 될 때 확인할 점까지 담았어요.",
        "keyword": "넷플릭스 자막 폰트",
        "thumb_title": "넷플릭스 자막 손글씨 폰트 적용",
        "placeholder": "__URL_NETFLIX__",
    },
]


def main():
    wp = P.WP()
    raw_dir = ROOT / "raw"
    created = {}
    fresh = set()  # 이번 실행에서 새로 만든 글만 링크 재저장(이미 올라간 글은 건드리지 않음)

    # 1단계: 4편 모두 생성 (본문 안의 __URL_..__ 자리표시자는 아직 그대로)
    for p in POSTS:
        existing = wp._req("GET", f"/posts?slug={p['slug']}&status=draft,publish,future,pending,private&context=edit")
        if existing:
            print(f"  이미 있음 · {p['slug']} · id={existing[0]['id']}")
            created[p["slug"]] = existing[0]
            continue
        content = (raw_dir / p["file"]).read_text(encoding="utf-8")
        thumb = P.make_thumbnail(
            {"category": CATEGORY, "thumb_title": p["thumb_title"], "cta_url": None},
            OUT / f"{p['slug']}-thumb.png",
        )
        thumb_id, _ = wp.upload(thumb, f"{p['keyword']} - {p['title']}")
        post = wp.create_post({
            "title": p["title"],
            "slug": p["slug"],
            "content": content,
            "excerpt": p["excerpt"],
            "status": "publish",
            "categories": [P.CONFIG["categories"][CATEGORY]["wp_id"]],
            "featured_media": thumb_id,
            "meta": {
                "rank_math_focus_keyword": p["keyword"],
                "rank_math_title": p["title"],
                "rank_math_description": p["excerpt"],
            },
        })
        created[p["slug"]] = post
        fresh.add(p["slug"])
        print(f"  ✅ 생성 · {p['slug']} · id={post['id']} · {post['link']}")

    # 2단계: 서로 링크(자리표시자)를 실제 주소로 채워 다시 저장
    url_map = {p["placeholder"]: created[p["slug"]]["link"] for p in POSTS}
    for p in POSTS:
        if p["slug"] not in fresh:
            continue
        content = (raw_dir / p["file"]).read_text(encoding="utf-8")
        for token, url in url_map.items():
            content = content.replace(token, url)
        post_id = created[p["slug"]]["id"]
        wp._req("POST", f"/posts/{post_id}", json.dumps({"content": content}).encode(),
                 {"Content-Type": "application/json"})
        print(f"  🔗 링크 연결 완료 · {p['slug']}")

    summary = __import__("os").environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            for p in POSTS:
                f.write(f"- **{p['title']}** → {created[p['slug']]['link']}\n")

    print("\n완료된 링크:")
    for p in POSTS:
        print(f"  - {p['title']}: {created[p['slug']]['link']}")


if __name__ == "__main__":
    main()
