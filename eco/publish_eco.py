#!/usr/bin/env python3
"""eco.happylife9004.com(매일매일e경제) 전용 발행기. 기존 WP_* / FIN_WP_* 자동화와 완전히 분리.

비밀값: ECO_WP_URL, ECO_WP_USER, ECO_WP_APP_PASSWORD
  python eco/publish_eco.py --check        # 로그인만 확인 (글을 만들지 않음)
  python eco/publish_eco.py --dry-run      # 대기열 형식 검사만
  python eco/publish_eco.py                # eco/queue/<날짜>/ 폴더를 모두 발행

대기열 폴더 구성: eco/queue/YYYY-MM-DD/post.html  + card-1.png ... card-N.png
post.html 맨 위: --- 머리말(title, slug, keyword, description, tags(쉼표)) --- 뒤에 HTML 본문.
본문의 이미지 주소는 {{CARD_1}} ... {{CARD_N}} 로 적으면 업로드한 주소로 바뀐다.
같은 slug 글이 이미 있으면 새로 만들지 않는다. 결과는 eco/result/YYYY-MM-DD.json 에 기록.
"""
import base64, csv, datetime as dt, json, os, re, shutil, sys, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUEUE, DONE, RESULT, LOG = HERE / "queue", HERE / "published", HERE / "result", HERE / "log.csv"
CONFIG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
KST = dt.timezone(dt.timedelta(hours=9))


def read_post(path):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", path.read_text(encoding="utf-8"), re.S)
    if not m:
        raise ValueError(f"{path}: 맨 위 --- 머리말이 없습니다")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("title", "slug", "keyword", "description"):
        if not meta.get(k):
            raise ValueError(f"{path}: '{k}' 항목이 필요합니다")
    return meta, m.group(2).strip()


class WP:
    def __init__(self):
        url = os.environ.get("ECO_WP_URL", "").rstrip("/")
        user, pw = os.environ.get("ECO_WP_USER"), os.environ.get("ECO_WP_APP_PASSWORD")
        if not (url and user and pw):
            raise SystemExit("❌ ECO_WP_URL / ECO_WP_USER / ECO_WP_APP_PASSWORD 가 필요합니다")
        self.root = url + "/wp-json"
        tok = base64.b64encode(f"{user}:{pw.replace(' ', '')}".encode()).decode()
        self.h = {"Authorization": f"Basic {tok}", "User-Agent": "eco-autopost/1.0",
                  "Content-Type": "application/json"}

    def req(self, method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        r = urllib.request.Request(self.root + path, data=body, method=method, headers=self.h)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path} → {e.code}: {e.read().decode()[:300]}")

    def upload(self, path, alt, title):
        r = urllib.request.Request(self.root + "/wp/v2/media", data=Path(path).read_bytes(), method="POST",
            headers=dict(self.h, **{"Content-Type": "image/png",
                                    "Content-Disposition": f'attachment; filename="{Path(path).name}"'}))
        try:
            with urllib.request.urlopen(r, timeout=120) as resp:
                media = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"media upload → {e.code}: {e.read().decode()[:300]}")
        self.req("POST", f"/wp/v2/media/{media['id']}", {"alt_text": alt, "title": title})
        return media["id"], media["source_url"]

    def term(self, kind, name, slug=None):
        found = self.req("GET", f"/wp/v2/{kind}?search={urllib.parse.quote(name)}&per_page=50")
        for t in found:
            if t["name"] == name:
                return t["id"]
        body = {"name": name}
        if slug:
            body["slug"] = slug
        return self.req("POST", f"/wp/v2/{kind}", body)["id"]


import urllib.parse  # noqa: E402


DICT_SLUG = "economy-dictionary"
DICT_TITLE = "경제 용어 사전 — 뉴스에 나온 말 쉽게 풀기"

