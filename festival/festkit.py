"""매일매일e축제 전용 그림 도구 — 대표 이미지(오색 깃발 카드)와 본문 사진.

글 머리말에서 쓰는 항목
  date_start / date_end : 2026-10-14 형식. 대표 이미지의 날짜 칸에 쓴다.
  place                 : "경기 이천" 처럼 짧게. 대표 이미지의 지역 표시.
  photo_url             : 한국관광공사(TourAPI) 축제 대표 사진 주소. 있으면 본문에 그대로 넣는다.
  photo_credit          : 사진 아래 출처 문구.
  photo_query           : photo_url 이 없을 때 Pixabay 에서 찾을 영어 검색어(소재 사진).
"""
import datetime as dt
import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
INK, PAGE, SOFT = (35, 38, 45), (255, 253, 248), (120, 124, 132)
POP = [(255, 142, 60), (58, 134, 255), (230, 57, 149), (46, 184, 114), (155, 93, 229), (242, 169, 0), (0, 180, 216)]
UA = {"User-Agent": "Mozilla/5.0 (efestival)"}


def _noto(size):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size, index=1)
    raise RuntimeError("한글 폰트(Noto Sans CJK)를 찾을 수 없습니다")


def _jua(size):
    from PIL import ImageFont
    return ImageFont.truetype(str(HERE / "fonts" / "Jua-Regular.ttf"), size)


def color_of(slug):
    return POP[int(hashlib.md5(slug.encode()).hexdigest(), 16) % len(POP)]


def date_lines(meta):
    """(위 줄, 큰 글씨 줄) — 예: ('10월', '14~18'), 달이 넘어가면 ('10월~11월', '17~1')."""
    try:
        a = dt.date.fromisoformat(meta["date_start"])
        b = dt.date.fromisoformat(meta.get("date_end") or meta["date_start"])
    except (KeyError, ValueError):
        return None
    if a == b:
        return f"{a.month}월", f"{a.day}일"
    if a.month == b.month:
        return f"{a.month}월", f"{a.day}~{b.day}"
    return f"{a.month}월~{b.month}월", f"{a.day}~{b.day}"


def _wrap(d, text, font, maxw):
    lines, cur = [], ""
    for word in text.split(" "):
        test = (cur + " " + word).strip()
        if d.textlength(test, font=font) <= maxw:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def make_thumbnail(meta, dest):
    """1200x630 대표 이미지: 크림색 바탕 + 오색 깃발 줄 + 흰 카드(색 그림자) + 왼쪽 날짜 칸."""
    from PIL import Image, ImageDraw
    W, H = 1200, 630
    c = color_of(meta["slug"])
    img = Image.new("RGB", (W, H), PAGE)
    d = ImageDraw.Draw(img)
    # 깃발 줄
    d.rectangle((0, 38, W, 43), fill=INK)
    x, i = -10, 0
    while x < W:
        d.polygon([(x, 44), (x + 64, 44), (x + 32, 96)], fill=POP[i % len(POP)])
        x += 70; i += 1
    # 카드 (색 그림자 + 흰 면 + 검은 테두리)
    L, T, R, B = 60, 138, 1126, 566
    d.rounded_rectangle((L + 14, T + 14, R + 14, B + 14), radius=40, fill=c)
    d.rounded_rectangle((L, T, R, B), radius=40, fill=(255, 255, 255), outline=INK, width=6)
    # 날짜 칸
    tx = L + 30
    dl = date_lines(meta)
    if dl:
        DL, DT, DR, DB = L + 30, T + 30, L + 340, B - 30
        d.rounded_rectangle((DL, DT, DR, DB), radius=28, fill=c)
        fg = INK if c in ((242, 169, 0), (255, 142, 60)) else (255, 255, 255)
        top, big = dl
        size = 64
        while d.textlength(top, font=_jua(size)) > (DR - DL - 30):
            size -= 4
        f1 = _jua(size)
        size = 132
        while d.textlength(big, font=_jua(size)) > (DR - DL - 36):
            size -= 6
        f2 = _jua(size)
        cx, cy = (DL + DR) / 2, (DT + DB) / 2
        d.text((cx, cy - f2.size * 0.5 - 22), top, font=f1, fill=fg, anchor="mm")
        d.text((cx, cy + f1.size * 0.5 + 6), big, font=f2, fill=fg, anchor="mm")
        tx = DR + 40
    maxw = R - 36 - tx
    y = T + 40
    # 지역 표시
    if meta.get("place"):
        fp = _noto(30)
        pw = d.textlength(meta["place"], font=fp) + 44
        d.rounded_rectangle((tx, y, tx + pw, y + 52), radius=26, fill=INK)
        d.text((tx + 22, y + 26), meta["place"], font=fp, fill=(255, 255, 255), anchor="lm")
        y += 76
    # 제목 (최대 4줄)
    title = meta.get("thumb_title") or meta["title"]
    size = 64
    while size > 32:
        ft = _noto(size)
        lines = _wrap(d, title, ft, maxw)
        if len(lines) <= 4 and all(d.textlength(l, font=ft) <= maxw for l in lines) and y + len(lines) * size * 1.32 <= B - 78:
            break
        size -= 3
    for line in lines[:4]:
        d.text((tx, y), line, font=ft, fill=INK)
        y += size * 1.32
    fb = _jua(32)
    d.text((R - 36, B - 34), "매일매일e축제", font=fb, fill=SOFT, anchor="rs")
    img.save(dest, "PNG", optimize=True)
    return dest


