#!/usr/bin/env python3
"""
워드프레스 자동 발행기

queue/ 폴더에서 가장 앞 순번의 글 1편을 꺼내
  1) 대표 이미지(썸네일) 생성
  2) 연결 사이트 화면 캡처
  3) 광고(상단·중단·하단) + 이동 버튼 삽입
  4) 워드프레스 REST API로 발행(임시글/공개)
  5) 발행된 글을 published/ 로 옮기고 log.csv 기록

사용법
  python scripts/publish.py            # 실제 발행 (WP_URL, WP_USER, WP_APP_PASSWORD 환경변수 필요)
  python scripts/publish.py --dry-run  # 발행하지 않고 out/ 에 미리보기 HTML·이미지 생성
  python scripts/publish.py --dry-run --all   # 대기 중인 모든 글 미리보기
"""
import base64
import csv
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import textwrap
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue"
DONE = ROOT / "published"
DUP = ROOT / "published" / "_skipped-duplicate"
OUT = ROOT / "out"
LOG = ROOT / "log.csv"
KST = dt.timezone(dt.timedelta(hours=9))

CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]


# ---------------------------------------------------------------- 글 파일 읽기
def read_post(path: Path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        raise ValueError(f"{path.name}: 맨 위 --- 머리말이 없습니다")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.strip().startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    body = m.group(2).strip()
    for key in ("title", "slug", "category", "keyword", "excerpt"):
        if not meta.get(key):
            raise ValueError(f"{path.name}: '{key}' 항목이 필요합니다")
    if meta["category"] not in CONFIG["categories"]:
        raise ValueError(f"{path.name}: 알 수 없는 카테고리 '{meta['category']}'")
    cat = CONFIG["categories"][meta["category"]]
    meta.setdefault("cta_url", cat.get("default_cta_url"))
    meta.setdefault("cta_text", cat.get("default_cta_text"))
    if meta.get("cta_url"):
        meta.setdefault("screenshot_url", meta["cta_url"])
    else:
        meta["cta_url"] = None
        meta["screenshot_url"] = None
    meta.setdefault("thumb_title", meta["title"])
    return meta, body


# ---------------------------------------------------------------- 대표 이미지
def _font(size):
    from PIL import ImageFont
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return ImageFont.truetype(p, size, index=1)  # index 1 = Korean
    raise RuntimeError("한글 폰트(Noto Sans CJK)를 찾을 수 없습니다")


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def make_thumbnail(meta, dest: Path):
    from PIL import Image, ImageDraw
    cat = CONFIG["categories"][meta["category"]]
    W, H = 1200, 630
    base = _hex(cat["color"])
    dark = tuple(int(v * 0.55) for v in base)
    img = Image.new("RGB", (W, H), base)
    px = img.load()
    for y in range(H):  # 대각선 그라데이션
        for x in range(0, W, 4):
            t = (x / W * 0.6 + y / H * 0.4)
            col = tuple(int(base[i] * (1 - t) + dark[i] * t) for i in range(3))
            for dx in range(4):
                if x + dx < W:
                    px[x + dx, y] = col
    d = ImageDraw.Draw(img)
    # 장식 원
    d.ellipse((W - 330, -170, W + 170, 330), fill=tuple(min(255, v + 28) for v in base))
    d.ellipse((W - 160, H - 150, W + 60, H + 70), fill=tuple(min(255, v + 18) for v in dark))

    # 워드프레스 테마가 썸네일을 가운데 기준으로 짧게 잘라 보여주는 경우가 있어
    # (위아래뿐 아니라 좌우도 잘림) 글자는 전부 가운데 "안전 영역" 안에 모아서 그린다.
    SAFE_TOP, SAFE_BOTTOM = 130, H - 130       # 위아래 각 130px 제외
    SAFE_LEFT, SAFE_RIGHT = 220, W - 220       # 좌우 각 220px 제외 (카드 썸네일에서 심하게 잘리는 걸 확인해서 넉넉히 잡음)
    SAFE_WIDTH = SAFE_RIGHT - SAFE_LEFT

    # 카테고리 배지
    f_badge = _font(32)
    label = cat["label"]
    bw = d.textlength(label, font=f_badge) + 44
    badge_y = SAFE_TOP
    d.rounded_rectangle((SAFE_LEFT, badge_y, SAFE_LEFT + bw, badge_y + 54), radius=27, fill=(255, 255, 255))
    d.text((SAFE_LEFT + 22, badge_y + 5), label, font=f_badge, fill=base)

    # 제목 (자동 줄바꿈, 최대 4줄) — 안전 영역 안에 배지+제목+사이트명이 모두 들어가도록 크기 조절
    title = meta["thumb_title"]
    site_name = cat.get("site_name") if meta.get("cta_url") else None
    site_line_h = 40 if site_name else 0
    size = 58
    while size > 30:
        f_title = _font(size)
        lines, cur = [], ""
        for word in title.split(" "):
            test = (cur + " " + word).strip()
            if d.textlength(test, font=f_title) <= SAFE_WIDTH:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
        title_h = len(lines) * size * 1.3
        fits_width = all(d.textlength(l, font=f_title) <= SAFE_WIDTH for l in lines)
        fits_height = badge_y + 54 + 26 + title_h + 26 + site_line_h <= SAFE_BOTTOM
        if len(lines) <= 4 and fits_width and fits_height:
            break
        size -= 3
    y = badge_y + 54 + 26
    for line in lines:
        d.text((SAFE_LEFT, y), line, font=f_title, fill=(255, 255, 255))
        y += size * 1.3

    # 사이트명 (제목 바로 아래, 안전 영역 안) — 연결 버튼이 있는 글만 표시
    if site_name:
        f_site = _font(28)
        d.text((SAFE_LEFT, y + 20), f"▶  {site_name}", font=f_site, fill=(255, 255, 255, 230))
    img.save(dest, "PNG", optimize=True)
    return dest


# ---------------------------------------------------------------- 사이트 화면 캡처
def make_screenshot(url, dest: Path):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  (playwright 없음 → 캡처 생략)")
        return None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 420, "height": 860}, device_scale_factor=2,
                              locale="ko-KR", is_mobile=True, has_touch=True)
            page.goto(url, wait_until="networkidle", timeout=45000)
            page.wait_for_timeout(2500)
            # 광고 영역은 캡처에서 숨김
            page.add_style_tag(content="ins.adsbygoogle,iframe[id^=aswift],.google-auto-placed{display:none!important}")
            page.wait_for_timeout(300)
            page.screenshot(path=str(dest), type="jpeg", quality=82)
            b.close()
        return dest
    except Exception as e:  # 캡처 실패해도 발행은 계속
        print(f"  캡처 실패: {e}")
        return None


