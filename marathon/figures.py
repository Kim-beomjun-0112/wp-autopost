"""run-42195 글 속 이미지 도구.

- 사진: Pixabay(상업 이용 무료, 출처 표기 불필요)에서 가로 사진 1장을 받아 워드프레스에 올린다.
- 안내 이미지: 글의 '핵심 요약'을 검정·노랑 카드뉴스풍으로 직접 그린다(PIL).
- 올린 결과는 marathon/images/<슬러그>.json 에 적어 두고, 글을 다시 만들 때(update)는 그대로 재사용한다.
- 키가 없거나 실패하면 조용히 건너뛰고 이미지 없이 글을 만든다(발행은 절대 막지 않는다).

머리말에 쓸 수 있는 항목: photo_query (영어 검색어. 없으면 카테고리별 기본값)
"""
import hashlib
import html
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMG_DIR = HERE / "images"
INK, SOFT, YELLOW, WHITE = (16, 16, 18), (28, 28, 33), (242, 194, 0), (255, 255, 255)

DEFAULT_QUERY = {
    "race": "marathon runners road race",
    "running": "runner stretching legs outdoor",
    "shoes": "running shoes closeup",
}


# ---------------------------------------------------------------- 글에서 문구 뽑기
def _plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def _words(li_html):
    """<li> 안의 글을 (낱말, 강조 여부) 목록으로."""
    out, on, trail = [], False, True
    for part in re.split(r"(</?strong>|</?b>)", li_html):
        if part in ("<strong>", "<b>"):
            on = True
        elif part in ("</strong>", "</b>"):
            on = False
        else:
            txt = html.unescape(re.sub(r"<[^>]+>", "", part))
            lead = bool(txt) and not txt[0].isspace() and not trail
            for k, w in enumerate(x for x in _plain(txt).split(" ") if x):
                out.append((w, on, bool(out) and k == 0 and lead))
            if txt:
                trail = txt[-1].isspace()
    return out


def card_items(body, limit=4):
    m = re.search(r'<div class="summary">(.*?)</div>', body, re.S)
    if m:
        items = [_words(x) for x in re.findall(r"<li>(.*?)</li>", m.group(1), re.S)]
        if items:
            return items[:limit]
    heads = re.findall(r"<h2>(.*?)</h2>", body, re.S)
    return [[(w, False, False) for w in _plain(re.sub(r"^\s*\d+\s*[.)]\s*", "", h)).split(" ")] for h in heads[:limit]]


# ---------------------------------------------------------------- 안내 이미지(PIL)
def _wrap_words(d, words, font, maxw):
    lines, cur, curw = [], [], 0
    sp = d.textlength(" ", font=font)
    for w, strong, glue in words:
        ww = d.textlength(w, font=font)
        add = ww if (not cur or glue) else sp + ww
        if cur and not glue and curw + add > maxw:
            lines.append(cur)
            cur, curw = [(w, strong, False)], ww
        else:
            cur.append((w, strong, glue))
            curw += add
    if cur:
        lines.append(cur)
    return lines


