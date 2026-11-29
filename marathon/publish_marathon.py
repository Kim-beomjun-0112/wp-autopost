#!/usr/bin/env python3
"""
RUN42195 마라톤 매거진(marathon.happylife9004.com) 발행기

본체는 scripts/publish.py 를 그대로 쓰고, 폴더·설정만 marathon/ 것으로 바꿔 끼운다.
다른 사이트(루트 queue/·festival/·fin/·life/·eco/)는 건드리지 않는다.

사용법 (저장소 맨 위에서)
  python marathon/publish_marathon.py --check            # 대기 글 형식 검사 (접속 없음)
  python marathon/publish_marathon.py --dry-run [--all]  # out/marathon/ 에 미리보기
  python marathon/publish_marathon.py --login            # 로그인·패턴·카테고리만 확인
  python marathon/publish_marathon.py --update all|슬러그,…  # 올린 글 본문을 지금 규칙으로 다시 만들어 덮어쓰기
  python marathon/publish_marathon.py --redo 슬러그,슬러그  # 올린 글을 지우고 대기열로 되돌리기
  python marathon/publish_marathon.py --publish-drafts [슬러그,…]   # 임시글로 올린 글을 공개로 바꾸기(슬러그를 주면 그 글만)
  python marathon/publish_marathon.py --seo-fix          # 이미 올린 글에 SEO 정보 다시 넣기
  python marathon/publish_marathon.py                    # 실제 발행
환경변수
  WP_URL / WP_USER / WP_APP_PASSWORD   마라톤 사이트 접속 정보
  POSTS_PER_RUN, POST_STATUS (draft | publish)

본문 쓰기: 쿠팡 링크는 <a href="coupang:제품 이름">…</a> 로 쓴다. 발행할 때
marathon/links.json 에 그 이름의 파트너스 링크가 있으면 그 주소로, 없으면 쿠팡 검색 주소로 바꾼다.
파트너스 링크가 하나라도 들어간 글에는 대가성 문구가 맨 위에 자동으로 붙는다.
"""
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import publish as P  # noqa: E402

P.QUEUE = HERE / "queue"
P.DONE = HERE / "published"
P.DUP = P.DONE / "_skipped-duplicate"
P.OUT = HERE.parent / "out" / "marathon"
P.LOG = HERE / "log.csv"
P.CONFIG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
os.environ.setdefault("WP_URL", P.CONFIG["site_url"])

if os.environ.get("POSTS_PER_RUN"):
    P.CONFIG["posts_per_run"] = max(1, int(os.environ["POSTS_PER_RUN"]))
if os.environ.get("POST_STATUS") in ("draft", "publish"):
    P.CONFIG["post_status"] = os.environ["POST_STATUS"]

import figures  # noqa: E402
import mdfix  # noqa: E402
import mkit  # noqa: E402

P.make_thumbnail = mkit.make_thumbnail
P.make_screenshot = lambda url, dest: None      # 공식 홈페이지 화면 캡처는 쓰지 않는다.

DISCLOSURE = ('<div class="ap-disclosure" style="margin:0 0 22px;padding:12px 16px;border-radius:12px;'
              'background:#FFF8D6;color:#444;font-size:14px;line-height:1.6">'
              '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</div>')


def load_links():
    p = HERE / "links.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def resolve_coupang(content):
    """coupang:이름 링크를 실제 주소로 바꾼다. (바뀐 본문, 파트너스 링크 포함 여부)"""
    links = load_links()
    partner = False

    def sub(m):
        nonlocal partner
        name = urllib.parse.unquote(m.group(1)).strip()
        url = links.get(name)
        if url and "link.coupang.com" in url:
            partner = True
        else:
            url = "https://www.coupang.com/np/search?q=" + urllib.parse.quote(name)
        return f'href="{url}" target="_blank" rel="sponsored nofollow noopener"'

    new = re.sub(r'href="coupang:([^"]+)"', sub, content)
    return new, partner


