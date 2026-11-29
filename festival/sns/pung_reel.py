"""풍등이(마스코트)가 곧 열리는 축제를 소개하는 릴스 영상 만들기.

장면: 인트로 → 축제별 장면(한국관광공사 사진 원본 그대로 + 이름·날짜·지역 + 풍등이 말풍선) → 마무리
  - 사진은 자르거나 색을 바꾸지 않고 비율 그대로 액자에 넣는다(공공누리 '변경금지' 조건). 사진 아래에 출처를 쓴다.
  - 공식 사진이 없는 축제는 사진 자리를 풍등이가 크게 차지하는 장면으로 대신한다.
  - 규격 1080×1920(9:16). 인스타가 가리는 위 250px·아래 340px, 오른쪽 가장자리 밖에 내용을 둔다.
"""
import datetime as dt
import io
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "pung"))
import pung_motion as pm  # noqa: E402

W, H, FPS = 1080, 1920, 30
BG = (255, 244, 214)
BROWN, ORG, SUB = (84, 54, 28), (230, 110, 40), (130, 95, 60)
XFADE = 0.25
SPRITE = Image.open(HERE / "pung" / "pung1.png").convert("RGBA")

_FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
]
_FONT_REG = [p.replace("Bold", "Medium") for p in _FONT_CANDIDATES] + [p.replace("Bold", "Regular") for p in _FONT_CANDIDATES]


def _font(bold, size):
    for p in (_FONT_CANDIDATES if bold else _FONT_REG):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    fallback = HERE.parent / "fonts" / "Jua-Regular.ttf"
    return ImageFont.truetype(str(fallback), size)


def _wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split(" "):
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=f) <= maxw:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = ""
        for ch in w:
            if d.textlength(cur + ch, font=f) > maxw and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
    lines.append(cur)
    return lines


def _center(d, y, text, f, fill, maxw=940):
    for ln in _wrap(d, text, f, maxw):
        d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=fill)
        y += int(f.size * 1.28)
    return y


def _left(d, y, text, f, fill, x=60, maxw=660):
    for ln in _wrap(d, text, f, maxw):
        d.text((x, y), ln, font=f, fill=fill)
        y += int(f.size * 1.28)
    return y


def _md(d):
    return f"{d.month}월 {d.day}일"


def status_text(start, end, today):
    if start > today:
        n = (start - today).days
        return "오늘 시작해요!" if n == 0 else ("내일 시작해요!" if n == 1 else f"{n}일 뒤에 시작해요!")
    n = (end - today).days
    return "오늘이 마지막 날이에요!" if n == 0 else f"지금 한창! 마감까지 {n}일"