# ---------------------------------------------------------------- 본문 조립
# 광고 코드는 워드프레스 "동기화 패턴"에 저장해 두고 글에서는 불러오기만 한다.
# (글 본문에 <script>를 넣으면 카페24 NinjaFirewall이 저장을 차단함)
AD_PATTERN_TITLES = {"display": "autopost-ad-display", "multiplex": "autopost-ad-multiplex"}
AD_REFS = {}


def ad_ref(kind):
    """kind: display | multiplex"""
    if AD_REFS.get(kind):
        return f'<!-- wp:block {{"ref":{AD_REFS[kind]}}} /-->'
    ads = CONFIG["adsense"]
    html_ = (ad_block(ads["bottom_multiplex_slot"], "autorelaxed") if kind == "multiplex"
             else ad_block(ads["top_slot"]))
    return f"<!-- wp:html -->\n{html_}\n<!-- /wp:html -->"


def ad_block(slot, fmt="auto"):
    c = CONFIG["adsense"]["client"]
    if fmt == "autorelaxed":
        ins = (f'<ins class="adsbygoogle" style="display:block" data-ad-client="{c}" '
               f'data-ad-slot="{slot}" data-ad-format="autorelaxed"></ins>')
    else:
        ins = (f'<ins class="adsbygoogle" style="display:block" data-ad-client="{c}" '
               f'data-ad-slot="{slot}" data-ad-format="auto" data-full-width-responsive="true"></ins>')
    return (f'<div class="ap-ad" style="margin:32px 0;text-align:center">{ins}'
            f'<script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script></div>')