_read_post = P.read_post
_style_css = P.style_css
MARATHON_CSS = (
    ".entry-content table th{background:#101012!important;color:#fff!important;font-weight:800}"
    ".entry-content table td{color:#16161a!important;background:#fff!important}"
    ".entry-content p.wp-block-paragraph{text-indent:1em}"
    ".entry-content p[style*='text-align:center'],.entry-content .ap-tip p,.entry-content .ap-warn p,.entry-content figcaption{text-indent:0}"
)
P.style_css = lambda: _style_css() + MARATHON_CSS


def read_post_named(path):
    """대회 글의 '직접 확인해 보세요' 상자에는 카테고리 이름 대신 그 대회 이름이 나오게 한다."""
    meta, body = _read_post(path)
    if mdfix.looks_markdown(body):                      # 마크다운으로 쓴 글이 와도 HTML 로 바꿔 올린다
        body = mdfix.fix_faq(mdfix.md_to_html(body))
    # 표 머리칸(th)의 연한 분홍 배경이 흰 글씨와 겹쳐 안 보이는 문제: 검정 바탕 + 흰 글씨로 고정
    body = re.sub(r'(<th\b[^>]*?style=")([^"]*)(")',
                  lambda m: m.group(1) + re.sub(r"background:#[0-9A-Fa-f]{3,6};?|color:#[0-9A-Fa-f]{3,6};?", "", m.group(2)) + ";background:#101012;color:#fff" + m.group(3), body)
    cat = P.CONFIG["categories"][meta["category"]]
    cat["site_name"] = meta["keyword"] if meta["category"] == "race" else P.CONFIG["site"]["name"]
    body = re.sub(r"\n+(?=<(?:p|h2|h3|div|table|ul|ol|blockquote)\b|<!--CTA-->)", "\n\n", body)
    body = re.sub(r"(<!--CTA-->)\n+", r"\1\n\n", body)
    return meta, re.sub(r"\n{3,}", "\n\n", body).strip()


P.read_post = read_post_named
_build_content = P.build_content


def build_content_marathon(meta, body, shot_url):
    # 글 속 사진·안내 이미지: 실패해도 이미지 없이 글은 만든다
    try:
        body = figures.insert_figures(body, figures.ensure_figures(meta, body, P.WP, P.OUT / meta["slug"]))
    except Exception as e:  # noqa: BLE001
        print("  (이미지 단계 건너뜀)", repr(e)[:200])
    content = _build_content(meta, body, shot_url)
    content, partner = resolve_coupang(content)
    if partner:                                     # 파트너스 링크가 있는 글만 대가성 문구를 맨 위에
        i = content.find("<!-- wp:paragraph")
        box = f"<!-- wp:html -->\n{DISCLOSURE}\n<!-- /wp:html -->\n\n"
        content = content[:i] + box + content[i:] if i >= 0 else box + content
    site = P.CONFIG["site"]
    card = (f"<!-- wp:html -->\n{mkit.run42195_card(site['url'], 'RUN42195에서 전국 대회 일정 보기', '대회 일정·접수 정보는 RUN42195에서 한눈에')}\n<!-- /wp:html -->\n\n")
    mark = "<!-- wp:paragraph -->\n<p>도움이 되셨다면"
    i = content.rfind(mark)
    return content[:i] + card + content[i:] if i >= 0 else content + "\n\n" + card


P.build_content = build_content_marathon
_wp_init = P.WP.__init__


def set_seo(wp, post_id, keyword, description):
    """Rank Math 포커스 키워드·설명 넣기. 실패해도 발행은 계속한다."""
    url = wp.base.replace("/wp/v2", "/rankmath/v1") + "/updateMeta"
    payload = {"objectID": post_id, "objectType": "post",
               "meta": {"rank_math_focus_keyword": keyword, "rank_math_description": description}}
    req = P.urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                   headers=dict(wp.headers, **{"Content-Type": "application/json"}))
    try:
        with P.urllib.request.urlopen(req, timeout=60) as r:
            r.read()
        print(f"  SEO 정보 저장: id={post_id} · 키워드 '{keyword}'")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ SEO 정보 저장 실패(id={post_id}): {str(e)[:200]}")
        return False


_create_post = P.WP.create_post


def create_post_with_seo(self, payload):
    post = _create_post(self, payload)
    m = payload.get("meta") or {}
    if m.get("rank_math_focus_keyword"):
        set_seo(self, post["id"], m["rank_math_focus_keyword"], m.get("rank_math_description", ""))
    return post


