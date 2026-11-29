"""매일매일e축제 인스타 릴스 자동 제작·게시 (N일마다 새 영상) — 풍등이가 곧 열리는 축제를 소개한다.

같은 영상을 반복해서 올리지 않고, 그때그때 곧 열리는 축제 4곳으로 새 릴스를 만든다.
  장면: 인트로 → 축제별(한국관광공사 사진 원본 + 이름·날짜·지역 + 풍등이 말풍선) → 마무리   (pung_reel.py)
  소리: 직접 만든 배경음악(저작권 문제 없음, 회차마다 박자·음높이가 조금씩 달라짐)
  규격: 1080×1920(9:16), 핵심 내용은 인스타 UI가 가리는 위 250px·아래 340px 밖에 둔다.

사용법 (저장소 맨 위에서)
  python festival/sns/reel.py --dry           # 영상만 만들어 festival/sns/out/reel/ 에 저장 (올리지 않음)
  python festival/sns/reel.py --check         # 영상 만들고 인스타에 '컨테이너'만 만들어 처리 가능한지 확인 (게시 안 함)
  python festival/sns/reel.py                 # 간격(REEL_INTERVAL_DAYS)이 지났으면 만들어서 게시
  python festival/sns/reel.py --force         # 간격 무시하고 지금 게시
환경변수: FESTIVAL_IG_ACCESS_TOKEN, FESTIVAL_IG_USER_ID, GH_PAT(영상 공개 주소용), REEL_INTERVAL_DAYS=3, REEL_COUNT=4, NOW
"""
import csv
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cards          # noqa: E402
import extract        # noqa: E402
import sns_post as sp  # noqa: E402

REEL_LOG = HERE / "reel_log.csv"
OUT = HERE / "out" / "reel"
KST = sp.KST
SAFE_TOP, SAFE_BOTTOM = 250, 340      # 인스타 릴스 화면에서 앱 UI가 가리는 위·아래(px, 1920 기준)


# ---------- 기록 ----------
def read_reel_log():
    if not REEL_LOG.exists():
        return []
    with open(REEL_LOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_reel_log(row):
    new = not REEL_LOG.exists()
    with open(REEL_LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "time", "slugs", "status", "post_id", "note"])
        w.writerow(row)


def due(rows, today, interval):
    """마지막으로 올린 날(posted)로부터 interval일이 지났는가."""
    last = None
    for r in rows:
        if r["status"] == "posted":
            try:
                last = dt.date.fromisoformat(r["date"])
            except ValueError:
                pass
    return last is None or (today - last).days >= interval, last


# ---------- 축제 고르기 ----------
def pick_festivals(now, n, rows):
    today = now.date()
    recent_used = set()
    for r in [r for r in rows if r["status"] == "posted"][-2:]:
        recent_used.update(r["slugs"].split(","))
    cand = []
    seen = set()
    for t in reversed(sp.published_recent(now, 24 * 150)[-90:]):   # 최근 글부터
        if t["slug"] in seen:
            continue
        seen.add(t["slug"])
        try:
            d = extract.extract(t["slug"], today, file=t.get("file"))
        except Exception as e:  # noqa: BLE001
            print("  (건너뜀)", t["slug"], str(e)[:80])
            continue
        if d["ended"]:
            continue
        cand.append(d)
    upcoming = sorted([d for d in cand if d["start"] >= today], key=lambda d: (d["start"], d["slug"]))
    ongoing = sorted([d for d in cand if d["start"] < today], key=lambda d: (d["end"], d["slug"]))
    fresh = [d for d in upcoming if d["slug"] not in recent_used]
    stale = [d for d in upcoming if d["slug"] in recent_used]
    order = fresh + ongoing + stale
    # 너무 먼 축제(60일 이후)는 뒤로
    near = [d for d in order if (d["start"] - today).days <= 60]
    far = [d for d in order if (d["start"] - today).days > 60]
    return (near + far)[:n]