def cta_button(meta, color, small=False):
    pad = "13px 26px" if small else "17px 36px"
    fs = "16px" if small else "19px"
    return (f'<p style="text-align:center;margin:26px 0">'
            f'<a href="{html.escape(meta["cta_url"])}" target="_blank" rel="noopener" '
            f'style="display:inline-block;padding:{pad};border-radius:999px;background:{color};'
            f'color:#fff;font-weight:800;font-size:{fs};line-height:1.3;text-decoration:none;'
            f'box-shadow:0 6px 16px rgba(0,0,0,.14)">👉 {html.escape(meta["cta_text"])}</a></p>')


def cta_card(meta, color, shot_url, site_name):
    img = ""
    if shot_url:
        img = (f'<a href="{html.escape(meta["cta_url"])}" target="_blank" rel="noopener">'
               f'<img src="{shot_url}" alt="{html.escape(site_name)} 화면" loading="lazy" '
               f'style="width:100%;max-width:340px;border-radius:14px;border:1px solid #e5e2da;'
               f'box-shadow:0 8px 24px rgba(0,0,0,.10);display:block;margin:0 auto 18px"></a>')
    return (f'<div class="ap-cta" style="margin:36px 0;padding:26px 20px;border-radius:18px;'
            f'background:#F7F5F0;text-align:center">{img}'
            f'<p style="margin:0 0 6px;font-size:15px;color:#666">직접 확인해 보세요</p>'
            f'<p style="margin:0 0 18px;font-size:20px;font-weight:800;color:#222">{html.escape(site_name)}</p>'
            f'<a href="{html.escape(meta["cta_url"])}" target="_blank" rel="noopener" '
            f'style="display:inline-block;padding:17px 36px;border-radius:999px;background:{color};'
            f'color:#fff;font-weight:800;font-size:19px;text-decoration:none;'
            f'box-shadow:0 6px 16px rgba(0,0,0,.14)">👉 {html.escape(meta["cta_text"])}</a></div>')


STYLE_PATTERN_TITLE = "autopost-style"
STYLE_REF = {}


def style_css():
    """글 꾸미기 CSS — 워드프레스 패턴 'autopost-style' 에 넣을 내용과 같다."""
    soft = lambda c: "#" + "".join(f"{int(int(c[i:i+2],16)*0.12+255*0.88):02X}" for i in (1, 3, 5))
    cats = "".join(f".ap-c-{k}{{--ap:{v['color']};--ap-soft:{soft(v['color'])}}}"
                   for k, v in CONFIG["categories"].items())
    return (cats +
            ".ap-h2{border-left:6px solid var(--ap);background:var(--ap-soft);padding:12px 16px!important;"
            "border-radius:0 12px 12px 0;margin-top:48px!important}"
            ".ap-h3{color:var(--ap);margin-top:32px!important}.ap-h3:before{content:'▸ '}"
            ".ap-hl{background:linear-gradient(transparent 56%,#FFE768 56%);font-weight:700;padding:0 2px}"
            ".ap-summary{border:2px solid var(--ap);border-radius:16px;padding:18px 22px 10px;margin:24px 0 32px;background:#fff}"
            ".ap-summary .ap-box-t{display:inline-block;background:var(--ap);color:#fff;font-weight:800;"
            "font-size:15px;padding:4px 12px;border-radius:999px;margin-bottom:10px}"
            ".ap-summary ul{margin:0;padding-left:20px;line-height:1.9}"
            ".ap-tip,.ap-warn{border-radius:14px;padding:16px 20px;margin:24px 0;line-height:1.8}"
            ".ap-tip{background:#FFF7D6}.ap-warn{background:#FFECEA}"
            ".ap-tip b.ap-box-t,.ap-warn b.ap-box-t{display:block;margin-bottom:4px}")


