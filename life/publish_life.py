#!/usr/bin/env python3
"""life.happylife9004.com 전용 자동 발행기 (기존 happylife9004·FIN 자동화와 완전히 분리).

사용 비밀값: LIFE_WP_URL, LIFE_WP_USER, LIFE_WP_APP_PASSWORD
  python life/publish_life.py --check     # 로그인만 확인 (글을 만들지 않음)
  python life/publish_life.py --dry-run   # 대기열 형식 검사만
  python life/publish_life.py             # life/queue 의 맨 앞 글을 올림 (기본: 임시글)
  python life/publish_life.py --update slug1,slug2   # 올라간 글을 life/published 내용으로 다시 덮어씀
  python life/publish_life.py --render 폴더          # 올리지 않고 그림 넣은 본문 미리 만들기

글 파일: life/queue/NNN-slug.html  맨 위에 --- 머리말(title, slug, keyword, description, category) 후 HTML 본문.
category 는 admin / saving / welfare / season 중 하나.
이미 같은 slug 글이 있으면 새로 만들지 않는다.
"""
import base64, csv, datetime as dt, json, os, re, sys, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent
QUEUE, DONE, LOG = HERE / "queue", HERE / "published", HERE / "log.csv"
CONFIG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
KST = dt.timezone(dt.timedelta(hours=9))


def read_post(path):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", path.read_text(encoding="utf-8"), re.S)
    if not m:
        raise ValueError(f"{path.name}: 맨 위 --- 머리말이 없습니다")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("title", "slug", "keyword", "description", "category"):
        if not meta.get(k):
            raise ValueError(f"{path.name}: '{k}' 항목이 필요합니다")
    if meta["category"] not in CONFIG["categories"]:
        raise ValueError(f"{path.name}: category 는 {list(CONFIG['categories'])} 중 하나여야 합니다")
    body = m.group(2).strip()
    # 소제목 앞 번호("1. ") 자동 제거 (사이트 디자인 규칙)
    body = re.sub(r"(<h[23][^>]*>)\s*\d+\.\s*", r"\1", body)
    return meta, body


FONTS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
         "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"]


