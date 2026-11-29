"""RUN42195 마라톤 매거진 전용 대표 이미지 도구.

머리말에서 쓰는 항목(없어도 됨)
  date_start / date_end : 2026-10-14 형식. 대회 글 대표 이미지의 날짜 칸.
  place                 : "서울 여의도" 처럼 짧게. 대표 이미지의 지역 표시.
"""
import datetime as dt
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
INK, PAGE, SOFT = (16, 16, 18), (255, 255, 255), (120, 124, 132)
YELLOW = (242, 194, 0)
CAT_RGB = {"race": YELLOW, "shoes": YELLOW, "running": YELLOW}
CAT_NAME = {"race": "마라톤 대회", "shoes": "러닝화·장비", "running": "러닝 이야기"}


def _noto(size):
    from PIL import ImageFont
    for p in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size, index=1)
    raise RuntimeError("한글 폰트(Noto Sans CJK)를 찾을 수 없습니다")


def _jua(size):
    from PIL import ImageFont
    return ImageFont.truetype(str(HERE / "fonts" / "Jua-Regular.ttf"), size)


def date_lines(meta):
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
    """1200x630: 검정 바탕 + 은은한 트랙 선 + 노란 날짜 칸(대회 글). run-42195.com 과 같은 검정·노랑."""
    from PIL import Image, ImageDraw
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    for k in range(4):                        # 오른쪽 아래에서 올라오는 트랙 곡선 느낌의 얇은 선
        d.arc((560 + k * 40, 140 + k * 40, 1500 - k * 40, 1180 - k * 40), 180, 270, fill=(46, 46, 52), width=3)
    d.rectangle((0, 0, 14, H), fill=YELLOW)   # 왼쪽 노란 막대
    L, T, R, B = 80, 80, 1120, 550
    tx = L + 20
    dl = date_lines(meta)
    if dl:
        DL, DT, DR, DB = L, T + 70, L + 300, B - 50
        d.rounded_rectangle((DL, DT, DR, DB), radius=30, fill=YELLOW)
        top, big = dl
        size = 60
        while d.textlength(top, font=_jua(size)) > (DR - DL - 30):
            size -= 4
        f1 = _jua(size)
        size = 128
        while d.textlength(big, font=_jua(size)) > (DR - DL - 36):
            size -= 6
        f2 = _jua(size)
        cx, cy = (DL + DR) / 2, (DT + DB) / 2
        d.text((cx, cy - f2.size * 0.5 - 20), top, font=f1, fill=INK, anchor="mm")
        d.text((cx, cy + f1.size * 0.5 + 6), big, font=f2, fill=INK, anchor="mm")
        tx = DR + 50
    maxw = R - tx
    y = T + 66 if dl else T + 40
    chip = meta.get("place") or CAT_NAME.get(meta.get("category"), "")
    if chip:
        fp = _noto(28)
        pw = d.textlength(chip, font=fp) + 40
        d.rounded_rectangle((tx, y, tx + pw, y + 50), radius=25, outline=YELLOW, width=3)
        d.text((tx + 20, y + 25), chip, font=fp, fill=YELLOW, anchor="lm")
        y += 78
    title = meta.get("thumb_title") or meta["title"]
    size = 68
    while size > 32:
        ft = _noto(size)
        lines = _wrap(d, title, ft, maxw)
        if len(lines) <= 4 and all(d.textlength(l, font=ft) <= maxw for l in lines) and y + len(lines) * size * 1.3 <= B - 60:
            break
        size -= 3
    for line in lines[:4]:
        d.text((tx, y), line, font=ft, fill=(255, 255, 255))
        y += size * 1.3
    fb = _noto(30)
    d.text((L, 40 + 6), "RUN", font=fb, fill=(255, 255, 255), anchor="lm")
    d.text((L + d.textlength("RUN ", font=fb), 46), "42195", font=fb, fill=YELLOW, anchor="lm")
    d.text((R, B + 36), "run-42195", font=_noto(24), fill=(150, 150, 156), anchor="rs")
    img.save(dest, "PNG", optimize=True)
    return dest


def run42195_card(url, label, headline):
    """글 끝 'RUN42195 연결' 상자(HTML) — 검정 상자 + 노란 버튼(테마 CSS 로 색이 정해짐)."""
    return (f'<div class="ap-run42195" style="margin:30px 0;padding:24px 20px;border-radius:16px;background:#101012;'
            f'text-align:center"><p style="margin:0 0 12px;font-size:15px;color:#cfcfd4">{headline}</p>'
            f'<a href="{url}" target="_blank" rel="noopener" style="display:inline-block;padding:15px 28px;'
            f'border-radius:14px;background:#F2C200;color:#101012;font-weight:800;font-size:18px;line-height:1.3;'
            f'text-decoration:none">{label}</a></div>')