def photo_frame(data, box=(960, 760)):
    """사진 원본 비율 그대로 액자에 넣는다(자르기·보정 없음)."""
    im = Image.open(io.BytesIO(data)).convert("RGB")
    s = min(box[0] / im.width, box[1] / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    pad = 16
    fr = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(fr).rounded_rectangle([0, 0, fr.width - 1, fr.height - 1], 26, fill=(255, 255, 255, 255))
    fr.paste(im, (pad, pad))
    return fr


def _paste_char(base, motion, t, cell, cx, bottom_y, hf):
    layer = pm.place(SPRITE, motion, t, (cell, cell), anchor=(0.5, 0.80), height_frac=hf)
    base.alpha_composite(layer, (int(cx - cell / 2), int(bottom_y - cell * 0.80)))


def _bubble(d, status, extra, x0, x1, tail):
    y0, y1 = 1460, 1570
    d.rounded_rectangle([x0, y0, x1, y1], 40, fill=(255, 255, 255), outline=(230, 190, 120), width=4)
    if tail:
        d.polygon([(x1 - 2, y0 + 30), (x1 + 40, y0 + 62), (x1 - 2, y0 + 70)], fill=(255, 255, 255))
        d.line([(x1 - 2, y0 + 30), (x1 + 40, y0 + 62), (x1 - 2, y0 + 70)], fill=(230, 190, 120), width=4)
        d.line([(x1 - 4, y0 + 34), (x1 - 4, y0 + 66)], fill=(255, 255, 255), width=6)
    cx = (x0 + x1) / 2
    if extra:
        d.text((cx, y0 + 36), status, font=_font(True, 42), fill=BROWN, anchor="mm")
        d.text((cx, y0 + 79), extra, font=_font(False, 30), fill=SUB, anchor="mm")
    else:
        d.text((cx, (y0 + y1) / 2), status, font=_font(True, 44), fill=BROWN, anchor="mm")


def _fit(d, text, f, maxw):
    while text and d.textlength(text, font=f) > maxw:
        text = text[:-1]
    return text


def build_scenes(fests, photos, today):
    """장면 목록. 각 장면: dict(kind, dur, motion, base(RGBA 배경), char=(cell,cx,bottom,hf)) """
    scenes = []
    f = _font
    # 인트로
    b = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(b)
    _center(d, 330, "이번 주", f(True, 130), BROWN)
    _center(d, 500, "어디 가지?", f(True, 170), ORG)
    scenes.append(dict(dur=2.2, motion="bounce", base=b, char=(1000, W / 2, 1540, 0.50)))
    motions = ["sway", "bounce", "pulse", "sway"]
    for k, (d0, photo) in enumerate(zip(fests, photos)):
        b = Image.new("RGBA", (W, H), BG + (255,))
        d = ImageDraw.Draw(b)
        status = status_text(d0["start"], d0["end"], today)
        extra = " · ".join(x for x in [d0.get("fee_sub") or "", d0.get("venue_short") or ""] if x)
        extra = _fit(d, extra, f(False, 30), 580)
        region = d0.get("region") or ""
        title = re.sub(r"\s*20\d\d.*$", "", d0["name"]).strip() or d0["name"]
        date = f"{_md(d0['start'])} ~ {_md(d0['end'])}" if d0["end"] != d0["start"] else _md(d0["start"])
        if photo is not None:
            fr = photo_frame(photo)
            x, y = (W - fr.width) // 2, 255
            sh = Image.new("RGBA", fr.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle([0, 0, fr.width - 1, fr.height - 1], 26, fill=(120, 80, 30, 50))
            b.alpha_composite(sh, (x + 8, y + 12))
            b.alpha_composite(fr, (x, y))
            cf, ct = f(False, 30), "사진: 한국관광공사"
            d.text((x + fr.width - d.textlength(ct, font=cf), y + fr.height + 6), ct, font=cf, fill=SUB)
            ty = y + fr.height + 52
            ty = _left(d, ty, title, f(True, 76), BROWN)
            ty = _left(d, ty + 2, date, f(True, 56), ORG)
            _left(d, ty + 2, region, f(False, 40), SUB)
            _bubble(d, status, extra, 60, 695, tail=True)
            char = (520, 870, 1570, 0.54)
        else:   # 사진 없는 축제: 풍등이가 크게
            ty = _center(d, 330, title, f(True, 86), BROWN)
            ty = _center(d, ty + 4, date, f(True, 64), ORG)
            _center(d, ty + 2, region, f(False, 44), SUB)
            _bubble(d, status, extra, 140, 940, tail=False)
            char = (900, W / 2, 1420, 0.50)
        scenes.append(dict(dur=2.7, motion=motions[k % 4], base=b, char=char))
    # 마무리
    b = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(b)
    _center(d, 330, "다음 축제 정보는", f(True, 84), BROWN)
    _center(d, 440, "풍등이가 알려줄게!", f(True, 104), ORG)
    _center(d, 1270, "@daily_efestival", f(True, 68), BROWN)
    _center(d, 1370, "전국 축제 캘린더는 프로필 링크에서", f(False, 44), SUB)
    scenes.append(dict(dur=2.4, motion="pulse", base=b, char=(800, W / 2, 1230, 0.62)))
    return scenes


def _frame(sc, i):
    per = {"idle": 1.0, "bounce": 1.6, "sway": 1.6, "pulse": 1.6}[sc["motion"]]
    t = ((i / FPS) / per) % 1.0
    img = sc["base"].copy()
    cell, cx, bottom, hf = sc["char"]
    _paste_char(img, sc["motion"], t, cell, cx, bottom, hf)
    return img


def total_seconds(scenes):
    return sum(s["dur"] for s in scenes) - XFADE * (len(scenes) - 1)


def render_video(scenes, bgm_path, out_path):
    total = total_seconds(scenes)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(bgm_path), "-t", f"{total:.2f}", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out_path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    xf = round(XFADE * FPS)
    for si, sc in enumerate(scenes):
        n = round(sc["dur"] * FPS)
        for i in range(n):
            if si < len(scenes) - 1 and i >= n - xf:
                continue   # 다음 장면 앞부분에서 겹쳐 그린다
            cur = _frame(sc, i)
            if si > 0 and i < xf:
                prev_n = round(scenes[si - 1]["dur"] * FPS)
                prev = _frame(scenes[si - 1], prev_n - xf + i)
                cur = Image.blend(prev.convert("RGB"), cur.convert("RGB"), (i + 1) / xf)
            p.stdin.write(cur.convert("RGB").tobytes())
    p.stdin.close()
    err = p.stderr.read().decode()[-400:]
    if p.wait() != 0:
        raise RuntimeError("ffmpeg 실패: " + err)
    return total
