#!/usr/bin/env python3
"""RUN42195 마라톤 매거진 초기 정리 — 여러 번 돌려도 안전.
사이트 제목·한 줄 소개, 카테고리 생성, 샘플 글/페이지 삭제,
글 꾸미기 패턴(autopost-style)과 광고 패턴 2개(광고 정보가 config 에 있을 때만) 생성."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_marathon  # noqa: F401,E402  (경로·설정을 마라톤 사이트로 바꿔 끼움)
from publish_marathon import P  # noqa: E402

J = {"Content-Type": "application/json"}
wp = P.WP()
C = P.CONFIG
if not wp.base.startswith(C["site_url"]):
    raise SystemExit(f"❌ 접속 주소가 마라톤 사이트가 아니에요: {wp.base}")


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
        if (kind == "posts" and title in ("안녕하세요!", "Hello world!")) or (kind == "pages" and title in ("예제 페이지", "Sample Page", "개인정보처리방침")):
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

# ---- 사이트 아이콘(파비콘)과 기본 공유(OG) 이미지: 한 번 올려 두고 기록(images/brand.json)
import tempfile
import make_brand  # noqa: E402
reg_p = Path(__file__).resolve().parent.parent / "images" / "brand.json"
reg = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.exists() else {}
tmp = Path(tempfile.mkdtemp())
make_brand.icon_shape(512).save(tmp / "run42195-site-icon.png")
make_brand.make_og(tmp / "run42195-og-default.png")
if "icon_id" not in reg:
    mid, url = wp.upload(tmp / "run42195-site-icon.png", "run-42195 사이트 아이콘")
    reg["icon_id"], reg["icon_url"] = mid, url
if "og_url" not in reg:
    mid, url = wp.upload(tmp / "run42195-og-default.png", "run-42195 마라톤 매거진 대표 이미지")
    reg["og_id"], reg["og_url"] = mid, url
post("/settings", {"site_icon": reg["icon_id"]})
reg_p.parent.mkdir(exist_ok=True)
reg_p.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"✅ 사이트 아이콘 id={reg['icon_id']} / 기본 공유 이미지: {reg['og_url']}")

# ---- 상단 카테고리 메뉴(제목 줄 오른쪽): 전체 글 + 카테고리 3개. 여러 번 돌려도 같은 결과
MENU_NAME = "카테고리"
menus = wp._req("GET", "/menus?per_page=100&context=edit")
menu = next((m for m in menus if m["name"] == MENU_NAME), None)
if menu is None:
    menu = post("/menus", {"name": MENU_NAME})
    print(f"✅ 메뉴 생성: {MENU_NAME} id={menu['id']}")
for it in wp._req("GET", f"/menu-items?menus={menu['id']}&per_page=100&context=edit"):
    wp._req("DELETE", f"/menu-items/{it['id']}?force=true")
order = 1
post("/menu-items", {"title": "전체 글", "url": C["site_url"].rstrip("/") + "/", "type": "custom", "status": "publish",
                      "menus": menu["id"], "menu_order": order})
for slug, cat in C["categories"].items():
    order += 1
    cid = wp._req("GET", f"/categories?slug={slug}")[0]["id"]
    post("/menu-items", {"title": cat["label"], "type": "taxonomy", "object": "category", "object_id": cid,
                          "status": "publish", "menus": menu["id"], "menu_order": order})
post(f"/menus/{menu['id']}", {"locations": ["primary"]})
print(f"✅ 메뉴 연결: 전체 글 + 카테고리 {len(C['categories'])}개 → 기본 메뉴 자리")
print("끝.")