def dictionary(make_public):
    """eco/dictionary/page.html 을 워드프레스 '페이지'로 올린다.
    처음엔 임시글(draft)로 만들고, 이미 있으면 내용만 바꾸고 공개 상태는 그대로 둔다.
    --dictionary-publish 일 때만 공개로 바꾼다."""
    body = (HERE / "dictionary" / "page.html").read_text(encoding="utf-8")
    wp = WP()
    ex = wp.req("GET", f"/wp/v2/pages?slug={DICT_SLUG}&status=draft,publish,pending,private&context=edit")
    data = {"title": DICT_TITLE, "content": body}
    if make_public:
        data["status"] = "publish"
    if ex:
        page = wp.req("POST", f"/wp/v2/pages/{ex[0]['id']}", data)
    else:
        data.setdefault("status", "draft")
        data["slug"] = DICT_SLUG
        page = wp.req("POST", "/wp/v2/pages", data)
    try:
        wp.req("POST", "/rankmath/v1/updateMeta", {"objectID": page["id"], "objectType": "post", "meta": {
            "rank_math_focus_keyword": "경제 용어 사전",
            "rank_math_description": "뉴스에 자주 나오는 경제 용어를 쉬운 말로 풀어 모았어요. CPI, PMI, 기준금리, 사이드카 등 매일매일e경제 카드뉴스에 나온 용어를 한곳에서 확인하세요.",
            "rank_math_title": "경제 용어 사전: 뉴스에 나온 경제 용어 쉽게 풀기"}})
    except Exception as e:
        print(f"  (Rank Math 설정 건너뜀: {e})")
    (HERE / "dictionary" / "page.json").write_text(json.dumps(
        {"id": page["id"], "status": page["status"], "link": page["link"]}, ensure_ascii=False), encoding="utf-8")
    print(f"✅ 용어 사전 페이지 {page['status']} · id={page['id']} · {page['link']}")


def shorten(url, post_id=None):
    """글 주소를 짧게 줄인다(키 필요 없는 무료 서비스). 모두 실패하면 워드프레스 기본 짧은 주소(?p=ID)를 쓴다."""
    import urllib.parse
    q = urllib.parse.quote(url, safe="")
    for api in (f"https://is.gd/create.php?format=simple&url={q}",
                f"https://v.gd/create.php?format=simple&url={q}",
                f"https://tinyurl.com/api-create.php?url={q}"):
        try:
            r = urllib.request.Request(api, headers={"User-Agent": "eco-autopost/1.0"})
            with urllib.request.urlopen(r, timeout=20) as resp:
                t = resp.read().decode().strip()
            if t.startswith("http") and " " not in t and len(t) < len(url):
                return t if t.startswith("http") else "https://" + t
        except Exception as e:
            print(f"  (단축 실패 {api.split('/')[2]}: {e})")
    if post_id:
        base = CONFIG.get("site_url") or os.environ.get("ECO_WP_URL", "").rstrip("/") or "https://eco.happylife9004.com"
        return f"{base}/?p={post_id}"
    return url


def short_for(date):
    f = RESULT / f"{date}.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    if not d.get("short"):
        d["short"] = shorten(d["link"], d.get("id"))
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d["short"]


