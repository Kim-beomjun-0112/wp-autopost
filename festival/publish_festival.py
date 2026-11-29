#!/usr/bin/env python3
"""
매일매일e축제(festival.happylife9004.com) 발행기

본체는 scripts/publish.py 를 그대로 쓰고, 폴더·설정만 festival/ 것으로 바꿔 끼운다.
happylife9004.com 쪽 queue/·published/·log.csv·config.json 은 건드리지 않는다.

사용법 (저장소 맨 위에서)
  python festival/publish_festival.py --check            # 대기 글 형식 검사 (접속 없음)
  python festival/publish_festival.py --dry-run [--all]  # out/festival/ 에 미리보기
  python festival/publish_festival.py --login            # 로그인·패턴·카테고리만 확인
  python festival/publish_festival.py --update all|슬러그,…  # 올린 글 본문을 지금 규칙으로 다시 만들어 덮어쓰기
  python festival/publish_festival.py --redo 슬러그,슬러그  # 올린 글을 지우고 대기열로 되돌리기
  python festival/publish_festival.py --publish-drafts   # 임시글로 올린 글을 공개로 바꾸기
  python festival/publish_festival.py --seo-fix          # 이미 올린 글(festival/published)에 SEO 정보 다시 넣기
  python festival/publish_festival.py                    # 실제 발행
환경변수
  WP_URL / WP_USER / WP_APP_PASSWORD   축제 사이트 접속 정보
  POSTS_PER_RUN   이번 실행에 올릴 편수 (없으면 config 값)
  POST_STATUS     draft | publish (없으면 config 값)
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import publish as P  # noqa: E402

P.QUEUE = HERE / "queue"
P.DONE = HERE / "published"
P.DUP = P.DONE / "_skipped-duplicate"
P.OUT = HERE.parent / "out" / "festival"
P.LOG = HERE / "log.csv"
P.CONFIG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
os.environ.setdefault("WP_URL", P.CONFIG["site_url"])

if os.environ.get("POSTS_PER_RUN"):
    P.CONFIG["posts_per_run"] = max(1, int(os.environ["POSTS_PER_RUN"]))
if os.environ.get("POST_STATUS") in ("draft", "publish"):
    P.CONFIG["post_status"] = os.environ["POST_STATUS"]


def set_seo(wp, post_id, keyword, description):
    """Rank Math 포커스 키워드·설명 넣기. 이 사이트는 글 저장 때 함께 보내는 meta 를 받지 않아서
    Rank Math 전용 주소로 따로 보낸다. 실패해도 발행은 계속한다."""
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

# ── 그림: 대표 이미지는 오색 깃발 카드로, 본문에는 축제 사진 1장 ──
import festkit  # noqa: E402

P.make_thumbnail = festkit.make_thumbnail
# 공식 홈페이지 화면 캡처는 쓰지 않는다. 팝업·접속 차단 화면이 그대로 찍혀 글에 들어간 적이 있어서다.
P.make_screenshot = lambda url, dest: None
_read_post = P.read_post


def read_post_named(path):
    """'직접 확인해 보세요' 상자에 카테고리 이름(전국축제) 대신 그 축제 이름이 나오게 한다."""
    meta, body = _read_post(path)
    P.CONFIG["categories"][meta["category"]]["site_name"] = meta["keyword"]
    # 문단 사이에 빈 줄이 없는 글은 본문 전체가 한 덩어리로 처리되어 광고·사진·버튼 자리를 못 잡는다.
    # 문단·소제목·표·목록 앞에 빈 줄을 넣어 덩어리를 나눠 준다.
    import re
    body = re.sub(r"\n+(?=<(?:p|h2|h3|div|table|ul|ol|blockquote)\b|<!--CTA-->)", "\n\n", body)
    body = re.sub(r"(<!--CTA-->)\n+", r"\1\n\n", body)
    return meta, re.sub(r"\n{3,}", "\n\n", body).strip()


P.read_post = read_post_named
_build_content = P.build_content
_wp_init = P.WP.__init__
_LIVE = {}


def _remember_wp(self):
    _wp_init(self)
    _LIVE["wp"] = self


P.WP.__init__ = _remember_wp


_CAL_OK = {}


def calendar_for(meta):
    """(주소, 버튼에 쓸 이름). 아직 안 끝난 축제는 그 달의 캘린더 쪽(예: /2026/10/)으로 보낸다.
    날짜가 없거나, 이미 끝났거나, 그 달 쪽이 열리지 않으면 캘린더 첫 화면으로 보낸다."""
    import datetime as dt
    cal = P.CONFIG.get("calendar") or {}
    base, name = cal.get("url", ""), cal.get("name", "전국 축제 캘린더")
    try:
        start = dt.date.fromisoformat(meta["date_start"])
        end = dt.date.fromisoformat(meta.get("date_end") or meta["date_start"])
    except (KeyError, ValueError):
        return base, name
    if not base or end < dt.datetime.now(P.KST).date():
        return base, name
    url = f"{base.rstrip('/')}/{start.year}/{start.month:02d}/"
    if url not in _CAL_OK:
        try:
            req = P.urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (efestival)"})
            with P.urllib.request.urlopen(req, timeout=20) as r:
                _CAL_OK[url] = r.status == 200
        except Exception:  # noqa: BLE001
            _CAL_OK[url] = False
    return (url, f"{start.month}월 축제 캘린더") if _CAL_OK[url] else (base, name)


def build_content_with_photo(meta, body, shot_url):
    work = P.OUT / meta["slug"]
    alt = f"{meta['keyword']} 사진"
    wants_photo = bool(meta.get("photo_url") or meta.get("photo_query") or os.environ.get("TOURAPI_KEY"))
    if wants_photo and meta.get("_photo_src"):      # 고쳐 올릴 때: 이미 올라가 있는 사진을 그대로 쓴다
        credit = meta.get("photo_credit") if meta.get("photo_url") else "참고 사진 (실제 축제 현장과 다를 수 있어요)"
        body = festkit.insert_photo(body, festkit.photo_figure(meta["_photo_src"], alt, credit or "사진: 한국관광공사"))
    elif wants_photo:
        work.mkdir(parents=True, exist_ok=True)
        got = festkit.fetch_photo(meta, work)
        if got:
            path, credit = got
            try:
                src = _LIVE["wp"].upload(path, alt)[1] if _LIVE.get("wp") else path.name
                body = festkit.insert_photo(body, festkit.photo_figure(src, alt, credit))
                print(f"  🖼️ 본문 사진: {credit}")
            except Exception as e:  # noqa: BLE001
                print("  (본문 사진 올리기 실패, 사진 없이 진행)", str(e)[:120])
    cal = P.CONFIG.get("calendar") or {}
    cal_url, cal_name = calendar_for(meta)
    if cal.get("url"):
        body = festkit.insert_banner(body, festkit.calendar_banner(cal_url, cal_name))
    content = _build_content(meta, body, shot_url)
    if cal.get("url"):
        # 글 끝: (공식 홈페이지 버튼) → 캘린더 상자 → "다른 글" 문단 → 하단 광고. 광고와 붙지 않게 문단 앞에 둔다.
        card = f"<!-- wp:html -->\n{festkit.calendar_card(cal_url, cal_name)}\n<!-- /wp:html -->\n\n"
        mark = "<!-- wp:paragraph -->\n<p>도움이 되셨다면"
        i = content.rfind(mark)
        content = content[:i] + card + content[i:] if i >= 0 else content + "\n\n" + card
    return content


P.build_content = build_content_with_photo


def update_posts(wp, slugs):
    """이미 올린 글의 본문을 저장소 내용과 지금 규칙으로 다시 만들어 덮어쓴다(주소·번호·대표 이미지는 그대로).
    slugs 가 ['all'] 이면 festival/published 의 모든 글."""
    import re
    n = 0
    for f in sorted(P.DONE.glob("*.html")):
        text = f.read_text(encoding="utf-8")
        wid = (re.search(r"^wp_id:\s*(\d+)$", text, re.M) or [None, ""])[1]
        meta, body = P.read_post(f)
        if not wid or not (slugs == ["all"] or meta["slug"] in slugs):
            continue
        try:
            cur = wp._req("GET", f"/posts/{wid}?context=edit&_fields=id,content,link")
            m = re.search(r'class="ef-photo"[^>]*>\s*<img src="([^"]+)"', cur["content"]["raw"])
            stock = "참고 사진" in cur["content"]["raw"] and os.environ.get("TOURAPI_KEY")   # 소재 사진이면 공식 사진을 다시 찾아본다
            if m and not stock:
                meta["_photo_src"] = m.group(1)
            content = P.build_content(meta, body, None)
            wp._req("POST", f"/posts/{wid}", json.dumps({"content": content}).encode(), {"Content-Type": "application/json"})
            n += 1
            print(f"  ✅ 고침: id={wid} · {cur['link']}")
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️ 고치기 실패(id={wid}, {meta['slug']}): {str(e)[:200]}")
    print(f"고쳐 올린 글: {n}편")


def redo(wp, slugs):
    """이미 올린 글을 지우고 대기열 맨 앞으로 되돌린다(시험 글 다시 올릴 때). 휴지통을 거치지 않고 바로 지운다."""
    import csv
    import re
    for f in sorted(P.DONE.glob("*.html")):
        text = f.read_text(encoding="utf-8")
        slug = (re.search(r"^slug:\s*(.+)$", text, re.M) or [None, ""])[1].strip()
        wid = (re.search(r"^wp_id:\s*(\d+)$", text, re.M) or [None, ""])[1]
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
    """festival/published 의 글(wp_id 가 적힌 것)에 SEO 정보를 다시 넣는다."""
    import re
    n = 0
    for f in sorted(P.DONE.glob("*.html")):
        head = f.read_text(encoding="utf-8").split("\n---", 1)[0]
        get = lambda k: (re.search(rf"^{k}:\s*(.+)$", head, re.M) or [None, ""])[1].strip().strip('"')
        if get("wp_id") and get("keyword"):
            n += set_seo(wp, int(get("wp_id")), get("keyword"), get("excerpt"))
    print(f"SEO 정보 넣은 글: {n}편")


def publish_drafts(wp):
    """festival/published 중 임시글(wp_status: draft)을 공개로 바꾼다.
    기록의 상태는 'public' 으로 적어, 하루 몫을 세는 자동 발행 계산에는 들어가지 않게 한다."""
    import csv
    import re
    done = {}
    for f in sorted(P.DONE.glob("*.html")):
        text = f.read_text(encoding="utf-8")
        wid = (re.search(r"^wp_id:\s*(\d+)$", text, re.M) or [None, ""])[1]
        if not wid or not re.search(r"^wp_status:\s*draft$", text, re.M):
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
    """카테고리 번호(wp_id)를 사이트에서 슬러그로 찾아 채운다. 없으면 멈춘다."""
    for slug, cat in P.CONFIG["categories"].items():
        found = wp._req("GET", f"/categories?slug={cat.get('archive_slug', slug)}")
        if not found:
            raise SystemExit(f"❌ 사이트에 카테고리 '{slug}' 가 없어요. 먼저 '축제 사이트 초기 정리'를 실행해 주세요.")
        cat["wp_id"] = found[0]["id"]


def main():
    args = sys.argv[1:]
    offline = "--check" in args or "--dry-run" in args
    P.DONE.mkdir(parents=True, exist_ok=True)
    if offline:
        for cat in P.CONFIG["categories"].values():
            cat.setdefault("wp_id", 0)
        return P.main()
    try:
        wp = P.WP()
    except SystemExit as e:
        if str(e) == "NO_SECRETS":
            raise SystemExit("❌ FESTIVAL_WP_USER / FESTIVAL_WP_APP_PASSWORD 시크릿이 비어 있어요.")
        raise
    if not wp.base.startswith(P.CONFIG["site_url"]):
        raise SystemExit(f"❌ 접속 주소가 축제 사이트가 아니에요: {wp.base}")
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
        return publish_drafts(wp)
    if "--seo-fix" in args:
        return seo_fix(wp)
    P.main()


if __name__ == "__main__":
    main()
