"""풍등이(풍등 요정) 단순 동작 4종. 스프라이트(RGBA)를 부드럽게(서브픽셀) 변형해 캔버스에 올린다.
- 흔들림 방지: 2배 크기로 그린 뒤 줄여서 정수 반올림 떨림이 없게 한다.
"""
import math
import numpy as np
from PIL import Image

SS = 2  # supersample


def ease(t):  # smooth 0..1..0 loop helper (cosine)
    return 0.5 - 0.5 * math.cos(2 * math.pi * t)


def motion_params(name, t):
    """t in [0,1) loop. returns (scale_x, scale_y, rot_deg, dy_frac) ; dy_frac = up(+) as fraction of sprite height"""
    if name == "idle":      # 숨쉬기: 아주 살짝 늘었다 줄었다
        e = ease(t)
        return 1 - 0.012 * e, 1 + 0.03 * e, 0.0, 0.0
    if name == "bounce":    # 통통: 위로 튀고 착지할 때 납작
        # 0..0.7 점프(포물선), 0.7..1 착지 squash
        if t < 0.7:
            u = t / 0.7
            h = 4 * u * (1 - u)          # 0..1..0
            return 1 - 0.04 * h, 1 + 0.07 * h, 0.0, 0.32 * h
        u = (t - 0.7) / 0.3
        s = math.sin(math.pi * u)         # squash
        return 1 + 0.10 * s, 1 - 0.12 * s, 0.0, 0.0
    if name == "sway":      # 좌우로 살랑
        return 1.0, 1.0, 7.0 * math.sin(2 * math.pi * t), 0.0
    if name == "pulse":     # 커졌다 작아졌다
        e = ease(t)
        k = 1 + 0.14 * e
        return k, k, 0.0, 0.0
    raise ValueError(name)


def place(sprite, name, t, canvas_size, anchor=(0.5, 0.80), height_frac=0.62):
    """RGBA 레이어를 canvas_size(w,h)로 반환. 스프라이트 하단 중앙을 기준점으로 변형."""
    W, H = canvas_size
    sx, sy, rot, dy = motion_params(name, t)
    sh = H * height_frac * SS                      # 기본 높이(supersampled)
    base = sh / sprite.height
    sp = sprite.resize((max(1, round(sprite.width * base)), max(1, round(sprite.height * base))), Image.LANCZOS)
    pw, ph = sp.size
    # 확대/회전은 큰 여유 캔버스에서 한 번의 affine 로 처리
    pad = int(max(pw, ph) * 0.6)
    big = Image.new("RGBA", (pw + 2 * pad, ph + 2 * pad), (0, 0, 0, 0))
    big.paste(sp, (pad, pad))
    # 변환 중심 = 스프라이트 하단 중앙
    cx, cy = pad + pw / 2, pad + ph
    th = math.radians(rot)
    c, s = math.cos(th), math.sin(th)
    # 출력→입력 역변환 (scale 후 rotate)
    # input = R^-1 * S^-1 * (output - center) + center
    a = c / sx;  b = s / sx
    d = -s / sy; e = c / sy
    # PIL affine: (a,b,c0,d,e,f) maps output (x,y)->input
    # x_in = a*(x-cx) + b*(y-cy) + cx ; y_in = d*(x-cx) + e*(y-cy) + cy
    c0 = cx - a * cx - b * cy
    f0 = cy - d * cx - e * cy + dy * sh      # 위로 dy*sh 만큼: 입력 y 가 그만큼 커진다(서브픽셀 이동)
    tr = big.transform(big.size, Image.AFFINE, (a, b, c0, d, e, f0), resample=Image.BICUBIC)
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    ax, ay = anchor[0] * W * SS, anchor[1] * H * SS
    layer.paste(tr, (int(round(ax - cx)), int(round(ay - cy))), tr)  # 고정 정수 오프셋(프레임마다 동일)
    return layer.resize((W, H), Image.LANCZOS)