def style_block():
    if STYLE_REF.get("id"):
        return f'<!-- wp:block {{"ref":{STYLE_REF["id"]}}} /-->'
    if "id" in STYLE_REF:  # 실제 발행인데 패턴이 없음 → <style> 넣으면 방화벽에 막히므로 생략
        return ""
    return f"<!-- wp:html -->\n<style>{style_css()}</style>\n<!-- /wp:html -->"


def decorate(s, cat):
    """강조(<strong>)를 형광펜으로, 팁·주의·요약 상자를 꾸민다."""
    s = s.replace("<strong>", '<strong class="ap-hl">')
    m = re.match(r'^<p class="(tip|warn)">(.*)</p>$', s, re.S)
    if m:
        kind, inner = m.groups()
        label = "💡 알아두면 좋아요" if kind == "tip" else "⚠️ 꼭 확인하세요"
        return ("html", f'<div class="ap-{kind}"><b class="ap-box-t">{label}</b>{inner}</div>')
    m = re.match(r'^<div class="summary">(.*)</div>$', s, re.S)
    if m:
        return ("html", f'<div class="ap-summary ap-c-{cat}"><span class="ap-box-t">📌 핵심 요약</span>'
                        f'{m.group(1).strip()}</div>')
    return ("body", s)


def to_block(chunk, cat):
    """HTML 덩어리 하나를 구텐베르크 블록으로 감싸 편집기에서 수정하기 쉽게 만든다."""
    kind, s = decorate(chunk.strip(), cat)
    if kind == "html":
        s = re.sub(r"\n\s*", " ", s)
        return f"<!-- wp:html -->\n{s}\n<!-- /wp:html -->"
    cls = f"ap-c-{cat}"
    if re.match(r"^<h2[\s>]", s):
        inner = re.sub(r"^<h2[^>]*>|</h2>$", "", s)
        return (f'<!-- wp:heading {{"className":"ap-h2 {cls}"}} -->\n'
                f'<h2 class="wp-block-heading ap-h2 {cls}">{inner}</h2>\n<!-- /wp:heading -->')
    if re.match(r"^<h3[\s>]", s):
        inner = re.sub(r"^<h3[^>]*>|</h3>$", "", s)
        return (f'<!-- wp:heading {{"level":3,"className":"ap-h3 {cls}"}} -->\n'
                f'<h3 class="wp-block-heading ap-h3 {cls}">{inner}</h3>\n<!-- /wp:heading -->')
    if re.match(r"^<p>", s) and s.endswith("</p>") and s.count("<p") == 1:
        return f"<!-- wp:paragraph -->\n{s}\n<!-- /wp:paragraph -->"
    s = re.sub(r"\n\s*", " ", s)  # 자동 줄바꿈(<br>) 방지
    return f"<!-- wp:html -->\n{s}\n<!-- /wp:html -->"


def extra_link_html(cat):
    """카테고리 설정의 extra_link가 있으면 글 맨 끝에 붙일 한 줄(다른 사이트로 보내는 링크)."""
    ex = cat.get("extra_link")
    if not ex:
        return ""
    return (f'<p class="ap-extra-link">{html.escape(ex["text"])} → '
            f'<a href="{html.escape(ex["url"])}">{html.escape(ex["link_text"])}</a></p>')


