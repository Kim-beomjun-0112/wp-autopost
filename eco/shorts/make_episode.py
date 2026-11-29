#!/usr/bin/env python3
"""'출근 전 1분 경제' 쇼츠 한 편을 만든다.

  python3 eco/shorts/make_episode.py eco/shorts/episodes/YYYY-MM-DD.json

입력 json:
{
 "date": "10.23",
 "audio_dir": "/절대/경로/음성폴더",          # 각 줄의 audio 파일(wav, 16k mono)이 있는 곳
 "lines": [
   {"scene": "bed", "who": "H", "text": "여보…\\n8%나 빠졌어", "audio": "h_0",
    "t": [0.3, 3.8], "cam": ["H", 1.3], "popup": ["SK하이닉스 ADR", "-8.07%", "down"], "fx": "shake"},
   ...
 ]
}
- who: H(남편) / W(아내). text 의 \\n 으로 말풍선 줄바꿈(한 줄 15자 안팎, 최대 3줄).
- t: 장면 클립에서 쓸 구간(초). 같은 값이면 그 순간에서 멈춘 화면. scenes.json 의 good 구간 안에서 고른다.
- cam: [대상(W/H/B), 확대 1.0~1.6]. popup 색: up(빨강)/down(파랑)/neu(회색). fx: shake(놀람)/slam(쾅) 또는 생략.
결과: eco/shorts/out/<date 파일명>/final.mp4(원본), upload.mp4(10MB 이하), storyboard.jpg
"""
import functools, json, math, os, random, shutil, subprocess, sys, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SCENES = json.loads((HERE / "scenes.json").read_text(encoding="utf-8"))
W, H, FPS, GAP = 1080, 1920, 30, 0.12
BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
INK = (40, 32, 28); WIFE = (196, 120, 80); HUS = (60, 100, 170)
COLORS = {"up": (224, 56, 56), "down": (40, 104, 220), "neu": (90, 84, 78)}

_fc = {}
def F(p, s):
    if (p, s) not in _fc:
        _fc[(p, s)] = ImageFont.truetype(p, s, index=1)
    return _fc[(p, s)]
def lerp(a, b, t): return a + (b - a) * t
def ease(t): t = max(0, min(1, t)); return 1 - (1 - t) ** 3
def back(t):
    t = max(0, min(1, t)); c = 1.7; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def run(*a): subprocess.run(list(a), check=True)


def bubble(im, who, text, a):
    d = ImageDraw.Draw(im); f = F(BLACK, 54)
    lines = text.split("\n")
    lw = max(d.textlength(l, font=f) for l in lines)
    bw, bh = lw + 90, len(lines) * 74 + 70
    x = 70 if who == "W" else W - 70 - bw
    y = 330 + (1 - a) * 30
    col = WIFE if who == "W" else HUS
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    al = int(255 * min(1, a * 1.5))
    ld.rounded_rectangle([x, y, x + bw, y + bh], 44, fill=(255, 255, 255, al), outline=col + (al,), width=6)
    tx = x + 120 if who == "W" else x + bw - 120
    tip = tx + (-10 if who == "W" else 10)
    ld.polygon([(tx - 30, y + bh - 3), (tx + 30, y + bh - 3), (tip, y + bh + 60)], fill=(255, 255, 255, al))
    ld.line([(tx - 30, y + bh), (tip, y + bh + 60), (tx + 30, y + bh)], fill=col + (al,), width=6)
    name = "아내" if who == "W" else "남편"
    nw = ld.textlength(name, font=F(BOLD, 30))
    ld.rounded_rectangle([x + 30, y - 26, x + 30 + nw + 36, y + 22], 24, fill=col + (al,))
    ld.text((x + 48, y - 23), name, font=F(BOLD, 30), fill=(255, 255, 255, al))
    for i, l in enumerate(lines):
        ld.text((x + 45, y + 34 + i * 74), l, font=f, fill=INK + (al,))
    im.alpha_composite(lay)
    return bw