def _download(url, dest):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if len(data) < 5000:
        raise ValueError("사진 파일이 너무 작음")
    Path(dest).write_bytes(data)
    return dest


def tour_photo(meta):
    """TOURAPI_KEY 가 있으면 한국관광공사에서 축제 이름으로 대표 사진을 찾는다. (주소, 출처문구) 또는 None.
    공공누리 제1·3유형(상업 이용 가능)만 쓰고, 원본 그대로 쓴다. 이름이 조금 달라도(띄어쓰기 등) 찾도록 몇 가지로 검색한다."""
    import difflib
    import re
    key = os.environ.get("TOURAPI_KEY")
    kw = (meta.get("keyword") or "").strip()
    if not key or not kw:
        return None
    key = urllib.parse.unquote(key)   # 인증키가 이미 %로 인코딩된 형태여도 한 번만 인코딩되게
    norm = lambda t: re.sub(r"[\s·,.:()\-_/]|제?\d+회|20\d\d", "", t or "")
    words = kw.split()
    tries = [kw, kw.replace(" ", "")] + ([" ".join(words[-2:])] if len(words) > 2 else []) + ([words[-1]] if len(words) > 1 and len(words[-1]) >= 4 else [])
    want = norm(kw)
    seen = set()
    for word in tries:
        if word in seen:
            continue
        seen.add(word)
        q = urllib.parse.urlencode({"serviceKey": key, "MobileOS": "ETC", "MobileApp": "efestival", "_type": "json",
                                    "keyword": word, "contentTypeId": 15, "numOfRows": 20})
        items = None
        for base in ("https://apis.data.go.kr", "http://apis.data.go.kr"):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{base}/B551011/KorService2/searchKeyword2?{q}", headers=UA), timeout=40) as r:
                    body = json.loads(r.read().decode())["response"]["body"]["items"]
                items = body["item"] if isinstance(body, dict) else []
                break
            except Exception as e:  # noqa: BLE001
                print("  (관광공사 사진 조회 실패)", str(e)[:100])
        for it in items or []:
            t = norm(it.get("title"))
            ok = len(t) >= 4 and (want in t or t in want or difflib.SequenceMatcher(None, want, t).ratio() >= 0.85)
            if ok and it.get("firstimage") and it.get("cpyrhtDivCd") in ("Type1", "Type3"):
                n = "제1유형" if it["cpyrhtDivCd"] == "Type1" else "제3유형"
                return it["firstimage"], f"사진: 한국관광공사 (공공누리 {n})"
    return None


