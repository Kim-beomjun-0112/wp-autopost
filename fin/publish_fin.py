#!/usr/bin/env python3
"""fin.happylife9004.com 전용 자동 발행기 (기존 happylife9004 자동화와 완전히 분리).

사용 비밀값: FIN_WP_URL, FIN_WP_USER, FIN_WP_APP_PASSWORD
  python fin/publish_fin.py --check     # 로그인만 확인 (글을 만들지 않음)
  python fin/publish_fin.py --dry-run   # 대기열 형식 검사만
  python fin/publish_fin.py             # fin/queue 의 맨 앞 글을 올림 (기본: 임시글)

글 파일: fin/queue/NNN-slug.html  맨 위에 --- 머리말(title, slug, keyword, description) 후 HTML 본문.
이미 같은 slug 글이 있으면 새로 만들지 않는다.
"""
import base64, csv, datetime as dt, json, os, re, sys, urllib.error, urllib.request
from pathlib import Path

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
    for k in ("title", "slug", "keyword", "description"):
        if not meta.get(k):
            raise ValueError(f"{path.name}: '{k}' 항목이 필요합니다")
    body = m.group(2).strip()
    # 소제목 앞 번호("1. ") 자동 제거 (사이트 디자인 규칙)
    body = re.sub(r"(<h[23][^>]*>)\s*\d+\.\s*", r"\1", body)
    return meta, body


FONTS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
         "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"]


def make_thumb(title, dest):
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
    base, dark = (255, 146, 68), (196, 88, 22)
    img = Image.new("RGB", (W, H), base)
    px = img.load()
    for y in range(H):
        for x in range(W):
            t = x / W * 0.6 + y / H * 0.4
            px[x, y] = tuple(int(base[i] * (1 - t) + dark[i] * t) for i in range(3))
    d = ImageDraw.Draw(img)
    d.ellipse((W - 330, -170, W + 170, 330), fill=(255, 168, 105))
    d.ellipse((W - 160, H - 150, W + 60, H + 70), fill=(214, 108, 40))
    L, R, T, B = 110, W - 110, 110, H - 110
    fb = font(32)
    label = "FIN 경제 정보"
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


def pick_category(slug):
    """슬러그로 카테고리 슬러그를 고른다 (rate-loan / tax / pension / fx-invest)."""
    if re.search(r"yen|dollar|exchange|usd|krw|overseas|fx", slug):
        return "fx-invest"
    if re.search(r"deposit|mpc|base-rate|stress-dsr|loan-interest|prepayment|variable-fixed|fomc", slug):
        return "rate-loan"
    if re.search(r"pension|irp|retire|isa-", slug):
        return "pension"
    if re.search(r"deduction|credit|yearend|tax|donation|insurance|dependent", slug):
        return "tax"
    if re.search(r"rate|loan|dsr|mortgage|interest|saving|bank", slug):
        return "rate-loan"
    return "tax"


class WP:
    def __init__(self):
        url = os.environ.get("FIN_WP_URL", "").rstrip("/")
        user, pw = os.environ.get("FIN_WP_USER"), os.environ.get("FIN_WP_APP_PASSWORD")
        if not (url and user and pw):
            raise SystemExit("❌ FIN_WP_URL / FIN_WP_USER / FIN_WP_APP_PASSWORD 가 필요합니다")
        self.root = url + "/wp-json"
        tok = base64.b64encode(f"{user}:{pw.replace(' ', '')}".encode()).decode()
        self.h = {"Authorization": f"Basic {tok}", "User-Agent": "fin-autopost/1.0",
                  "Content-Type": "application/json"}

    def upload(self, path, alt):
        r = urllib.request.Request(self.root + "/wp/v2/media", data=Path(path).read_bytes(), method="POST",
            headers=dict(self.h, **{"Content-Type": "image/png",
                                    "Content-Disposition": f'attachment; filename="{Path(path).name}"'}))
        with urllib.request.urlopen(r, timeout=90) as resp:
            media = json.loads(resp.read().decode())
        self.req("POST", f"/wp/v2/media/{media['id']}", {"alt_text": alt})
        return media["id"]

    def req(self, method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        r = urllib.request.Request(self.root + path, data=body, method=method, headers=self.h)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path} → {e.code}: {e.read().decode()[:300]}")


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
    files = sorted(QUEUE.glob("*.html"))
    if not files:
        print("대기 중인 글이 없습니다. (fin/queue 비어 있음)")
        return
    for f in files:
        read_post(f)
    if "--dry-run" in sys.argv:
        print(f"형식 검사 통과: {len(files)}편")
        return
    wp = WP()
    for f in files[:int(os.environ.get("FIN_COUNT") or CONFIG["posts_per_run"])]:
        meta, body = read_post(f)
        print(f"▶ {f.name} — {meta['title']}")
        ex = wp.req("GET", f"/wp/v2/posts?slug={meta['slug']}&status=draft,publish,future,pending,private&context=edit")
        if ex:
            print(f"  이미 있는 글이라 건너뜀 · id={ex[0]['id']}")
            continue
        data = {"title": meta["title"], "slug": meta["slug"], "status": CONFIG["post_status"],
                "content": "<!-- wp:html -->\n" + body + "\n<!-- /wp:html -->"}
        try:
            cats = {c["slug"]: c["id"] for c in wp.req("GET", "/wp/v2/categories?per_page=50&_fields=id,slug")}
            cid = cats.get(pick_category(meta["slug"]))
            if cid:
                data["categories"] = [cid]
        except Exception as e:
            print(f"  (카테고리 건너뜀: {e})")
        try:
            img = make_thumb(meta["title"], HERE / f"{meta['slug']}-thumb.png")
            if img:
                data["featured_media"] = wp.upload(img, f"{meta['keyword']} - {meta['title']}")
                print("  대표 이미지 업로드 완료")
                Path(img).unlink()
        except Exception as e:
            print(f"  (대표 이미지 건너뜀: {e})")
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