P.WP.create_post = create_post_with_seo


def _field(text, key):
    return (re.search(rf"^{key}:\s*(.+)$", text, re.M) or [None, ""])[1].strip().strip('"')


def update_posts(wp, slugs):
    """이미 올린 글의 본문을 저장소 내용과 지금 규칙으로 다시 만들어 덮어쓴다(주소·번호·대표 이미지는 그대로)."""
    n = 0
    for f in sorted(P.DONE.glob("*.html")):
        wid = _field(f.read_text(encoding="utf-8"), "wp_id")
        meta, body = P.read_post(f)
        if not wid or not (slugs == ["all"] or meta["slug"] in slugs):
            continue
        try:
            content = P.build_content(meta, body, None)
            wp._req("POST", f"/posts/{wid}", json.dumps({"content": content, "title": meta["title"]}).encode(),
                    {"Content-Type": "application/json"})
            if meta.get("keyword"):
                set_seo(wp, int(wid), meta["keyword"], meta.get("excerpt", ""))
            n += 1
            print(f"  ✅ 고침: id={wid} · {meta['slug']}")
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️ 고치기 실패(id={wid}, {meta['slug']}): {str(e)[:200]}")
    print(f"고쳐 올린 글: {n}편")


def redo(wp, slugs):
    """이미 올린 글을 지우고 대기열 맨 앞으로 되돌린다."""
    import csv
    for f in sorted(P.DONE.glob("*.html")):
        text = f.read_text(encoding="utf-8")
        slug, wid = _field(text, "slug"), _field(text, "wp_id")
        if slug not in slugs or not wid:
            continue
        try:
            wp._req("DELETE", f"/posts/{wid}?force=true")
            print(f"  삭제: id={wid} ({slug})")
        except RuntimeError as e:
            print(f"  ⚠️ 삭제 실패(id={wid}): {str(e)[:160]}")
            continue
        (P.QUEUE / f.name).write_text(re.sub(r"^wp_id: .*\nwp_status: .*\n", "", text, count=1, flags=re.M), encoding="utf-8")
        f.unlink()
        if P.LOG.exists():
            rows = list(csv.reader(P.LOG.open(encoding="utf-8")))
            keep = [r for r in rows if not (len(r) > 4 and r[1] == f.name and r[4] == wid)]
            with P.LOG.open("w", newline="", encoding="utf-8") as out:
                csv.writer(out).writerows(keep)
        print(f"  대기열로 되돌림: {f.name}")


def seo_fix(wp):
    n = 0
    for f in sorted(P.DONE.glob("*.html")):
        head = f.read_text(encoding="utf-8").split("\n---", 1)[0]
        if _field(head, "wp_id") and _field(head, "keyword"):
            n += set_seo(wp, int(_field(head, "wp_id")), _field(head, "keyword"), _field(head, "excerpt"))
    print(f"SEO 정보 넣은 글: {n}편")


def publish_drafts(wp, only=None):
    """임시글(wp_status: draft)을 공개로 바꾼다. only(슬러그 목록)가 있으면 그 글만. 기록 상태는 'public'(하루 몫 계산에는 안 들어감)."""
    import csv
    done = {}
    for f in sorted(P.DONE.glob("*.html")):
        text = f.read_text(encoding="utf-8")
        wid = _field(text, "wp_id")
        if not wid or not re.search(r"^wp_status:\s*draft$", text, re.M):
            continue
        if only and _field(text, "slug") not in only:
            continue
        try:
            post = wp._req("POST", f"/posts/{wid}", json.dumps({"status": "publish"}).encode(),
                           {"Content-Type": "application/json"})
        except RuntimeError as e:
            print(f"  ⚠️ 공개 실패(id={wid}): {str(e)[:160]}")
            continue
        f.write_text(re.sub(r"^wp_status:\s*draft$", "wp_status: publish", text, count=1, flags=re.M), encoding="utf-8")
        done[(f.name, wid)] = post["link"]
        print(f"  ✅ 공개: id={wid} · {post['link']}")
    if done and P.LOG.exists():
        rows = list(csv.reader(P.LOG.open(encoding="utf-8")))
        for r in rows:
            if len(r) > 6 and (r[1], r[4]) in done:
                r[5], r[6] = "public", done[(r[1], r[4])]
        with P.LOG.open("w", newline="", encoding="utf-8") as out:
            csv.writer(out).writerows(rows)
    print(f"공개로 바꾼 글: {len(done)}편")