def label_for(d, today):
    n = (d["start"] - today).days
    if d["start"] <= today:
        return "지금 열리는 축제"
    if n <= 2:
        return "곧 개막하는 축제"
    if n <= 7:
        return "이번 주 축제"
    if n <= 14:
        return "다음 주 축제"
    return f"{d['start'].month}월 {d['start'].day}일 개막"


# ---------- 달력 화면 ----------
def calendar_shot(path):
    """축제달력 첫 화면을 폰 크기로 찍고 숫자(개막·지역·무료)를 읽는다. 실패하면 (None, {})."""
    from playwright.sync_api import sync_playwright
    stats = {}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 430, "height": 932}, device_scale_factor=2)
            pg.goto(sp.CAL, wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(1500)
            t = pg.inner_text("body")
            for k in ("개막", "지역", "무료"):
                m = re.search(k + r"\s*(\d[\d,]*)", t)
                if m:
                    stats[k] = m.group(1)
            full = Path(path).with_name("cal_full.png")
            pg.screenshot(path=str(full))
            b.close()
        from PIL import Image
        Image.open(full).crop((0, 0, 860, 1670)).save(path)
        return path, stats
    except Exception as e:  # noqa: BLE001
        print("  (달력 화면 실패 → 그 장면 건너뜀)", str(e)[:100])
        return None, {}


# ---------- 장면 그리기 ----------
CSS_EXTRA = """
body:before{background:radial-gradient(circle at 85%% 8%%,#e6399555,transparent 45%%),radial-gradient(circle at 5%% 95%%,#00b4d855,transparent 45%%)}
.c{position:absolute;left:0;right:0;top:%dpx;bottom:%dpx;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.lab{font-size:60px;color:#ffe45c;margin-bottom:26px}
.card{width:900px;border-radius:34px;box-shadow:0 30px 80px #0009;display:block}
.chip{background:#fff8ec;color:#23262d;border-radius:60px;padding:14px 30px;font-size:38px;font-weight:900}
.chip b{color:#e63995}
""" % (SAFE_TOP, SAFE_BOTTOM)


def uri(path, mime):
    return cards._uri(Path(path).read_bytes(), mime)


def scene_htmls(today, fests, card1_paths, cal_path, stats):
    wk = today.weekday()
    weekend = "다음 주말" if wk == 6 else "이번 주말"
    S = []
    S.append(f'<div class="c"><img src="{cards._icon("party_popper")}" style="width:280px"><div class="jua" style="font-size:150px;line-height:1.1;margin-top:16px">{weekend}</div>'
             f'<div class="jua" style="font-size:170px;line-height:1.1;color:#e63995">어디 가지?</div>'
             f'<div class="jua" style="font-size:50px;margin-top:40px;color:#ffe45c;letter-spacing:4px">ADMIT ONE · FESTIVAL {today.year}</div></div>')
    if cal_path:
        S.append(f'<div class="c"><div class="jua" style="font-size:70px;margin-bottom:28px">전국 축제를 <span style="color:#ffe45c">날짜</span>로 한눈에</div>'
                 f'<img src="{uri(cal_path, "image/png")}" style="width:600px;border-radius:40px;box-shadow:0 30px 80px #000a;border:9px solid #fff8ec"></div>')
    for d, p in zip(fests, card1_paths):
        S.append(f'<div class="c"><div class="jua lab">{label_for(d, today)}</div><img class="card" src="{uri(p, "image/jpeg")}"></div>')
    chips = "".join(f'<span class="chip">{k} <b>{stats[k]}{"곳" if k == "지역" else ""}</b></span>' for k in ("개막", "지역", "무료") if k in stats)
    chips = f'<div style="display:flex;gap:16px;margin-top:40px">{chips}</div>' if chips else ""
    S.append(f'<div class="c"><img src="{cards._icon("ferris_wheel")}" style="width:260px"><div class="jua" style="font-size:104px;line-height:1.15;margin-top:6px">다음 축제 티켓은<br>어디일까?</div>'
             f'<div class="jua" style="font-size:60px;color:#e63995;margin-top:36px">전국 축제 캘린더</div>'
             f'<div style="font-size:40px;font-weight:700;margin-top:10px;color:#ffffffc0">프로필 링크에서 날짜별로 확인</div>{chips}'
             f'<div class="jua" style="font-size:50px;margin-top:44px;color:#ffe45c">@daily_efestival</div></div>')
    return S


def render_scenes(htmls, outdir):
    from playwright.sync_api import sync_playwright
    css = cards.BASE.replace("width:1080px;height:1350px", "width:1080px;height:1920px") + CSS_EXTRA
    paths = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        for i, h in enumerate(htmls, 1):
            pg.set_content(f"<!doctype html><meta charset=utf-8><style>{css}</style>{h}")
            pg.wait_for_timeout(450)
            lim = pg.evaluate("(()=>{const ks=[...document.querySelector('.c').children];return [Math.min(...ks.map(e=>e.getBoundingClientRect().top)),Math.max(...ks.map(e=>e.getBoundingClientRect().bottom))]})()")
            if lim[0] < SAFE_TOP - 2 or lim[1] > 1920 - SAFE_BOTTOM + 2:
                print(f"  ⚠ 장면 {i} 내용이 안전 영역을 벗어남 {lim}")
            fp = Path(outdir) / f"s{i}.png"
            pg.screenshot(path=str(fp))
            paths.append(fp)
        b.close()
    return paths


# ---------- 배경음악 ----------
def make_bgm(path, dur, variant):
    import numpy as np
    sr = 44100
    bpm = [128, 124, 132][variant % 3]
    shift = [0, 2, -2][variant % 3]
    beat = 60 / bpm
    N = int(sr * dur)
    mix = np.zeros(N)

    def add(t, sig, g=1.0):
        i = int(t * sr)
        if i >= N:
            return
        sig = sig[:N - i]
        mix[i:i + len(sig)] += sig * g

    def env(n, a=0.006, d=8):
        x = np.arange(n) / sr
        return np.minimum(1, x / a) * np.exp(-d * x)

    def tone(f, l, kind="tri", d=6):
        n = int(l * sr)
        x = np.arange(n) / sr
        w = 2 * np.abs(2 * ((f * x) % 1) - 1) - 1 if kind == "tri" else np.sin(2 * np.pi * f * x)
        return w * env(n, 0.006, d)

    def hz(m):
        return 440 * 2 ** ((m + shift - 69) / 12)

    rng = np.random.default_rng(variant + 1)
    prog = [(48, [60, 64, 67]), (43, [59, 62, 67]), (45, [57, 60, 64]), (41, [57, 60, 65])]
    mel = [[72, 76, 79, 76, 72, 76, 79, 84], [71, 74, 79, 74, 71, 74, 79, 83],
           [72, 76, 81, 76, 72, 76, 81, 76], [72, 77, 81, 77, 72, 77, 81, 84]]
    for b in range(int(dur / (4 * beat)) + 1):
        t0 = b * 4 * beat
        root, ch = prog[b % 4]
        for k in range(4):
            t = t0 + k * beat
            n = int(0.25 * sr)
            x = np.arange(n) / sr
            add(t, np.sin(2 * np.pi * np.cumsum(110 * np.exp(-x * 18) + 45) / sr) * np.exp(-x * 14), 0.9)
            hn = int(0.05 * sr)
            add(t + beat / 2, rng.standard_normal(hn) * np.exp(-np.arange(hn) / sr * 90), 0.18)
            if k % 2 == 1:
                cn = int(0.12 * sr)
                add(t, rng.standard_normal(cn) * np.exp(-np.arange(cn) / sr * 30), 0.22)
            for h in range(2):
                add(t + h * beat / 2, tone(hz(root), beat / 2 * 0.95, "sin", 5), 0.5)
            for m in ch:
                add(t + beat / 2, tone(hz(m), beat * 0.45, "tri", 7), 0.12)
        for j, m in enumerate(mel[b % 4]):
            add(t0 + j * beat / 2, tone(hz(m), beat / 2 * 0.9, "tri", 9), 0.22)
    fade = np.ones(N)
    fi, fo = int(0.4 * sr), int(1.2 * sr)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    mix = np.tanh(mix * fade * 1.1)
    mix = mix / np.max(np.abs(mix)) * 0.85
    st = np.stack([mix, mix], 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((st * 32767).astype("<i2").tobytes())


# ---------- 영상 조립 ----------
def build_video(scene_paths, bgm, out, durs=None, T=0.3, fps=30):
    n = len(scene_paths)
    durs = durs or ([1.8, 2.6] + [1.9] * (n - 3) + [2.6] if n >= 4 else [1.8] + [2.0] * (n - 2) + [2.6])
    if len(durs) != n:
        durs = [1.8] + [2.0] * (n - 2) + [2.6]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for p, d in zip(scene_paths, durs):
        cmd += ["-loop", "1", "-t", str(d + T), "-framerate", str(fps), "-i", str(p)]
    cmd += ["-i", str(bgm)]
    f = [f"[{i}:v]scale=1080:1920,setsar=1,format=yuv420p[v{i}]" for i in range(n)]
    cur, off = "v0", 0.0
    for i in range(1, n):
        off += durs[i - 1]
        tr = "fade" if i in (1, n - 1) else "slideleft"
        f.append(f"[{cur}][v{i}]xfade=transition={tr}:duration={T}:offset={off:.2f}[x{i}]")
        cur = f"x{i}"
    cmd += ["-filter_complex", ";".join(f), "-map", f"[{cur}]", "-map", f"{n}:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg 실패: " + r.stderr[-400:])
    return sum(durs) + T


def caption(fests, credit=False):
    names = [re.sub(r"\s*2026.*$", "", d["name"]).strip() for d in fests]
    first = ", ".join(names[:-1]) + (f", {names[-1]}" if len(names) > 1 else names[0])
    tags = ["#축제", "#전국축제", "#축제캘린더", "#이번주말뭐하지", "#주말나들이"]
    src = "\n사진: 한국관광공사" if credit else ""
    return (f"이번 주 어디 가지?\n{first}까지\n풍등이가 곧 열리는 축제를 알려줄게요!\n\n"
            f"전국 축제 캘린더는 프로필 링크에서 확인하세요{src}\n\n" + " ".join(tags))


def kto_photo(d):
    """한국관광공사 공식 사진(글에 들어 있는 것)을 원본 그대로 내려받는다. 없거나 실패하면 None."""
    ph = d.get("photo")
    if not ph or ph.get("kind") != "kto":
        ph = None
        try:   # 글에 공식 사진이 없으면 한국관광공사 API(TOURAPI_KEY)에서 이름으로 찾아본다 (공공누리 제1·3유형만)
            sys.path.insert(0, str(HERE.parent))
            import festkit
            found = festkit.tour_photo({"keyword": re.sub(r"\s*20\d\d.*$", "", d["name"]).strip()})
            if found:
                ph = {"src": found[0], "kind": "kto"}
        except Exception as e:  # noqa: BLE001
            print("    (관광공사 사진 조회 건너뜀)", str(e)[:80])
    if not ph:
        return None
    try:
        req = sp.urllib.request.Request(ph["src"], headers={"User-Agent": "Mozilla/5.0 (efestival-sns)"})
        with sp.urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        from PIL import Image
        import io
        Image.open(io.BytesIO(data)).verify()
        return data
    except Exception as e:  # noqa: BLE001
        print("    (사진 내려받기 실패 → 사진 없는 장면)", str(e)[:80])
        return None


# ---------- 인스타 릴스 게시 ----------
def host_video(path):
    if not sp.GitHubHost.ready():
        raise RuntimeError("GH_PAT 가 없어 영상을 공개 주소에 올릴 수 없어요")
    gh = sp.GitHubHost()
    day = str(dt.datetime.now(KST).date())
    uniq = Path(path).with_name(f"reel-{int(time.time())}.mp4")
    shutil.copy(path, uniq)
    url = gh.upload(uniq, day)
    try:
        sp.urllib.request.urlopen(sp.urllib.request.Request(url, headers={"User-Agent": "facebookexternalhit/1.1"}), timeout=60).read(1024)
    except Exception:  # noqa: BLE001
        pass
    time.sleep(5)
    gh.cleanup(dt.datetime.now(KST).date())
    return url


def post_reel(video_url, cap, token, uid, publish=True):
    cid = sp.create(f"{sp.IG_API}/{uid}/media", {"media_type": "REELS", "video_url": video_url, "caption": cap[:2100],
                                                 "share_to_feed": "true", "access_token": token})
    sp.wait(sp.IG_API, cid, token, tries=60)
    if not publish:
        return cid
    time.sleep(3)
    return sp.call("POST", f"{sp.IG_API}/{uid}/media_publish", {"creation_id": cid, "access_token": token})["id"]


# ---------- 메인 ----------
def main():
    args = sys.argv[1:]
    dry, check, force = "--dry" in args, "--check" in args, "--force" in args
    now = sp.now_kst()
    today = now.date()
    interval = int(os.environ.get("REEL_INTERVAL_DAYS", "3"))
    n = int(os.environ.get("REEL_COUNT", "4"))
    rows = read_reel_log()
    ig_token, ig_uid = os.environ.get("FESTIVAL_IG_ACCESS_TOKEN", ""), os.environ.get("FESTIVAL_IG_USER_ID", "")

    if not (dry or check or force):
        ok, last = due(rows, today, interval)
        if not ok:
            print(f"아직 {interval}일이 안 지났어요 (마지막 게시 {last}) → 건너뜀")
            return 0
        if sum(1 for r in rows if r["date"] == str(today) and r["status"] == "error") >= 2:
            print("오늘 이미 2번 실패해서 내일 다시 시도합니다")
            return 0
    if not (dry or ig_token and ig_uid):
        print("인스타 토큰·계정 ID 가 없어 게시할 수 없어요")
        return 1

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    try:
        print("축제 고르는 중...")
        fests = pick_festivals(now, n, rows)
        if len(fests) < 2:
            raise RuntimeError("영상에 넣을 축제가 2곳도 안 돼요")
        print("  →", ", ".join(f"{d['name']}({d['start']})" for d in fests))
        photos = [kto_photo(d) for d in fests]
        print("  사진:", ", ".join("있음" if x else "없음" for x in photos))
        import pung_reel
        scenes = pung_reel.build_scenes(fests, photos, today)
        bgm = OUT / "bgm.wav"
        total = pung_reel.total_seconds(scenes)
        make_bgm(bgm, total + 0.5, len([r for r in rows if r["status"] == "posted"]))
        video = OUT / "reel.mp4"
        secs = pung_reel.render_video(scenes, bgm, video)
        cap = caption(fests, any(photos))
        (OUT / "caption.txt").write_text(cap, encoding="utf-8")
        print(f"  영상 {secs:.1f}초 {video.stat().st_size // 1024}KB 만들었어요")
        if dry:
            print("  (--dry: 올리지 않음)")
            return 0
        url = host_video(video)
        print("  공개 주소:", url)
        slugs = ",".join(d["slug"] for d in fests)
        if check:
            cid = post_reel(url, cap, ig_token, ig_uid, publish=False)
            print(f"  ✅ 인스타가 영상을 받아 처리 완료(컨테이너 {cid}) — 게시는 안 했어요")
            return 0
        pid = post_reel(url, cap, ig_token, ig_uid, publish=True)
        write_reel_log([str(today), now.strftime("%H:%M"), slugs, "posted", pid, f"{secs:.0f}s"])
        print(f"  ✅ 릴스 게시 완료 {pid}")
        return 0
    except Exception as e:  # noqa: BLE001
        print("  ❌", str(e)[:300])
        if not (dry or check):
            write_reel_log([str(today), now.strftime("%H:%M"), "", "error", "", str(e)[:200].replace("\n", " ")])
        return 1


if __name__ == "__main__":
    sys.exit(main())