def main():
    if "--shorten" in sys.argv:  # 예: python eco/publish_eco.py --shorten 2026-10-30  → 짧은 주소 한 줄 출력
        i = sys.argv.index("--shorten")
        print(short_for(sys.argv[i + 1]))
        return
    if "--dictionary" in sys.argv or "--dictionary-publish" in sys.argv:
        dictionary("--dictionary-publish" in sys.argv)
        return
    if "--check" in sys.argv:
        me = WP().req("GET", "/wp/v2/users/me?context=edit")
        print(f"✅ 로그인 성공: {me.get('name')} (글 작성 권한: {'edit_posts' in me.get('capabilities', {})}, "
              f"파일 업로드 권한: {'upload_files' in me.get('capabilities', {})})")
        return
    days = sorted(p for p in QUEUE.iterdir() if p.is_dir())
    if not days:
        print("대기 중인 글이 없습니다. (eco/queue 비어 있음)")
        return
    for d in days:
        read_post(d / "post.html")
        if not sorted(d.glob("card-*.png")):
            raise SystemExit(f"❌ {d.name}: card-N.png 파일이 없습니다")
    if "--dry-run" in sys.argv:
        print(f"형식 검사 통과: {len(days)}건")
        return
    wp = WP()
    for d in days:
        meta, body = read_post(d / "post.html")
        print(f"▶ {d.name} — {meta['title']}")
        ex = wp.req("GET", f"/wp/v2/posts?slug={meta['slug']}&status=draft,publish,future,pending,private&context=edit")
        if ex:
            print(f"  이미 있는 글이라 건너뜀 · id={ex[0]['id']}")
            RESULT.mkdir(exist_ok=True)
            (RESULT / f"{d.name}.json").write_text(json.dumps(
                {"date": d.name, "id": ex[0]["id"], "link": ex[0]["link"], "status": ex[0]["status"],
                 "short": shorten(ex[0]["link"], ex[0]["id"]), "note": "already_exists"}, ensure_ascii=False), encoding="utf-8")
            shutil.rmtree(d)
            continue
        media_ids = {}
        for f in sorted(d.glob("card-*.png"), key=lambda p: int(re.search(r"(\d+)", p.stem).group(1))):
            n = int(re.search(r"(\d+)", f.stem).group(1))
            m = re.search(r'<img[^>]*src="\{\{CARD_%d\}\}"[^>]*alt="([^"]*)"' % n, body) or \
                re.search(r'<img[^>]*alt="([^"]*)"[^>]*src="\{\{CARD_%d\}\}"' % n, body)
            alt = m.group(1) if m else f"{meta['title']} 카드 {n}"
            fname = f"eco-cardnews-{d.name.replace('-', '')}-{n}.png"
            tmp = HERE / fname
            shutil.copy(f, tmp)
            mid, url = wp.upload(tmp, alt, f"매일매일e경제 {d.name} 카드뉴스 {n}")
            tmp.unlink()
            media_ids[n] = mid
            body = body.replace("{{CARD_%d}}" % n, url)
            print(f"  카드 {n} 업로드 완료")
        left = re.findall(r"\{\{CARD_\d+\}\}", body)
        if left:
            raise SystemExit(f"❌ 업로드되지 않은 카드 자리표시자: {left}")
        cat = wp.term("categories", CONFIG["category_name"], CONFIG["category_slug"])
        tags = [wp.term("tags", t.strip()) for t in meta.get("tags", "").split(",") if t.strip()]
        data = {"title": meta["title"], "slug": meta["slug"], "status": CONFIG["post_status"],
                "content": body, "excerpt": meta["description"], "categories": [cat], "tags": tags,
                "featured_media": media_ids[min(media_ids)]}
        post = wp.req("POST", "/wp/v2/posts", data)
        try:
            wp.req("POST", "/rankmath/v1/updateMeta", {"objectID": post["id"], "objectType": "post", "meta": {
                "rank_math_focus_keyword": meta["keyword"], "rank_math_description": meta["description"],
                "rank_math_title": meta.get("seo_title", meta["title"])}})
        except Exception as e:
            print(f"  (Rank Math 메타 저장 실패: {e})")
        print(f"  ✅ {post['status']} · id={post['id']} · {post['link']}")
        RESULT.mkdir(exist_ok=True)
        (RESULT / f"{d.name}.json").write_text(json.dumps(
            {"date": d.name, "id": post["id"], "link": post["link"], "status": post["status"],
             "short": shorten(post["link"], post["id"]), "title": meta["title"]}, ensure_ascii=False), encoding="utf-8")
        DONE.mkdir(exist_ok=True)
        shutil.copy(d / "post.html", DONE / f"{d.name}.html")
        shutil.rmtree(d)
        new = not LOG.exists()
        with LOG.open("a", newline="", encoding="utf-8") as lf:
            w = csv.writer(lf)
            if new:
                w.writerow(["time_kst", "date", "title", "wp_id", "status"])
            w.writerow([dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), d.name, meta["title"], post["id"], post["status"]])


if __name__ == "__main__":
    main()