def make_info_card(meta, body, dest):
    import mkit
    from PIL import Image, ImageDraw
    W, H = 1200, 675
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    for k in range(4):                                   # 대표 이미지와 같은 트랙 곡선
        d.arc((700 + k * 36, 60 + k * 36, 1560 - k * 36, 1180 - k * 36), 180, 270, fill=(40, 40, 46), width=3)
    d.rectangle((0, 0, 14, H), fill=YELLOW)
    L, R = 80, 1120
    fb = mkit._noto(28)
    d.text((L, 52), "RUN", font=fb, fill=WHITE, anchor="lm")
    d.text((L + d.textlength("RUN ", font=fb), 52), "42195", font=fb, fill=YELLOW, anchor="lm")
    chip, fc = "한눈에 보기", mkit._noto(26)
    cw = d.textlength(chip, font=fc) + 36
    d.rounded_rectangle((L, 92, L + cw, 140), radius=24, outline=YELLOW, width=3)
    d.text((L + 18, 116), chip, font=fc, fill=YELLOW, anchor="lm")

    title = meta.get("thumb_title") or meta["title"]
    size = 54
    while size > 34:
        ft = mkit._noto(size)
        tl = mkit._wrap(d, title, ft, R - L)
        if len(tl) <= 2:
            break
        size -= 3
    y = 164
    for line in tl[:2]:
        d.text((L, y), line, font=ft, fill=WHITE)
        y += size * 1.25
    y = int(y) + 18

    items = card_items(body)
    avail = 600 - y
    for fs in (32, 30, 28, 26, 24):
        fi = mkit._noto(fs)
        wrapped = [_wrap_words(d, it, fi, R - L - 120) for it in items]
        heights = [max(78, len(w) * int(fs * 1.4) + 34) for w in wrapped]
        if sum(heights) + 14 * (len(items) - 1) <= avail:
            break
    y += max(0, min(24, (avail - sum(heights) - 14 * (len(items) - 1)) // 2))
    for n, (lines, h) in enumerate(zip(wrapped, heights), 1):
        d.rounded_rectangle((L, y, R, y + h), radius=22, fill=SOFT)
        cy = y + h / 2
        d.ellipse((L + 22, cy - 25, L + 72, cy + 25), fill=YELLOW)
        d.text((L + 47, cy), str(n), font=mkit._jua(34), fill=INK, anchor="mm")
        ty = cy - len(lines) * int(fs * 1.4) / 2 + 3
        for line in lines:
            x = L + 100
            for w, strong, glue in line:
                if not glue and x > L + 100:
                    x += d.textlength(" ", font=fi)
                d.text((x, ty), w, font=fi, fill=YELLOW if strong else WHITE)
                x += d.textlength(w, font=fi)
            ty += int(fs * 1.4)
        y += h + 14
    d.text((R, 640), "run-42195", font=mkit._noto(22), fill=(150, 150, 156), anchor="rs")
    img.save(dest, "PNG", optimize=True)
    return dest


# ---------------------------------------------------------------- 사진(Pixabay)
def fetch_photo(meta, dest, nth=0):
    """가로 사진 1장을 받아 1200px 너비 JPG 로 저장. (경로, 작가) 또는 None."""
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return None
    q = (nth and meta.get("photo_query2")) or meta.get("photo_query") or DEFAULT_QUERY.get(meta.get("category"), "marathon runners")
    h = int(hashlib.md5(meta["slug"].encode()).hexdigest(), 16)
    try:
        url = "https://pixabay.com/api/?" + urllib.parse.urlencode({
            "key": key, "q": q, "image_type": "photo", "orientation": "horizontal", "safesearch": "true",
            "min_width": 1280, "min_height": 720, "per_page": 20, "order": "popular"})
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
            hits = json.loads(r.read().decode()).get("hits", [])
        if not hits:
            print(f"  (사진 없음: '{q}')")
            return None
        pool = min(len(hits), 8)
        hit = hits[(h + nth * 3) % pool]
        req = urllib.request.Request(hit["largeImageURL"], headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        from io import BytesIO
        from PIL import Image
        im = Image.open(BytesIO(raw)).convert("RGB")
        im.thumbnail((1200, 1200))
        im.save(dest, "JPEG", quality=84, optimize=True)
        return dest, hit.get("user", "")
    except Exception as e:  # noqa: BLE001
        print("  (사진 단계 건너뜀)", str(e)[:120])
        return None


# ---------------------------------------------------------------- 올리기·기록
def _load(slug):
    p = IMG_DIR / f"{slug}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _save(slug, reg):
    IMG_DIR.mkdir(exist_ok=True)
    (IMG_DIR / f"{slug}.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")


def ensure_figures(meta, body, wp_factory, workdir):
    """글에 넣을 이미지 정보를 돌려준다. {'photo': {...}, 'card': {...}} (없는 것은 빠짐)."""
    slug = meta["slug"]
    reg = _load(slug)
    need_photo = "photo" not in reg and os.environ.get("PIXABAY_API_KEY")
    need_card = "card" not in reg
    need_photo2 = "photo2" not in reg and os.environ.get("PIXABAY_API_KEY")
    if not (need_photo or need_card or need_photo2):
        return reg
    try:
        wp = wp_factory()
    except SystemExit:
        return reg                                     # 접속 정보가 없는 미리보기·검사 때는 만들지 않는다
    workdir.mkdir(parents=True, exist_ok=True)
    kw = meta["keyword"]
    changed = False
    if need_card:
        try:
            p = make_info_card(meta, body, workdir / f"{slug}-card.png")
            _, u = wp.upload(p, f"{kw} 핵심 요약 정리")
            reg["card"] = {"url": u, "alt": f"{kw} 핵심 요약 정리", "w": 1200, "h": 675}
            changed = True
        except Exception as e:  # noqa: BLE001
            print("  (안내 이미지 단계 건너뜀)", str(e)[:160])
    if need_photo:
        got = fetch_photo(meta, workdir / f"{slug}-photo.jpg")
        if got:
            try:
                path, user = got
                from PIL import Image
                w, h = Image.open(path).size
                _, u = wp.upload(path, f"{kw} 관련 사진")
                reg["photo"] = {"url": u, "alt": f"{kw} 관련 사진", "w": w, "h": h, "by": user}
                changed = True
            except Exception as e:  # noqa: BLE001
                print("  (사진 올리기 건너뜀)", str(e)[:160])
    if need_photo2:
        got = fetch_photo(meta, workdir / f"{slug}-photo2.jpg", nth=1)
        if got:
            try:
                path, user = got
                from PIL import Image
                w, h = Image.open(path).size
                _, u = wp.upload(path, f"{kw} 관련 사진 2")
                if u != reg.get("photo", {}).get("url"):
                    reg["photo2"] = {"url": u, "alt": f"{kw} 관련 사진 2", "w": w, "h": h, "by": user}
                    changed = True
            except Exception as e:  # noqa: BLE001
                print("  (두 번째 사진 올리기 건너뜀)", str(e)[:160])
    if changed:
        _save(slug, reg)
    return reg


def figure_html(f, caption=None):
    cap = f'<figcaption>{html.escape(caption)}</figcaption>' if caption else ""
    return (f'<figure class="ap-fig" style="margin:30px 0"><img src="{html.escape(f["url"])}" alt="{html.escape(f["alt"])}" '
            f'width="{f["w"]}" height="{f["h"]}" loading="lazy" decoding="async" style="width:100%;height:auto">{cap}</figure>')


def insert_figures(body, reg):
    """본문 덩어리 사이에 사진(도입부 뒤)과 안내 이미지(세 번째 소제목 앞)를 끼워 넣는다."""
    chunks = [c for c in re.split(r"\n\s*\n", body) if c.strip()]
    if any("ap-fig" in c for c in chunks):
        return body
    h2s = [i for i, c in enumerate(chunks) if c.lstrip().startswith("<h2")]
    first_h2 = h2s[0] if h2s else len(chunks)
    # summary 박스는 도입부 끝에 있으니 그 앞(= 두 번째 문단 뒤)에 사진을 둔다
    ps = [i for i, c in enumerate(chunks[:first_h2]) if c.lstrip().startswith("<p")]
    photo_at = (ps[1] + 1) if len(ps) >= 2 else (ps[0] + 1 if ps else 0)
    card_at = h2s[2] if len(h2s) >= 3 else (h2s[1] if len(h2s) >= 2 else None)
    ins = []
    if "photo" in reg:
        by = reg["photo"].get("by")
        ins.append((photo_at, figure_html(reg["photo"], f"사진: {by} / Pixabay" if by else "사진: Pixabay")))
    if "card" in reg and card_at is not None:
        ins.append((card_at, figure_html(reg["card"])))
    if "photo2" in reg:
        at2 = h2s[3] if len(h2s) >= 4 else (h2s[-1] if h2s and h2s[-1] != card_at else None)
        if at2 is not None:
            by = reg["photo2"].get("by")
            ins.append((at2, figure_html(reg["photo2"], f"사진: {by} / Pixabay" if by else "사진: Pixabay")))
    for at, h in sorted(ins, reverse=True):
        chunks.insert(at, h)
    return "\n\n".join(chunks)
