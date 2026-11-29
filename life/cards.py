"""알쓸생활 본문 그림(정보 카드) 만들기 — 글 HTML에서 내용을 뽑아 주제 색 카드로 그린다.
  build_cards(body, category, keyword, outdir) → [(위치표시, 파일경로, alt), ...]
카드 종류: ① 핵심 요약(요약 상자 내용) ② 소제목마다 '핵심 한 줄'(그 구간의 첫 형광펜 문구) ③ 순서 카드(<ol> 이 있을 때)
"""
import html as _html, os, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PAL = {  # bg / mid / ink / deep
    "admin":   ((253, 238, 232), (240, 153, 123), (138, 52, 21), (196, 87, 44)),
    "saving":  ((227, 246, 239), (93, 202, 165), (10, 91, 71), (22, 134, 106)),
    "welfare": ((239, 238, 254), (175, 169, 236), (63, 55, 146), (90, 80, 184)),
    "season":  ((251, 240, 220), (239, 176, 79), (111, 67, 7), (169, 105, 12)),
}
NAMES = {"admin": "생활 행정", "saving": "요금 절약", "welfare": "복지 지원", "season": "계절 생활"}
CJK = ["/usr/share/fonts/opentype/noto/NotoSansCJK-{w}.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-{w}.ttc"]
W, PAD = 900, 56   # 휴대폰에서 약 310px 로 줄어도 읽히게: 본문 글씨 42px 이상


def _font(weight, size):
    for pat in CJK:
        p = pat.format(w=weight)
        if os.path.exists(p):
            return ImageFont.truetype(p, size, index=1)   # index=1 = 한국어
    raise RuntimeError("한글 폰트(Noto Sans CJK)가 없습니다")


def _jua(size):
    return ImageFont.truetype(str(HERE / "fonts" / "Jua-Regular.ttf"), size)


def _text(s):
    return _html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def _wrap(d, text, font, maxw):
    """낱말 단위로 줄바꿈(낱말이 너무 길면 글자 단위)."""
    lines, cur = [], ""
    for word in text.split(" "):
        test = (cur + " " + word).strip()
        if d.textlength(test, font=font) <= maxw:
            cur = test
            continue
        if cur:
            lines.append(cur)
        cur = word
        while d.textlength(cur, font=font) > maxw:
            i = len(cur)
            while d.textlength(cur[:i], font=font) > maxw:
                i -= 1
            lines.append(cur[:i]); cur = cur[i:]
    if cur:
        lines.append(cur)
    return lines


def _canvas(h, cat):
    bg, mid, ink, deep = PAL[cat]
    img = Image.new("RGB", (W, h), bg)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((16, 16, W - 16, h - 16), radius=34, outline=mid, width=5)
    return img, d


def _header(d, cat, label):
    bg, mid, ink, deep = PAL[cat]
    f = _jua(38)
    d.ellipse((PAD, 58, PAD + 30, 88), fill=mid)
    d.text((PAD + 44, 52), label, font=f, fill=ink)
    brand = "알쓸생활"
    d.text((W - PAD - d.textlength(brand, font=f), 52), brand, font=f, fill=mid)
    d.line((PAD, 116, W - PAD, 116), fill=mid, width=4)
    return 150


def _measure():
    return ImageDraw.Draw(Image.new("RGB", (10, 10)))


def summary_card(items, cat, dest):
    """items: [(굵은 머리말, 나머지 설명), ...]"""
    bg, mid, ink, deep = PAL[cat]
    fb, fr = _font("Bold", 48), _font("Regular", 42)
    m = _measure(); rows = [(head, _wrap(m, rest, fr, W - 2 * PAD - 44)) for head, rest in items]
    h = 150 + sum(70 + len(r) * 62 + 30 for _, r in rows) + 36
    img, d = _canvas(h, cat); y = _header(d, cat, "한눈에 보는 핵심")
    for head, lines in rows:
        d.rounded_rectangle((PAD, y + 18, PAD + 24, y + 42), radius=7, fill=deep)
        d.text((PAD + 44, y - 6), head, font=fb, fill=ink); y += 70
        for ln in lines:
            d.text((PAD + 44, y), ln, font=fr, fill=(40, 44, 50)); y += 62
        y += 30
    img.save(dest, "PNG", optimize=True)


def quote_card(text, section, cat, dest):
    """소제목 구간의 핵심 한 줄."""
    bg, mid, ink, deep = PAL[cat]
    fq = _font("Bold", 60)
    m = _measure(); lines = _wrap(m, text, fq, W - 2 * PAD)
    while len(lines) > 4 and fq.size > 46:
        fq = _font("Bold", fq.size - 4); lines = _wrap(m, text, fq, W - 2 * PAD)
    lh = int(fq.size * 1.55)
    h = 150 + 24 + len(lines) * lh + 56
    img, d = _canvas(h, cat); y = _header(d, cat, "핵심 한 줄") + 24
    for ln in lines:
        tw = d.textlength(ln, font=fq)
        d.rectangle((PAD - 6, y + int(lh * 0.56), PAD + tw + 6, y + int(lh * 0.84)), fill=_mix(bg, mid, 0.55))
        d.text((PAD, y), ln, font=fq, fill=ink); y += lh
    img.save(dest, "PNG", optimize=True)


