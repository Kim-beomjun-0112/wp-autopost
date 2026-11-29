#!/usr/bin/env python3
"""마라톤 매거진 사이트 아이콘(512px)과 기본 공유 이미지(1200x630) 만들기.
python make_brand.py <저장폴더>   (올리기는 brand_setup.py)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import mkit  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

INK, YELLOW, WHITE = (16, 16, 18), (242, 194, 0), (255, 255, 255)


def archivo(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return mkit._noto(size)


def icon_shape(S, scale=4):
    """run-42195.com 파비콘과 같은 모양: 왼쪽 아래가 둥글게 파인 노란 타일 + R."""
    W = S * scale
    m = Image.new("L", (W, W), 0)
    d = ImageDraw.Draw(m)
    r = int(W * 16 / 144)
    d.rounded_rectangle((0, 0, W, W), radius=r, fill=255)
    cut = Image.new("L", (W, W), 0)
    cd = ImageDraw.Draw(cut)
    cd.rectangle((0, W // 2, W // 2, W), fill=255)          # 왼쪽 아래 사분면을 큰 원호로
    q = Image.new("L", (W, W), 0)
    qd = ImageDraw.Draw(q)
    qd.rectangle((0, W // 2, W // 2, W), fill=255)
    qd.pieslice((0, 0, W, W), 90, 180, fill=0)               # 원호 안쪽은 유지
    m.paste(0, (0, 0), q)
    tile = Image.new("RGBA", (W, W), YELLOW + (255,))
    tile.putalpha(m)
    f = archivo(int(W * 0.74))
    ImageDraw.Draw(tile).text((W * 0.53, W * 0.50), "R", font=f, fill=INK, anchor="mm")
    return tile.resize((S, S), Image.LANCZOS)


def make_og(dest):
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    for k in range(4):
        d.arc((560 + k * 40, 140 + k * 40, 1500 - k * 40, 1180 - k * 40), 180, 270, fill=(46, 46, 52), width=3)
    d.rectangle((0, 0, 14, H), fill=YELLOW)
    img.paste(icon_shape(72), (80, 56), icon_shape(72))
    fb = mkit._noto(34)
    d.text((170, 92), "RUN", font=fb, fill=WHITE, anchor="lm")
    d.text((170 + d.textlength("RUN ", font=fb), 92), "42195", font=fb, fill=YELLOW, anchor="lm")
    chip, fc = "마라톤 매거진", mkit._noto(28)
    cw = d.textlength(chip, font=fc) + 44
    d.rounded_rectangle((80, 215, 80 + cw, 267), radius=26, outline=YELLOW, width=3)
    d.text((102, 241), chip, font=fc, fill=YELLOW, anchor="lm")
    ft = mkit._noto(76)
    d.text((80, 300), "마라톤, 달리기 전에", font=ft, fill=WHITE)
    d.text((80, 300 + 105), "한 번에 확인", font=ft, fill=YELLOW)
    d.text((80, 530), "대회 일정 · 준비물 · 러닝화 · 회복 가이드", font=mkit._noto(28), fill=(170, 170, 176))
    img.save(dest, "PNG", optimize=True)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    icon_shape(512).save(out / "run42195-site-icon.png")
    make_og(out / "run42195-og-default.png")
    print("ok", out)