def popup(im, data, a):
    k, v, col = data[0], data[1], COLORS.get(data[2], data[2] if isinstance(data[2], tuple) else COLORS["neu"])
    s = back(a)
    if s <= 0:
        return
    fv = F(BLACK, 104)
    vw = ImageDraw.Draw(im).textlength(v, font=fv)
    pw = int(max(760, vw + 120))
    lay = Image.new("RGBA", (pw, 230), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    ld.rounded_rectangle([0, 0, pw - 1, 229], 36, fill=(255, 250, 238, 245), outline=col + (255,), width=8)
    ld.text((pw // 2, 26), k, font=F(BOLD, 40), fill=(110, 100, 90), anchor="ma")
    ld.text((pw // 2, 80), v, font=fv, fill=col, anchor="ma")
    lay = lay.resize((max(1, int(pw * s)), max(1, int(230 * s))))
    im.alpha_composite(lay, (int(W / 2 - lay.width / 2), int(1430 - lay.height / 2)))


def header(im, date):
    f = F(BLACK, 40); cy, px, h = 150, 34, 76
    d = ImageDraw.Draw(im)
    tw = d.textlength("출근 전 1분 경제", font=f); dw = d.textlength(date, font=f)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    ld.rounded_rectangle([60, cy - h // 2, 60 + tw + px * 2, cy + h // 2], h // 2, fill=(40, 32, 28, 225))
    ld.rounded_rectangle([W - 60 - dw - 48, cy - h // 2, W - 60, cy + h // 2], h // 2,
                         fill=(255, 250, 238, 225), outline=(40, 32, 28, 225), width=3)
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    d.text((60 + px + tw / 2, cy), "출근 전 1분 경제", font=f, fill=(255, 226, 150), anchor="mm")
    d.text((W - 60 - (dw + 48) / 2, cy), date, font=f, fill=INK, anchor="mm")


def wav_dur(p):
    w = wave.open(str(p)); return w.getnframes() / w.getframerate()


def main(ep_path):
    ep = json.loads(Path(ep_path).read_text(encoding="utf-8"))
    lines, adir, date = ep["lines"], Path(ep["audio_dir"]), ep["date"]
    out = HERE / "out" / Path(ep_path).stem
    fr_dir, cache = out / "frames", HERE / "out" / "_clipframes"
    shutil.rmtree(fr_dir, ignore_errors=True); fr_dir.mkdir(parents=True); cache.mkdir(parents=True, exist_ok=True)

    # 검사
    for i, L in enumerate(lines):
        if L["scene"] not in SCENES: raise SystemExit(f"❌ {i}번 줄: 없는 장면 {L['scene']}")
        if L["who"] not in ("H", "W"): raise SystemExit(f"❌ {i}번 줄: who 는 H/W")
        if not (adir / f"{L['audio']}.wav").exists(): raise SystemExit(f"❌ {i}번 줄: 음성 {L['audio']}.wav 없음")
        if len(L["text"].split("\n")) > 3: raise SystemExit(f"❌ {i}번 줄: 말풍선 3줄 초과")
        bw = ImageDraw.Draw(Image.new("RGB", (10, 10))).textlength(max(L["text"].split("\n"), key=len), font=F(BLACK, 54))
        if bw + 90 > W - 140: raise SystemExit(f"❌ {i}번 줄: 말풍선이 화면보다 넓음 → 줄바꿈 추가 ({L['text']!r})")

    # 장면 프레임 추출(캐시)
    frames_of = {}
    for sc in {L["scene"] for L in lines}:
        d = cache / sc
        if not d.exists() or not any(d.iterdir()):
            d.mkdir(exist_ok=True)
            run("ffmpeg", "-loglevel", "error", "-y", "-i", str(HERE / SCENES[sc]["clip"]), str(d / "%04d.png"))
        frames_of[sc] = sorted(d.glob("*.png"))

    @functools.lru_cache(maxsize=48)
    def frame(sc, idx):
        fs = frames_of[sc]; return Image.open(fs[max(0, min(len(fs) - 1, idx))]).convert("RGB")

    def cam_xyz(sc, tgt, z):
        fx, fy = SCENES[sc]["face"][tgt]; return fx * W, fy * H, z

    # 시간표(누적 반올림으로 음성과 어긋나지 않게)
    durs = [wav_dur(adir / f"{L['audio']}.wav") + GAP for L in lines]
    durs[-1] += 0.6
    starts, acc = [], 0.0
    for d_ in durs: starts.append(acc); acc += d_
    total = acc
    bounds = [round(s * FPS) for s in starts] + [round(total * FPS)]

    keyframes, n, prev = [], 0, None
    for li, L in enumerate(lines):
        sc, who, text = L["scene"], L["who"], L["text"]
        t0, t1 = L.get("t", [0, 0]); cam = L.get("cam", ["B", 1.1]); pop = L.get("popup"); fx = L.get("fx")
        target = cam_xyz(sc, cam[0], cam[1])
        if prev is None or prev[3] != sc:
            prev = (*target, sc)
        start = prev[:3]
        nf = bounds[li + 1] - bounds[li]
        scene_change = li > 0 and lines[li - 1]["scene"] != sc
        for i in range(nf):
            t = i / nf; gt = n / FPS
            ct = t0 + (t1 - t0) * min(1.0, t * 1.1)
            src = frame(sc, int(ct * 24)); SC = src.width / W
            k = ease(t * 4.5)
            fxp = lerp(start[0], target[0], k); fyp = lerp(start[1], target[1], k)
            z = lerp(start[2], target[2], k) * (1 + 0.035 * t)
            cx, cy = fxp, fyp + 20 / z
            cw, ch = W / z, H / z
            x0 = min(max(cx - cw / 2, 0), W - cw); y0 = min(max(cy - ch / 2, 0), H - ch)
            ox, oy, cw, ch = int(x0 * SC), int(y0 * SC), int(cw * SC), int(ch * SC)
            if fx == "shake" and t < .45:
                ox += int(random.uniform(-26, 26)); oy += int(random.uniform(-18, 18))
            if fx == "slam" and t > .8:
                ox += int(random.uniform(-22, 22) * (1 - t)); oy += int(random.uniform(-16, 16) * (1 - t))
            ox = min(max(ox, 0), src.width - cw); oy = min(max(oy, 0), src.height - ch)
            im = src.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
            if fx == "shake" and t < .7:
                dd = ImageDraw.Draw(im); hx = SCENES[sc]["face"][who][0] * W
                for a_ in range(-60, 61, 30):
                    r0, r1 = 300, 380 + 30 * math.sin(gt * 30); ang = math.radians(a_ - 90)
                    dd.line([(hx + math.cos(ang) * r0, 900 + math.sin(ang) * r0),
                             (hx + math.cos(ang) * r1, 900 + math.sin(ang) * r1)], fill=INK, width=12)
            header(im, date)
            bubble(im, who, text, ease(t * 5))
            if pop: popup(im, pop, (t - .15) * 3.5)
            if fx == "slam" and t > .8:
                d = ImageDraw.Draw(im); s = back((t - .8) * 6)
                if s > 0:
                    fs = max(10, int(220 * s))
                    d.text((W / 2 + 6, 1296), "쾅!", font=F(BLACK, fs), fill=INK, anchor="mm")
                    d.text((W / 2, 1290), "쾅!", font=F(BLACK, fs), fill=(255, 200, 60), anchor="mm")
            if scene_change and i < 3:
                im = Image.blend(im.convert("RGB"), Image.new("RGB", im.size, (255, 255, 255)), 0.7 - i * 0.25).convert("RGBA")
            im.convert("RGB").save(fr_dir / f"{n:05d}.png", compress_level=1)
            if i == int(nf * .8): keyframes.append(im.convert("RGB"))
            n += 1
        prev = (*target, sc)

    silent, final, upload = out / "silent.mp4", out / "final.mp4", out / "upload.mp4"
    run("ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(fr_dir / "%05d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(silent))
    gap = out / "gap.wav"
    run("ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", str(GAP), "-c:a", "pcm_s16le", str(gap))
    lst = out / "voice.txt"
    lst.write_text("".join(f"file '{adir / (L['audio'] + '.wav')}'\nfile '{gap}'\n" for L in lines), encoding="utf-8")
    run("ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "pcm_s16le", str(out / "voice.wav"))
    run("ffmpeg", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(out / "voice.wav"), "-filter_complex",
        "[1:a]apad,aresample=44100[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(final))
    # 업로드용(크롬 업로드 한도 10MB 이하)
    br = int((9.3 * 8 * 1024) / total - 96)
    os.chdir(out)
    run("ffmpeg", "-loglevel", "error", "-y", "-i", str(final), "-c:v", "libx264", "-preset", "slow", "-b:v", f"{br}k", "-pass", "1", "-an", "-f", "mp4", "/dev/null")
    run("ffmpeg", "-loglevel", "error", "-y", "-i", str(final), "-c:v", "libx264", "-preset", "slow", "-b:v", f"{br}k", "-pass", "2",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(upload))
    for p in out.glob("ffmpeg2pass*"): p.unlink()
    shutil.rmtree(fr_dir, ignore_errors=True)
    cols = 4; rows = math.ceil(len(keyframes) / cols)
    sb = Image.new("RGB", (cols * 270 + 50, rows * 480 + (rows + 1) * 10), "white")
    for i, k in enumerate(keyframes):
        sb.paste(k.resize((270, 480)), (10 + (i % cols) * 280, 10 + (i // cols) * 490))
    sb.save(out / "storyboard.jpg", quality=85)
    mb = upload.stat().st_size / 1e6
    print(f"✅ {total:.1f}초 · upload.mp4 {mb:.1f}MB · {out}")
    if mb > 10.2: raise SystemExit("❌ upload.mp4 가 10MB 를 넘음")


if __name__ == "__main__":
    main(sys.argv[1])
