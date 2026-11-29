#!/usr/bin/env python3
"""매일매일e축제 초기 정리 — 여러 번 돌려도 안전.
사이트 제목·한 줄 소개, 카테고리 생성, 샘플 글/페이지 삭제,
글 꾸미기 패턴(autopost-style)과 광고 패턴 2개(광고 정보가 config 에 있을 때만) 생성."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import publish_festival  # noqa: F401,E402  (경로·설정을 축제 사이트로 바꿔 끼움)
from publish_festival import P  # noqa: E402

J = {"Content-Type": "application/json"}
wp = P.WP()
C = P.CONFIG
if not wp.base.startswith(C["site_url"]):
    raise SystemExit(f"❌ 접속 주소가 축제 사이트가 아니에요: {wp.base}")


def post(path, payload):
    return wp._req("POST", path, json.dumps(payload).encode(), J)


s = post("/settings", {"title": C["site_label"], "description": C["site_tagline"]})
print(f"✅ 제목: {s['title']} / 소개: {s['description']}")

for slug, cat in C["categories"].items():
    found = wp._req("GET", f"/categories?slug={slug}")
    if found:
        print(f"  카테고리 이미 있음: {cat['label']} ({slug}) id={found[0]['id']}")
    else:
        c = post("/categories", {"name": cat["label"], "slug": slug})
        print(f"✅ 카테고리 생성: {cat['label']} ({slug}) id={c['id']}")

for kind, query in (("posts", "/posts?per_page=20&context=edit&status=publish,draft"),
                    ("pages", "/pages?per_page=20&context=edit&status=publish,draft")):
    for it in wp._req("GET", query):
        title = it["title"]["raw"]
        if (kind == "posts" and title == "안녕하세요!") or (kind == "pages" and title in ("예제 페이지", "개인정보처리방침")):
            if kind == "pages" and title == "개인정보처리방침":
                continue  # 나중에 쓸 수 있으니 남겨 둔다
            wp._req("DELETE", f"/{kind}/{it['id']}?force=true")
            print(f"✅ 샘플 삭제: {title} (id={it['id']})")


def ensure_pattern(title, inner_html):
    content = f"<!-- wp:html -->\n{inner_html}\n<!-- /wp:html -->"
    pid = wp.find_pattern(title)
    if pid:
        post(f"/blocks/{pid}", {"content": content})
        print(f"  패턴 갱신: {title} id={pid}")
    else:
        b = post("/blocks", {"title": title, "content": content, "status": "publish"})
        print(f"✅ 패턴 생성: {title} id={b['id']}")


ensure_pattern(P.STYLE_PATTERN_TITLE, f"<style>{P.style_css()}</style>")
ads = C["adsense"]
if ads.get("client") and ads.get("top_slot") and ads.get("bottom_multiplex_slot"):
    ensure_pattern(P.AD_PATTERN_TITLES["display"], P.ad_block(ads["top_slot"]))
    ensure_pattern(P.AD_PATTERN_TITLES["multiplex"], P.ad_block(ads["bottom_multiplex_slot"], "autorelaxed"))
else:
    print("  ⏸ 광고 정보가 아직 config 에 없어 광고 패턴은 만들지 않았어요.")
print("끝.")


# ── 머리말 오른쪽 '축제 캘린더' 버튼: 메뉴 하나(항목 1개)를 만들어 기본 메뉴 자리에 둔다 ──
CAL = C.get("calendar") or {}
if CAL.get("url"):
    menu_name = "축제 캘린더 바로가기"
    menus = wp._req("GET", "/menus?per_page=50&context=edit")
    menu = next((m for m in menus if m.get("name") == menu_name), None)
    if not menu:
        menu = post("/menus", {"name": menu_name, "slug": "festival-calendar-link", "locations": ["primary"]})
        print(f"✅ 메뉴 생성: {menu_name} id={menu['id']}")
    elif "primary" not in (menu.get("locations") or []):
        post(f"/menus/{menu['id']}", {"locations": ["primary"]})
        print("  메뉴를 기본 메뉴 자리에 연결")
    items = wp._req("GET", f"/menu-items?menus={menu['id']}&per_page=50&context=edit")
    want = {"title": "🗓️ 축제 캘린더", "url": CAL["url"], "status": "publish", "menus": menu["id"], "menu_order": 1,
            "classes": ["ef-fc-btn"], "target": "_blank", "xfn": ["noopener"], "attr_title": CAL.get("name", "전국 축제 캘린더")}
    if items:
        post(f"/menu-items/{items[0]['id']}", want)
        print("  메뉴 항목 갱신")
    else:
        it = post("/menu-items", want)
        print(f"✅ 메뉴 항목 생성: id={it['id']}")