def resolve_categories(wp):
    for slug, cat in P.CONFIG["categories"].items():
        found = wp._req("GET", f"/categories?slug={cat.get('archive_slug', slug)}")
        if not found:
            raise SystemExit(f"❌ 사이트에 카테고리 '{slug}' 가 없어요. 먼저 '사이트 초기 정리(setup)'를 실행해 주세요.")
        cat["wp_id"] = found[0]["id"]


def main():
    args = sys.argv[1:]
    P.DONE.mkdir(parents=True, exist_ok=True)
    if "--check" in args or "--dry-run" in args:
        for cat in P.CONFIG["categories"].values():
            cat.setdefault("wp_id", 0)
        for f in sorted(P.QUEUE.glob("*.html")):          # 제목에 포커스 키워드가 없으면 SEO 점수가 깎인다(경고만, 발행은 막지 않음)
            try:
                m, _ = P.read_post(f)
            except BaseException:  # noqa: BLE001
                continue
            if m.get("keyword") and m["keyword"] not in m["title"]:
                print(f"⚠️ {f.name}: 제목에 키워드 '{m['keyword']}' 가 그대로 들어 있지 않아요 — 제목을 고쳐 주세요.")
        return P.main()
    try:
        wp = P.WP()
    except SystemExit as e:
        if str(e) == "NO_SECRETS":
            raise SystemExit("❌ MARATHON_WP_USER / MARATHON_WP_APP_PASSWORD 시크릿이 비어 있어요.")
        raise
    if not wp.base.startswith(P.CONFIG["site_url"]):
        raise SystemExit(f"❌ 접속 주소가 마라톤 사이트가 아니에요: {wp.base}")
    if "--setup" not in args:
        resolve_categories(wp)
    if "--login" in args:
        print("로그인 확인:", wp.me().get("name"))
        print("카테고리:", {k: v["wp_id"] for k, v in P.CONFIG["categories"].items()})
        for title in list(P.AD_PATTERN_TITLES.values()) + [P.STYLE_PATTERN_TITLE]:
            print(f"패턴 {title}:", wp.find_pattern(title) or "없음")
        print("대기 글:", len(list(P.QUEUE.glob('*.html'))), "편")
        return
    if "--update" in args:
        for kind, title in P.AD_PATTERN_TITLES.items():
            P.AD_REFS[kind] = wp.find_pattern(title)
        P.STYLE_REF["id"] = wp.find_pattern(P.STYLE_PATTERN_TITLE)
        if not all(P.AD_REFS.values()):
            raise SystemExit("❌ 광고 패턴을 찾지 못해 고치기를 멈춥니다.")
        return update_posts(wp, [x.strip() for x in args[args.index("--update") + 1].split(",") if x.strip()])
    if "--redo" in args:
        return redo(wp, [x.strip() for x in args[args.index("--redo") + 1].split(",") if x.strip()])
    if "--publish-drafts" in args:
        i = args.index("--publish-drafts")
        only = [x.strip() for x in args[i + 1].split(",") if x.strip()] if len(args) > i + 1 and not args[i + 1].startswith("--") else None
        return publish_drafts(wp, only)
    if "--seo-fix" in args:
        return seo_fix(wp)
    kind = os.environ.get("POST_KIND")
    if kind in ("race", "general"):                       # 자동 발행: 대회 글과 일반 글(러닝화·러닝 이야기)을 번갈아. 해당 종류가 없으면 다른 종류로
        base = P.QUEUE

        class _KindQueue:
            def glob(self, pat):
                fs = sorted(base.glob(pat))
                want = [f for f in fs if ("-race-" in f.name) == (kind == "race")]
                return want or fs
        P.QUEUE = _KindQueue()
    P.main()


if __name__ == "__main__":
    main()