def fetch_photo(meta, workdir):
    """본문 사진 1장을 내려받아 (파일경로, 출처문구) 를 돌려준다. 없거나 실패하면 None.
    관광공사 사진은 '변경금지' 조건이라 자르거나 글씨를 얹지 않고 원본 그대로 쓴다."""
    workdir = Path(workdir)
    try:
        if not meta.get("photo_url"):
            found = tour_photo(meta)
            if found:
                meta = dict(meta, photo_url=found[0], photo_credit=found[1])
        if meta.get("photo_url"):
            ext = ".png" if meta["photo_url"].lower().split("?")[0].endswith(".png") else ".jpg"
            p = _download(meta["photo_url"], workdir / f"{meta['slug']}-photo{ext}")
            return p, meta.get("photo_credit") or "사진: 한국관광공사"
        key, q = os.environ.get("PIXABAY_API_KEY"), meta.get("photo_query")
        if key and q:
            url = "https://pixabay.com/api/?" + urllib.parse.urlencode({
                "key": key, "q": q, "image_type": "photo", "orientation": "horizontal", "safesearch": "true",
                "min_width": 1000, "per_page": 20, "order": "popular"})
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                hits = json.loads(r.read().decode()).get("hits", [])
            if hits:
                h = int(hashlib.md5(meta["slug"].encode()).hexdigest(), 16)
                hit = hits[h % min(len(hits), 5)]
                p = _download(hit.get("webformatURL") or hit["largeImageURL"], workdir / f"{meta['slug']}-photo.jpg")
                return p, "참고 사진 (실제 축제 현장과 다를 수 있어요)"
            print(f"  (소재 사진 없음: '{q}')")
    except Exception as e:  # noqa: BLE001
        print("  (본문 사진 건너뜀)", str(e)[:120])
    return None


def photo_figure(src, alt, credit):
    return (f'<figure class="ef-photo" style="margin:28px 0;text-align:center">'
            f'<img src="{src}" alt="{alt}" loading="lazy" style="max-width:100%;height:auto;border-radius:14px">'
            f'<figcaption style="font-size:13px;color:#777;margin-top:8px">{credit}</figcaption></figure>')


def insert_photo(body, figure_html):
    """요약 상자 바로 뒤(없으면 첫 문단 뒤)에 사진을 넣는다."""
    chunks = body.split("\n\n")
    at = next((i for i, c in enumerate(chunks) if c.strip().startswith('<div class="summary">')), None)
    if at is None:
        at = next((i for i, c in enumerate(chunks) if c.strip().startswith("<p")), 0)
    chunks.insert(at + 1, figure_html)
    return "\n\n".join(chunks)


# ── 축제 캘린더(fc.qjawnsl112.com)로 보내는 안내 ──
def calendar_banner(url, name):
    """본문 중간에 넣는 작은 안내 상자: 한 줄 문구 + 버튼. 문구는 휴대폰에서도 한 줄에 들어가게 짧게."""
    return (f'<div class="ef-cal-mini" style="margin:30px 0;padding:16px 12px 18px;border-radius:16px;background:#fff8ec;'
            f'border:2px dashed #e63995;text-align:center">'
            f'<p style="margin:0 0 12px;font-size:16px;font-weight:800;color:#23262d;line-height:1.4">다른 날짜 축제도 궁금하다면?</p>'
            f'<a href="{url}" target="_blank" rel="noopener" style="display:inline-block;padding:12px 22px;border-radius:12px;'
            f'background:#e63995;color:#fff;font-weight:800;font-size:16px;line-height:1.3;text-decoration:none;'
            f'border:2px solid #23262d;white-space:nowrap">🗓️ {name} 보기</a></div>')


def calendar_card(url, name):
    """글 끝에 넣는 큰 안내 상자."""
    return (f'<div class="ef-cal" style="margin:40px 0 32px;padding:24px 18px;border:2px solid #23262d;border-radius:18px;'
            f'background:#fff8ec;box-shadow:5px 5px 0 #e63995;text-align:center">'
            f'<p style="margin:0 0 4px;font-size:15px;color:#5b606a">이번 주말엔 어디서 무슨 축제가 열릴까?</p>'
            f'<p style="margin:0 0 16px;font-size:21px;font-weight:800;color:#23262d">전국 축제, 날짜별로 한눈에</p>'
            f'<a href="{url}" target="_blank" rel="noopener" style="display:inline-block;padding:15px 28px;'
            f'border-radius:14px;background:#e63995;color:#fff;font-weight:800;font-size:18px;line-height:1.3;'
            f'text-decoration:none;border:2px solid #23262d">🗓️ {name} 보러 가기</a></div>')


def insert_banner(body, banner_html):
    """두 번째 큰 소제목(h2)의 첫 문단 뒤에 한 줄 안내를 넣는다. 소제목이 2개 미만이면 넣지 않는다."""
    chunks = body.split("\n\n")
    h2s = [i for i, c in enumerate(chunks) if c.strip().startswith("<h2")]
    if len(h2s) < 2:
        return body
    at = h2s[1] + 1
    while at < len(chunks) and not chunks[at].strip().startswith("<p"):
        at += 1
    chunks.insert(min(at + 1, len(chunks)), banner_html)
    return "\n\n".join(chunks)