def build_content(meta, body, shot_url):
    cat = CONFIG["categories"][meta["category"]]
    color = cat["color"]
    ads = CONFIG["adsense"]
    has_cta = bool(meta.get("cta_url"))
    chunks = [c.strip() for c in re.split(r"\n\s*\n", body) if c.strip()]

    if has_cta:
        card = cta_card(meta, color, shot_url, cat.get("site_name", cat["label"]))
        if "<!--CTA-->" in chunks:
            chunks[chunks.index("<!--CTA-->")] = "__CARD__"
        else:
            h2s = [i for i, c in enumerate(chunks) if c.startswith("<h2")]
            chunks.insert(h2s[-1] if len(h2s) >= 2 else len(chunks), "__CARD__")
    else:
        chunks = [c for c in chunks if c != "<!--CTA-->"]  # 버튼 없는 카테고리는 자리표시자만 제거

    h2s = [i for i, c in enumerate(chunks) if c.startswith("<h2")]
    out = []
    # 첫 문단 뒤 상단 광고, 첫 소제목 앞 작은 버튼
    mid_h2 = h2s[len(h2s) // 2] if len(h2s) >= 3 else None
    if mid_h2 is not None and chunks[mid_h2 - 1] == "__CARD__":
        mid_h2 = h2s[len(h2s) // 2 + 1] if len(h2s) > len(h2s) // 2 + 1 else None
    # 작은 버튼: 도입부가 2문단 이상이면 첫 소제목 앞, 아니면 첫 소제목의 첫 문단 뒤
    # (상단 광고와 버튼이 딱 붙지 않게 해서 오클릭을 막음)
    if has_cta and h2s and h2s[0] >= 2:
        btn_before = h2s[0]
    elif has_cta and h2s:
        btn_before = h2s[0] + 2
    else:
        btn_before = None
    first_p_done = False
    for i, c in enumerate(chunks):
        if i == btn_before:
            out.append(("html", cta_button(meta, color, small=True)))
        if i == mid_h2:
            out.append(("ad", "display"))
        if c == "__CARD__":
            out.append(("html", card))
        else:
            out.append(("body", c))
        if not first_p_done and c.startswith("<p"):
            out.append(("ad", "display"))
            first_p_done = True
    if has_cta:
        out.append(("html", cta_button(meta, color)))
    archive_slug = cat.get("archive_slug", meta["category"])
    archive = f"{CONFIG['site_url']}/category/{archive_slug}/"
    out.append(("body", f'<p>도움이 되셨다면 <a href="{archive}">{html.escape(cat["label"])} 카테고리의 다른 글</a>도 함께 둘러보세요.</p>'))
    if extra_link_html(cat):
        out.append(("body", extra_link_html(cat)))
    out.append(("ad", "multiplex"))


    blocks = [b for b in [style_block()] if b]
    for kind, c in out:
        if kind == "body":
            blocks.append(to_block(c, meta["category"]))
        elif kind == "ad":
            blocks.append(ad_ref(c))
        else:
            blocks.append(f"<!-- wp:html -->\n{c}\n<!-- /wp:html -->")
    return "\n\n".join(blocks)


# ---------------------------------------------------------------- 워드프레스 API
class WP:
    def __init__(self):
        self.base = os.environ.get("WP_URL", CONFIG["site_url"]).rstrip("/") + "/wp-json/wp/v2"
        user, pw = os.environ.get("WP_USER"), os.environ.get("WP_APP_PASSWORD")
        if not (user and pw):
            raise SystemExit("NO_SECRETS")
        tok = base64.b64encode(f"{user}:{pw.replace(' ', '')}".encode()).decode()
        self.headers = {"Authorization": f"Basic {tok}", "User-Agent": "wp-autopost/1.0"}

    def _req(self, method, path, data=None, headers=None):
        h = dict(self.headers, **(headers or {}))
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"WP {method} {path} → {e.code}: {e.read().decode()[:500]}")

    def me(self):
        return self._req("GET", "/users/me?context=edit")

    def upload(self, path: Path, alt):
        mime = "image/png" if path.suffix == ".png" else "image/jpeg"
        media = self._req("POST", "/media", path.read_bytes(), {
            "Content-Type": mime,
            "Content-Disposition": f'attachment; filename="{path.name}"'})
        self._req("POST", f"/media/{media['id']}", json.dumps({"alt_text": alt}).encode(),
                  {"Content-Type": "application/json"})
        return media["id"], media["source_url"]

    def find_pattern(self, title):
        for b in self._req("GET", f"/blocks?per_page=100&context=edit&search={urllib.parse.quote(title)}"):
            if b.get("title", {}).get("raw", "").strip() == title:
                return b["id"]
        return None

    def ensure_category(self, slug, label):
        """config 에 wp_id 가 없는 새 카테고리: 워드프레스에서 슬러그로 찾고, 없으면 만든다."""
        found = self._req("GET", f"/categories?slug={urllib.parse.quote(slug)}&per_page=100")
        if found:
            return found[0]["id"]
        made = self._req("POST", "/categories", json.dumps({"name": label, "slug": slug}).encode(),
                         {"Content-Type": "application/json"})
        print(f"  새 카테고리 만듦: {label} (id={made['id']})")
        return made["id"]

    def create_post(self, payload):
        return self._req("POST", "/posts", json.dumps(payload).encode(),
                         {"Content-Type": "application/json"})


# ---------------------------------------------------------------- 실행
def process(path: Path, dry: bool):
    meta, body = read_post(path)
    cat = CONFIG["categories"][meta["category"]]
    print(f"▶ {path.name} — {meta['title']}")
    work = OUT / meta["slug"]
    work.mkdir(parents=True, exist_ok=True)
    thumb = make_thumbnail(meta, work / f"{meta['slug']}-thumb.png")
    shot = make_screenshot(meta["screenshot_url"], work / f"{meta['slug']}-screen.jpg") if meta.get("screenshot_url") else None

    if dry:
        shot_url = shot.name if shot else None
        content = build_content(meta, body, shot_url)
        preview = (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                   f'<title>{html.escape(meta["title"])}</title>'
                   f'<body style="max-width:760px;margin:0 auto;padding:16px;font-family:sans-serif;'
                   f'line-height:1.8;font-size:17px;color:#222">'
                   f'<img src="{thumb.name}" style="width:100%;border-radius:12px">'
                   f'<h1>{html.escape(meta["title"])}</h1>'
                   + re.sub(r'<ins class="adsbygoogle"[^>]*></ins><script>.*?</script>',
                            '<div style="background:#eee;border:2px dashed #bbb;padding:40px;color:#888">광고 자리</div>',
                            content) + "</body>")
        (work / "preview.html").write_text(preview, encoding="utf-8")
        (work / "content.txt").write_text(content, encoding="utf-8")
        print(f"  미리보기: {work / 'preview.html'}")
        return True

    wp = WP()
    for kind, title in AD_PATTERN_TITLES.items():
        AD_REFS[kind] = wp.find_pattern(title)
        if not AD_REFS[kind]:
            raise SystemExit(f"❌ 워드프레스 패턴 '{title}' 을 찾을 수 없어요. ADS_SETUP.md 안내대로 만들어 주세요.")
    STYLE_REF["id"] = wp.find_pattern(STYLE_PATTERN_TITLE)
    if not STYLE_REF["id"]:
        print(f"  ⚠️ 꾸미기 패턴 '{STYLE_PATTERN_TITLE}' 이 없어 꾸미기 없이 발행해요.")
    print(f"  광고 패턴: {AD_REFS} · 꾸미기 패턴: {STYLE_REF['id']}")
    existing = wp._req("GET", f"/posts?slug={meta['slug']}&status=draft,publish,future,pending,private&context=edit")
    if existing:
        post = existing[0]
        print(f"  ⚠️ 슬러그 '{meta['slug']}' 가 이미 올라간 글(id={post['id']})과 겹쳐요 — 새 글로 세지 않고 건너뜁니다.")
        # 이 글은 발행된 게 아니므로 log.csv에 status=publish로 적지 않는다.
        # (slot_guard.py가 publish 기록만 보고 "이 3시간 칸은 이미 채워졌다"고 판단하므로,
        #  여기서 publish로 잘못 적으면 다음 예약 실행이 진짜 새 글을 발행하지 않고 또 건너뛰게 된다.)
        DUP.mkdir(exist_ok=True)
        (DUP / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        new = not LOG.exists()
        with LOG.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time_kst", "file", "category", "title", "wp_id", "status", "link"])
            w.writerow([dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), path.name, meta["category"],
                        meta["title"], post["id"], "skipped_duplicate", post["link"]])
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(f"- ⚠️ **{meta['title']}** 중복 슬러그라 건너뜀 (기존 글: {post['link']})\n")
        return False
    else:
        post = None
    created = post is None
    if post is None:
        thumb_id, _ = wp.upload(thumb, f"{meta['keyword']} - {meta['title']}")
        shot_url = None
        if shot:
            _, shot_url = wp.upload(shot, f"{meta['keyword']} - {cat.get('site_name', cat['label'])} 화면")
        content = build_content(meta, body, shot_url)
        post = wp.create_post({
            "title": meta["title"],
            "slug": meta["slug"],
            "content": content,
            "excerpt": meta.get("excerpt", ""),
            "status": CONFIG["post_status"],
            "categories": [cat.get("wp_id") or wp.ensure_category(meta["category"], cat["label"])],
            "featured_media": thumb_id,
            "meta": {
                "rank_math_focus_keyword": meta["keyword"],
                "rank_math_title": meta["title"],
                "rank_math_description": meta.get("excerpt", ""),
            },
        })
    print(f"  ✅ {post['status']} · id={post['id']} · {post['link']}")

    DONE.mkdir(exist_ok=True)
    text = path.read_text(encoding="utf-8").replace(
        "---\n", f"---\nwp_id: {post['id']}\nwp_status: {post['status']}\n", 1)
    (DONE / path.name).write_text(text, encoding="utf-8")
    path.unlink()
    new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_kst", "file", "category", "title", "wp_id", "status", "link"])
        w.writerow([dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"), path.name, meta["category"],
                    meta["title"], post["id"], post["status"], post["link"]])
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"- **{meta['title']}** ({post['status']}) → {post['link']}\n")
    return True