def make_thumb(title, dest, category=None):
    """대표 이미지(1200x630) 생성. 한글 폰트가 없거나 Pillow가 없으면 None."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    fp = next((f for f in FONTS if os.path.exists(f)), None)
    if not fp:
        return None
    font = lambda n: ImageFont.truetype(fp, n, index=1)
    W, H = 1200, 630
    base, dark = tuple(CONFIG["thumb_base"]), tuple(CONFIG["thumb_dark"])
    if category:
        import cards
        _bg, _mid, dark, base = cards.PAL[category]   # 주제 색: 진한 바탕 + 더 진한 그림자
    light = tuple(min(255, c + 40) for c in base)
    img = Image.new("RGB", (W, H), base)
    px = img.load()
    for y in range(H):
        for x in range(W):
            t = x / W * 0.6 + y / H * 0.4
            px[x, y] = tuple(int(base[i] * (1 - t) + dark[i] * t) for i in range(3))
    d = ImageDraw.Draw(img)
    d.ellipse((W - 330, -170, W + 170, 330), fill=light)
    d.ellipse((W - 160, H - 150, W + 60, H + 70), fill=dark)
    L, R, T, B = 110, W - 110, 110, H - 110
    fb = font(32)
    label = CONFIG["site_label"]
    bw = d.textlength(label, font=fb) + 44
    d.rounded_rectangle((L, T, L + bw, T + 54), radius=27, fill=(255, 255, 255))
    d.text((L + 22, T + 5), label, font=fb, fill=base)
    size = 66
    while size > 34:
        f = font(size)
        lines, cur = [], ""
        for w in title.split(" "):
            test = (cur + " " + w).strip()
            if d.textlength(test, font=f) <= R - L:
                cur = test
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= 4 and T + 54 + 30 + len(lines) * size * 1.3 <= B:
            break
        size -= 3
    y = T + 54 + 30
    for ln in lines:
        d.text((L, y), ln, font=f, fill=(255, 255, 255))
        y += size * 1.3
    img.save(dest, "PNG", optimize=True)
    return dest


def decorate(body, meta, put):
    """본문 꾸미기: 형광펜을 주제 색으로, 정보 카드(요약·핵심 한 줄·순서)를 그려 제자리에 넣는다.
    put(path, alt) → 그림 주소(URL). 실패하면 원래 본문을 그대로 돌려준다."""
    import cards, tempfile
    from PIL import Image
    cat = meta["category"]
    body = body.replace('<strong class="hl">',
                        f'<strong class="hl" style="background:linear-gradient(transparent 45%,{cards.hl_color(cat)} 45%); box-shadow:none;">')
    made = cards.build_cards(body, cat, meta["keyword"], tempfile.mkdtemp(prefix="lifecards-"), meta["slug"])

    def fig(path, alt):
        w, h = Image.open(path).size
        return (f'<figure style="margin:26px 0; text-align:center;"><img src="{put(path, alt)}" alt="{alt}" '
                f'width="{w}" height="{h}" loading="lazy" style="max-width:100%; height:auto; border-radius:14px;"></figure>\n')

    n = 0
    for kind, anchor, path, alt in made:
        if kind == "summary":      # 글자 요약 상자를 그림으로 바꾼다(내용이 같아 둘 다 두면 겹침)
            m = re.search(r'<div style="[^"]*">\s*<p[^>]*>한눈에 보는 핵심</p>.*?</ul>\s*</div>\n?', body, re.S)
            if m:
                items = " / ".join(re.sub(r"<[^>]+>", "", li).strip() for li in re.findall(r"<li>(.*?)</li>", m.group(0), re.S))
                body = body[:m.start()] + fig(path, f"{alt}: {items}"[:300].replace('"', "'")) + body[m.end():]; n += 1
        elif anchor in body:
            i = body.index(anchor) + len(anchor)
            if kind == "quote":    # 소제목 바로 뒤(카드 문장 주석이 있으면 그 뒤)
                c = re.match(r"\s*<!--\s*카드:.*?-->\n?", body[i:], re.S)
                i += c.end() if c else 0
            body = body[:i] + "\n" + fig(path, alt) + body[i:]; n += 1
    print(f"  본문 그림 {n}장")
    return body


class WP:
    def __init__(self):
        url = os.environ.get("LIFE_WP_URL", "").rstrip("/")
        user, pw = os.environ.get("LIFE_WP_USER"), os.environ.get("LIFE_WP_APP_PASSWORD")
        if not (url and user and pw):
            raise SystemExit("❌ LIFE_WP_URL / LIFE_WP_USER / LIFE_WP_APP_PASSWORD 가 필요합니다")
        self.root = url + "/wp-json"
        tok = base64.b64encode(f"{user}:{pw.replace(' ', '')}".encode()).decode()
        self.h = {"Authorization": f"Basic {tok}", "User-Agent": "life-autopost/1.0",
                  "Content-Type": "application/json"}

    def upload(self, path, alt):
        r = urllib.request.Request(self.root + "/wp/v2/media", data=Path(path).read_bytes(), method="POST",
            headers=dict(self.h, **{"Content-Type": "image/png",
                                    "Content-Disposition": f'attachment; filename="{Path(path).name}"'}))
        with urllib.request.urlopen(r, timeout=90) as resp:
            media = json.loads(resp.read().decode())
        self.req("POST", f"/wp/v2/media/{media['id']}", {"alt_text": alt})
        self.last_url = media.get("source_url", "")
        return media["id"]

    def req(self, method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        r = urllib.request.Request(self.root + path, data=body, method=method, headers=self.h)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path} → {e.code}: {e.read().decode()[:300]}")


def build_post(wp, meta, body):
    """제목·본문(그림 포함)·카테고리·대표 이미지를 갖춘 글 데이터를 만든다."""
    def put(path, alt):
        wp.upload(path, alt)
        return wp.last_url
    try:
        body = decorate(body, meta, put)
    except Exception as e:
        print(f"  (본문 그림 건너뜀: {e})")
    data = {"title": meta["title"], "slug": meta["slug"],
            "content": "<!-- wp:html -->\n" + body + "\n<!-- /wp:html -->"}
    cats = wp.req("GET", f"/wp/v2/categories?slug={meta['category']}")
    if not cats:
        raise RuntimeError(f"카테고리 '{meta['category']}' 가 사이트에 없습니다")
    data["categories"] = [cats[0]["id"]]
    try:
        img = make_thumb(meta["title"], HERE / f"{meta['slug']}-thumb.png", meta["category"])
        if img:
            data["featured_media"] = wp.upload(img, f"{meta['keyword']} - {meta['title']}")
            print("  대표 이미지 업로드 완료")
            Path(img).unlink()
    except Exception as e:
        print(f"  (대표 이미지 건너뜀: {e})")
    return data


def main():
    if "--check" in sys.argv:
        me = WP().req("GET", "/wp/v2/users/me?context=edit")
        print(f"✅ 로그인 성공: {me.get('name')} (글 작성 권한: {'edit_posts' in me.get('capabilities', {})})")
        return
    if "--publish-drafts" in sys.argv:
        slugs = sys.argv[sys.argv.index("--publish-drafts") + 1].split(",")
        wp = WP()
        for sl in [x.strip() for x in slugs if x.strip()]:
            ex = wp.req("GET", f"/wp/v2/posts?slug={sl}&status=draft&context=edit")
            if not ex:
                print(f"  임시글 없음(건너뜀): {sl}")
                continue
            r = wp.req("POST", f"/wp/v2/posts/{ex[0]['id']}", {"status": "publish"})
            print(f"  ✅ 공개: {sl} · id={r['id']} · {r['status']}")
        return
    if "--update" in sys.argv:      # 이미 올라간 글을 life/published 의 파일 내용으로 다시 덮어쓴다(상태는 그대로)
        slugs = [x.strip() for x in sys.argv[sys.argv.index("--update") + 1].split(",") if x.strip()]
        wp = WP()
        for f in sorted(DONE.glob("*.html")):
            meta, body = read_post(f)
            if meta["slug"] not in slugs:
                continue
            ex = wp.req("GET", f"/wp/v2/posts?slug={meta['slug']}&status=draft,publish,future,pending,private&context=edit")
            if not ex:
                print(f"  사이트에 없는 글(건너뜀): {meta['slug']}")
                continue
            print(f"▶ 고쳐 올리기 {f.name} — {meta['title']}")
            old = ex[0].get("featured_media")
            data = build_post(wp, meta, body)
            r = wp.req("POST", f"/wp/v2/posts/{ex[0]['id']}", data)
            try:
                wp.req("POST", "/rankmath/v1/updateMeta", {"objectID": r["id"], "objectType": "post", "meta": {
                    "rank_math_focus_keyword": meta["keyword"], "rank_math_description": meta["description"]}})
            except Exception as e:
                print(f"  (Rank Math 메타 저장 실패: {e})")
            if old and data.get("featured_media") and old != data["featured_media"]:
                try:
                    wp.req("DELETE", f"/wp/v2/media/{old}?force=true")
                except Exception as e:
                    print(f"  (예전 대표 이미지 삭제 실패: {e})")
            print(f"  ✅ {r['status']} · id={r['id']}")
        return
    if "--render" in sys.argv:      # 사이트에 올리지 않고, 그림까지 넣은 본문을 폴더에 만들어 본다(미리보기용)
        out = Path(sys.argv[sys.argv.index("--render") + 1]); out.mkdir(parents=True, exist_ok=True)
        import shutil
        for f in sorted(list(DONE.glob("*.html")) + list(QUEUE.glob("*.html"))):
            meta, body = read_post(f)
            def put(path, alt, out=out):
                shutil.copy(path, out / Path(path).name); return Path(path).name
            (out / f"{meta['slug']}.html").write_text(decorate(body, meta, put), encoding="utf-8")
            make_thumb(meta["title"], out / f"{meta['slug']}-thumb.png", meta["category"])
        return
    files = sorted(QUEUE.glob("*.html"))
    if not files:
        print("대기 중인 글이 없습니다. (life/queue 비어 있음)")
        return
    for f in files:
        read_post(f)
    if "--dry-run" in sys.argv:
        print(f"형식 검사 통과: {len(files)}편")
        return
    wp = WP()
    for f in files[:CONFIG["posts_per_run"]]:
        meta, body = read_post(f)
        print(f"▶ {f.name} — {meta['title']}")
        ex = wp.req("GET", f"/wp/v2/posts?slug={meta['slug']}&status=draft,publish,future,pending,private&context=edit")
        if ex:
            # 이미 올라간 글(예: 직전 실행이 중간에 실패해 기록만 빠진 경우) → 올리지 않고 발행 완료로 정리해 대기열이 막히지 않게 한다
            print(f"  이미 있는 글이라 올리지 않고 발행 완료로 정리 · id={ex[0]['id']}")
            post = {"id": ex[0]["id"], "status": ex[0].get("status", "publish")}
        else:
            data = build_post(wp, meta, body)
            data["status"] = CONFIG["post_status"]
            post = wp.req("POST", "/wp/v2/posts", data)
            try:
                wp.req("POST", "/rankmath/v1/updateMeta", {"objectID": post["id"], "objectType": "post", "meta": {
                    "rank_math_focus_keyword": meta["keyword"], "rank_math_description": meta["description"]}})
            except Exception as e:
                print(f"  (Rank Math 메타 저장 실패: {e})")
            print(f"  ✅ {post['status']} · id={post['id']}")
        DONE.mkdir(exist_ok=True)
        (DONE / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        f.unlink()
        new = not LOG.exists()
        with LOG.open("a", newline="", encoding="utf-8") as lf:
            w = csv.writer(lf)
            if new:
                w.writerow(["time_kst", "file", "title", "wp_id", "status"])
            w.writerow([dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), f.name, meta["title"], post["id"], post["status"]])


if __name__ == "__main__":
    main()