def steps_card(steps, cat, dest, label="순서대로 따라 하기"):
    """steps: [(단계 이름, 설명), ...] — 이름이 비어 있으면 설명을 굵게(2줄까지)."""
    bg, mid, ink, deep = PAL[cat]
    fb, fr, fn = _font("Bold", 44), _font("Regular", 38), _jua(42)
    m = _measure(); rows = []; tw = W - 2 * PAD - 92
    for t, desc in steps:
        if t:
            rows.append((_wrap(m, t, fb, tw)[:2], _wrap(m, desc, fr, tw)[:3]))
        else:
            rows.append((_wrap(m, desc, fb, tw)[:3], []))
    h = 150 + sum(len(t) * 62 + 4 + len(r) * 54 + 34 for t, r in rows) + 30
    img, d = _canvas(h, cat); y = _header(d, cat, label)
    for i, (t, lines) in enumerate(rows, 1):
        d.ellipse((PAD, y + 2, PAD + 64, y + 66), fill=deep)
        n = str(i); d.text((PAD + 32 - d.textlength(n, font=fn) / 2, y + 12), n, font=fn, fill=(255, 255, 255))
        yy = y
        for ln in t:
            d.text((PAD + 92, yy), ln, font=fb, fill=ink); yy += 62
        yy += 4
        for ln in lines:
            d.text((PAD + 92, yy), ln, font=fr, fill=(40, 44, 50)); yy += 54
        y = yy + 34
    img.save(dest, "PNG", optimize=True)


def _mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def build_cards(body, cat, keyword, outdir, slug="post"):
    """body 에서 카드 재료를 뽑아 그리고, 넣을 자리 정보를 돌려준다.
    반환: [(kind, anchor, path, alt)] — kind: 'summary'(요약 상자 뒤) / 'quote'(그 h3 바로 뒤) / 'steps'(그 <ol> 뒤)"""
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True); out = []
    # ① 요약 상자
    m = re.search(r"한눈에 보는 핵심</p>\s*<ul[^>]*>(.*?)</ul>", body, re.S)
    if m:
        items = []
        for li in re.findall(r"<li>(.*?)</li>", m.group(1), re.S):
            h = re.match(r"\s*<strong>(.*?)</strong>(.*)", li, re.S)
            items.append((_text(h.group(1)).rstrip(":"), _text(h.group(2))) if h else (_text(li)[:18], _text(li)))
        p = outdir / f"{slug}-summary.png"; summary_card(items, cat, p)
        out.append(("summary", None, p, f"{keyword} 핵심 요약"))
    # ② 소제목별 핵심 한 줄
    parts = re.split(r"(<h3>.*?</h3>)", body, flags=re.S)
    n = 0
    for i in range(1, len(parts), 2):
        title = _text(parts[i]); seg = parts[i + 1] if i + 1 < len(parts) else ""
        manual = re.match(r"\s*<!--\s*카드:\s*(.*?)\s*-->", seg, re.S)
        hl = re.search(r'<strong class="hl">(.*?)</strong>', seg, re.S)
        if not (manual or hl):
            continue
        n += 1
        if manual:
            p = outdir / f"{slug}-point{n}.png"; quote_card(_text(manual.group(1)), title, cat, p)
            out.append(("quote", parts[i], p, f"{keyword} - {title}"))
            continue
        line = _text(hl.group(1))
        para = re.search(r"<(?:p|li)[^>]*>(?:(?!</(?:p|li)>).)*?" + re.escape(hl.group(0)) + r".*?</(?:p|li)>", seg, re.S)
        if para:
            for sent in re.split(r"(?<=[.!?])\s+", _text(para.group(0))):
                if line in sent and len(sent) <= 70:
                    line = sent.rstrip(".")
                    break
        p = outdir / f"{slug}-point{n}.png"; quote_card(line, title, cat, p)
        out.append(("quote", parts[i], p, f"{keyword} - {title}"))
    # ③ 순서 카드 (첫 번째 <ol>)
    ol = re.search(r"<ol>(.*?)</ol>", body, re.S)
    if ol:
        steps = []
        for li in re.findall(r"<li>(.*?)</li>", ol.group(1), re.S):
            h = re.match(r"\s*<strong>(.*?)</strong>(.*)", li, re.S)
            steps.append((_text(h.group(1)).rstrip(":"), _text(h.group(2))) if h else ("", _text(li)))
        if 2 <= len(steps) <= 7:
            p = outdir / f"{slug}-steps.png"; steps_card(steps, cat, p)
            out.append(("steps", ol.group(0), p, f"{keyword} 순서 정리"))
    return out


def hl_color(cat):
    """본문 형광펜 색(주제 색을 진하게 섞은 값) — #rrggbb"""
    bg, mid, ink, deep = PAL[cat]
    return "#%02x%02x%02x" % _mix(bg, mid, 0.6)