def main():
    dry = "--dry-run" in sys.argv
    files = sorted(QUEUE.glob("*.html"))
    if not files:
        print("대기 중인 글이 없습니다. (queue/ 비어 있음)")
        return
    if "--check" in sys.argv:
        warned = 0
        for f in files:
            meta, body = read_post(f)
            text = re.sub(r"<[^>]+>", " ", body)
            text = re.sub(r"\s+", " ", html.unescape(text)).strip()
            n_words = len(text.split())
            flag = "  ⚠️ 650단어 미만 — 보강 필요" if n_words < 650 else ""
            print(f"  {f.name}: {n_words}단어{flag}")
            if n_words < 650:
                warned += 1
        print(f"형식 검사 통과: {len(files)}편" + (f" (단어 수 부족 {warned}편)" if warned else ""))
        return
    if not dry:
        try:
            print("로그인 확인:", WP().me().get("name"))
        except SystemExit as e:
            if str(e) == "NO_SECRETS":
                print("⚠️ WP_USER / WP_APP_PASSWORD 가 아직 등록되지 않아 발행을 건너뜁니다.")
                return
            raise
    target = len(files) if (dry and "--all" in sys.argv) else CONFIG["posts_per_run"]
    done = 0
    for f in files:
        if done >= target:
            break
        if process(f, dry):
            done += 1
        # 중복 슬러그라 건너뛴 경우(False) 이 글은 세지 않고 큐의 다음 글로 바로 넘어간다
        # (그래야 한 번의 실행에서 실제로 글 1편이 발행된다).


if __name__ == "__main__":
    main()
