"""RUN42195 릴스 자동 발행 — 하루 4편(11·15·19시 정보편 3 + 21시 힘 메시지 20초 1), 인스타 + 스레드 동시.
사진 풀(photos/)과 같은 검정·노랑 톤으로 20초 세로 영상(1080x1920)을 만들고, 직접 만든 비트를 입혀 릴스로 올린다.
편(에피소드)은 6종을 돌려 쓰고, '이번 주 대회' 편은 실제 일정(marathon/)으로 채운다(대회가 없으면 다음 편으로 넘어감).
환경변수: RUN_IG_TOKEN, RUN_IG_USER_ID / MODE=auto|now|dry (기본 auto) / NOW=YYYY-MM-DDTHH:MM
기록: reel_log.csv (date,time,episode,status,post_id,note)
"""
import asyncio, base64, csv, datetime as dt, html, os, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import threads_post as tp

API = "https://graph.instagram.com/v21.0"
LOG = HERE / "reel_log.csv"
OUT = HERE / "out" / "reel"
Y, K = "#F2C200", "#101012"
SLOTS = [11 * 60, 15 * 60, 19 * 60, 21 * 60]   # 하루 4편, 각 시각 이후에 올림(분 단위). 마지막(21시)은 힘 메시지 편
MAX_ERRORS = 3
HASH = "#마라톤 #마라톤대회 #마라톤일정 #러닝 #런린이 #러닝크루 #하프마라톤 #풀코스 #러닝화 #RUN42195"
WD = "월화수목금토일"


# ---------- 로그·시각 판단 ----------
def read_log():
    if not LOG.exists():
        return []
    with open(LOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_log(row):
    new = not LOG.exists()
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "time", "episode", "status", "post_id", "note"])
        w.writerow(row)


def today_count(now, rows, status):
    return sum(1 for r in rows if r["date"] == str(now.date()) and r["status"] == status)


def is_due(now, rows):
    n = today_count(now, rows, "posted")
    if n >= len(SLOTS) or today_count(now, rows, "error") >= MAX_ERRORS:
        return False
    return now.hour * 60 + now.minute >= SLOTS[n]


# ---------- 편 구성 ----------
# (사진 주제, 태그, 줄들, 강조줄, 부제)
def units(t):
    return sum(1 if ord(c) >= 0x1100 else .32 if c == " " else .72 if c.isupper() else .56 for c in t)


def wrap_name(name, limit=9.4):
    """대회 이름을 줄임표 없이 전부, 띄어쓰기 단위로 줄바꿈(한 줄 폭 limit 글자 안팎)."""
    lines, cur = [], ""
    for w in name.split():
        t = (cur + " " + w).strip()
        if cur and units(t) > limit:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines[:4]


def race_scenes(today, allr):
    """이번 주 대회: 대회마다 장면 1개씩, 이름 전체를 크게."""
    cand = [r for r in allr if r["ds"] >= today] or allr
    if not cand:
        return []
    n = min(3, len(cand)); off = today.toordinal()
    picks = [cand[(off + (j * len(cand)) // n) % len(cand)] for j in range(n)]
    out = []
    for r, th in zip(picks, ("start", "city", "road")):
        d = r["ds"]; sub = (r.get("place") or "")[:14]
        out.append((th, f"{d.month}/{d.day}({WD[d.weekday()]})", wrap_name(r["name"]), None, sub))
    return out


def episodes(today):
    allr = tp.upcoming_races(today, 7); races = allr[:3]
    rl = [f"{r['ds'].month}/{r['ds'].day} {r['name'] if len(r['name'])<=9 else r['name'][:8]+'…'}" for r in races]
    E = [
        ("신규 소개", [("crowd", "전국 마라톤", ["마라톤 대회,", "아직도 하나씩", "검색하세요?"], 2, ""),
                    ("start", "RUN42195", ["전국 대회 일정을", "한 곳에서"], 1, "run-42195.com"),
                    ("road", "접수 · 코스 · 참가비", ["이번 주 대회", "한눈에 비교"], 1, "마감 전에 미리 확인"),
                    ("gear", "러닝화 계급표", ["내 발에 맞는", "한 켤레 고르기"], 1, "브랜드 · 용도별 정리"),
                    ("brand", "마라톤 매거진", ["전날 체크리스트", "준비 팁까지"], 1, "marathon.happylife9004.com"),
                    ("city", "RUN42195", ["여러분은", "그냥 뛰기만", "하세요^_^"], 2, "나머지는 우리가 정리할게요"),
                    ("road", "전국 마라톤 정보", ["프로필 링크에서", "대회 일정 보기"], 1, "@run_42195dotcom  팔로우 · 저장")]),
        ("이번 주 대회", [("crowd", "이번 주 대회", ["이번 주 대회", f"{len(allr)}곳" if allr else "일정"], 1, "저장해 두면 편해요"),
                      *race_scenes(today, allr),
                      ("road", "저장해 두세요", ["전체 일정은", "프로필 링크에서"], 1, "run-42195.com · @run_42195dotcom")]),
        ("대회 전날", [("city", "대회 전날", ["이것만은", "꼭 챙기세요"], 1, ""),
                    ("gear", "체크리스트", ["러닝화 · 양말", "번호표 · 핀"], 0, "전날 저녁에 미리"),
                    ("brand", "체크리스트", ["탄수화물 식사", "수면 7시간"], 0, "컨디션이 기록입니다"),
                    ("start", "더 많은 준비 팁", ["프로필 링크에서", "확인하세요"], 1, "marathon.happylife9004.com")]),
        ("러닝화", [("road", "러닝화 계급표", ["내 발에 맞는", "한 켤레는?"], 1, ""),
                  ("gear", "브랜드 · 용도별", ["입문 · 훈련 · 대회", "목적에 맞게"], 0, "계급표로 한눈에"),
                  ("road", "RUN42195", ["신발 고민 끝", "계급표 보러 가기"], 1, "run-42195.com")]),
        ("초보 응원", [("road", "러닝 입문", ["처음 뛰는 10km", "걱정 마세요"], 1, ""),
                    ("crowd", "함께 뛰면", ["혼자가 아니라서", "끝까지 갑니다"], 1, ""),
                    ("start", "RUN42195", ["준비는 우리가", "달리기는 여러분이"], 1, "프로필 링크 · 저장")]),
        ("매거진", [("city", "마라톤 매거진", ["대회 후기", "코스 팁 모음"], 1, ""),
                  ("city", "읽을거리", ["달리기 전에", "5분만 읽어요"], 1, "marathon.happylife9004.com"),
                  ("start", "팔로우", ["매일 올라오는", "마라톤 정보"], 1, "@run_42195dotcom")]),
    ]
    return E


BANK = HERE / "moti_bank.json"


def moti_load():
    """힘 메시지 은행(moti_bank.json): 세트마다 장면 문구 9~10개('줄1/줄2' 형식). 주간 작업이 계속 새 세트를 덧붙임."""
    import json
    out = {}
    for idx, st in enumerate(json.loads(BANK.read_text(encoding="utf-8"))):
        if not 9 <= len(st) <= 10:
            continue
        sc = []
        for j, t in enumerate(st):
            lines = []
            for part in t.split("/"):
                lines += wrap_name(part, 9.4) if units(part) > 9.4 else [part]
            if len(lines) > 3:
                break
            last = j == len(st) - 1
            sc.append(("any", "이번 한 마디" if j == 0 else "RUN42195" if last else "", lines, len(lines) - 1 if len(lines) > 1 else 0,
                       "팔로우 · 저장" if last else ""))
        else:
            out[idx] = sc
    return out


def moti_pick(today, rows):
    """최근에 쓴 세트는 피해서 오늘 세트를 고른다(은행이 다 돌면 가장 오래전에 쓴 것부터). 반환: (번호, 장면들)"""
    import random, re as _re
    bank = moti_load()
    used = [int(m.group(1)) for r in rows if (m := _re.search(r"힘 메시지 #(\d+)", r.get("note", "")))]
    fresh = [i for i in bank if i not in used]
    pool = fresh or sorted(bank, key=lambda i: used.index(i) if i in used else -1)[:max(1, len(bank) // 3)]
    i = random.Random(today.toordinal()).choice(pool)
    return i, bank[i]


def pick_episode(today, k):
    E = episodes(today)
    for i in range(len(E)):
        name, scenes = E[(k + i) % len(E)]
        scenes = [s for s in scenes if s]
        if name == "이번 주 대회" and len(scenes) < 3:
            continue   # 대회 없으면 건너뜀
        return (k + i) % len(E), name, scenes
    return 0, E[0][0], [s for s in E[0][1] if s]


# ---------- 장면 렌더 ----------
CSS = "*{margin:0;box-sizing:border-box}body{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:'Noto Sans CJK KR',sans-serif;color:#fff}"


def bg_html(n):
    import cards
    return (f"<html><head><meta charset=utf-8><style>{CSS}.b{{position:absolute;inset:0;background:url('{cards.b64(n)}') center/cover}}"
            "html{background:#101012}.g{position:absolute;inset:0;background:linear-gradient(180deg,rgba(16,16,18,.55) 0%,rgba(16,16,18,.05) 28%,rgba(16,16,18,.35) 50%,rgba(16,16,18,.9) 80%)}"
            "</style></head><body><div class=b></div><div class=g></div></body></html>")


CLIPS = Path(__file__).parent / "clips"
GRAD = ".g{position:absolute;inset:0;background:linear-gradient(180deg,rgba(16,16,18,.55) 0%,rgba(16,16,18,.05) 28%,rgba(16,16,18,.35) 50%,rgba(16,16,18,.9) 80%)}"


def pick_clip(theme, seed, i):
    """플로우 영상 클립: 장면 2개 중 1개꼴로 사진 대신 사용(없으면 None = 사진)."""
    if theme == "any":   # 힘 메시지 편: 전부 영상, 클립 전체에서 번갈아
        fs = sorted(CLIPS.glob("*.mp4"))
        return fs[(seed // 3 + i * 5) % len(fs)] if fs else None
    fs = sorted(CLIPS.glob(f"{theme}_*.mp4"))
    if not fs or (i and (i + seed) % 2):   # 첫 장면(i=0)은 늘 영상: 큰 장면이 조회수가 잘 나옴
        return None
    return fs[(seed // 2 + i // 2) % len(fs)]


def txt_html(tag, lines, hl, sub, grad=False):
    e = html.escape
    u = max(units(l) for l in lines)
    size = 104 if u <= 8.4 and len(lines) <= 3 else 92 if u <= 9.6 and len(lines) <= 4 else 64
    ls = "<br>".join(f"<span style='color:{Y}'>{e(l)}</span>" if i == hl else e(l) for i, l in enumerate(lines))
    s = f"<div style='margin-top:38px;font-size:44px;font-weight:700;opacity:.95'>{e(sub)}</div>" if sub else ""
    return f"""<html><head><meta charset=utf-8><style>{CSS}{GRAD}body{{background:transparent}}
.logo{{position:absolute;left:80px;top:330px;display:flex;align-items:center;gap:18px;font-weight:900;font-size:38px}}
.logo i{{display:block;width:62px;height:62px;border-radius:18px;background:{Y};color:{K};font-style:normal;text-align:center;line-height:58px;font-size:42px}}
.box{{position:absolute;left:80px;right:80px;bottom:440px}}
.tag{{display:inline-block;background:{Y};color:{K};font-size:42px;font-weight:900;padding:10px 26px;border-radius:14px;margin-bottom:30px}}
h1{{font-size:{size}px;line-height:1.2;font-weight:900;letter-spacing:-2px;white-space:nowrap;text-shadow:0 4px 24px rgba(0,0,0,.45)}}</style></head><body>
{'<div class=g></div>' if grad else ''}<div class=logo><i>R</i>RUN42195</div><div class=box>{f'<div class=tag>{e(tag)}</div>' if tag else ''}<h1>{ls}</h1>{s}</div></body></html>"""


async def render_scenes(scenes, seed, srcs):
    import cards
    from playwright.async_api import async_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    used = set()   # 한 영상 안에서 같은 장면이 두 번 나오지 않게
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        for i, (theme, tag, lines, hl, sub) in enumerate(scenes):
            if srcs[i] is None:
                n = cards.pick(theme, seed, i, used)
                await pg.set_content(bg_html(n)); await pg.screenshot(path=str(OUT / f"bg{i}.png"))
            await pg.set_content(txt_html(tag, lines, hl, sub, grad=srcs[i] is not None)); await pg.screenshot(path=str(OUT / f"tx{i}.png"), omit_background=True)
        await b.close()


# ---------- 커버(썸네일) ----------
def build_cover(scenes, seed, name=""):
    """인스타 그리드·피드에 보이는 대표 이미지: 첫 장면 문구 + 영상과 다른 사진. 글자는 3:4/4:5 중앙에 둔다."""
    import cards
    from playwright.async_api import async_playwright
    theme, tag, lines, hl, sub = scenes[0]
    theme = {"러닝화": "gear", "이번 주 대회": "start", "대회 전날": "start"}.get(name, theme)
    if theme == "any":
        theme = ["road", "city", "start", "crowd", "brand"][seed % 5]
    n = cards.pick(theme, seed + 3, 9)  # 커버는 영상과 다른 사진
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "cover.jpg"
    async def go():
        async with async_playwright() as p:
            b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1080, "height": 1920})
            html_ = bg_html(n).replace("</body>", "").replace("</html>", "")
            txt = txt_html(tag, lines, hl, sub, grad=True)
            body = txt.split("<body>", 1)[1].rsplit("</body>", 1)[0]
            css = txt.split("<style>", 1)[1].split("</style>", 1)[0].replace("body{background:transparent}", "")
            await pg.set_content(html_ + "<style>" + css + ".box{bottom:560px}h1{zoom:1.06}.tag{font-size:46px}.g{background:linear-gradient(180deg,rgba(16,16,18,.35) 0%,rgba(16,16,18,0) 30%,rgba(16,16,18,.5) 62%,rgba(16,16,18,.85) 100%)}</style>" + body + "</body></html>")
            await pg.screenshot(path=str(out), type="jpeg", quality=90); await b.close()
    asyncio.run(go())
    return out


# ---------- 음악(직접 합성한 비트) ----------
def make_music(path, T, seed, bpm=None):
    import numpy as np, wave
    sr = 44100; bpm = bpm or 124 + (seed % 4) * 4
    beat = 60 / bpm; n = int(sr * T); t = np.arange(n) / sr; out = np.zeros(n); rng = np.random.default_rng(seed)
    def add(sig, st):
        i = int(st * sr); j = min(n, i + len(sig))
        if i < n: out[i:j] += sig[:j - i]
    k = np.arange(int(.35 * sr)) / sr; kick = np.sin(2 * np.pi * (50 + 110 * np.exp(-k * 28)) * k) * np.exp(-k * 9)
    h = np.arange(int(.06 * sr)) / sr; hat = rng.standard_normal(len(h)) * np.exp(-h * 70) * .25
    c = np.arange(int(.18 * sr)) / sr; clap = rng.standard_normal(len(c)) * np.exp(-c * 22) * .45
    for b in range(int(T / beat) + 2):
        st = b * beat
        if st >= 1.0:
            add(kick * .95, st); add(hat, st + beat / 2)
            if b % 2: add(clap, st)
        if st >= 4.0: add(hat * .7, st + beat / 4); add(hat * .7, st + 3 * beat / 4)
    base = [220, 174.61, 261.63, 196.0] if seed % 2 == 0 else [196.0, 220, 174.61, 261.63]
    def tone(f, d, a, saw=True):
        x = np.arange(int(d * sr)) / sr; ph = (f * x) % 1
        return ((2 * ph - 1) if saw else np.sin(2 * np.pi * f * x)) * np.exp(-x * a)
    for bar in range(int(T / (4 * beat)) + 1):
        r = base[bar % 4]; st = bar * 4 * beat
        if st >= 2 * beat:
            for q in range(8): add(tone(r / 2, beat / 2, 5, False) * .5, st + q * beat / 2)
        ch = [1, 1.26, 1.498, 2] if bar % 4 else [1, 1.189, 1.498, 2]
        for q in range(16):
            if st + q * beat / 4 >= 4.0: add(tone(r * 2 * ch[q % 4], beat / 4, 10) * .16, st + q * beat / 4)
        d = 4 * beat; x = np.arange(int(d * sr)) / sr; env = np.minimum(1, x * 3) * np.minimum(1, (d - x) * 3)
        add(sum(np.sin(2 * np.pi * r * m * x) for m in (1, ch[1], 1.498)) * .07 * env, st)
    out *= np.minimum(1, t / .5) * np.minimum(1, (T - t) / 1.5)
    out = np.tanh(out * 1.3); out /= np.abs(out).max() * 1.1
    w = wave.open(str(path), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((out * 32767).astype(np.int16).tobytes()); w.close()


def build_video(scenes, seed, power=False):
    N, F = len(scenes), 25
    D, X = (2.2, 0.25) if power else (3.2, 0.4)
    srcs = [pick_clip(sc[0], seed, i) for i, sc in enumerate(scenes)]
    print("배경:", [c.name if c else "사진" for c in srcs])
    asyncio.run(render_scenes(scenes, seed, srcs))
    inputs, filt = [], ""
    for i in range(N):
        first = ["-t", str(D), "-i", str(srcs[i])] if srcs[i] else ["-loop", "1", "-t", str(D), "-i", str(OUT / f"bg{i}.png")]
        inputs += [*first, "-loop", "1", "-t", str(D), "-i", str(OUT / f"tx{i}.png")]
    for i in range(N):
        vf = (f"scale=1080:1920,fps={F},format=yuv420p[v{i}];" if srcs[i] else
              f"scale=1188:2112,zoompan=z='1+0.07*on/({D}*{F})':x='(iw-ow)/2':y='(ih-oh)/2':d=1:s=1080x1920:fps={F},format=yuv420p[v{i}];")
        filt += (f"[{i*2}:v]" + vf +
                 f"[{i*2+1}:v]format=rgba,fade=t=in:st={0.1 if power else 0.25}:d={0.2 if power else 0.5}:alpha=1[t{i}];[v{i}][t{i}]overlay=format=auto,format=yuv420p[s{i}];")
    prev = "s0"
    for i in range(1, N):
        tr = ["slideleft", "fade", "wipeleft", "slideright", "zoomin"][i % 5] if power else "fade"
        filt += f"[{prev}][s{i}]xfade=transition={tr}:duration={X}:offset={round(i*(D-X),2)}[x{i}];"; prev = f"x{i}"
    T = N * D - (N - 1) * X
    silent, wav, final = OUT / "silent.mp4", OUT / "music.wav", OUT / "reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", filt.rstrip(";"), "-map", f"[{prev}]", "-r", str(F),
                    "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(silent)], check=True)
    make_music(wav, T, seed, bpm=(134 + (seed % 4) * 4) if power else None)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(final)], check=True)
    return final


# ---------- 업로드 ----------
def repo_cdn(path, mime):
    """영상·커버를 저장소에 커밋·푸시한 뒤 jsDelivr 주소로 넘긴다(임시 호스팅 사이트를 인스타가 못 가져갈 때 대비). 실패면 None."""
    import shutil, urllib.parse, urllib.request
    try:
        root = Path(__file__).resolve().parent.parent
        dst = root / "threads" / "_host" / Path(path).name
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path, dst)
        g = lambda *a, **k: subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, **k)
        g("config", "user.name", "wp-autopost-bot"); g("config", "user.email", "actions@users.noreply.github.com")
        g("add", "-f", str(dst.relative_to(root)))
        g("commit", "-m", f"릴스 임시 파일 {dst.name}")
        for _ in range(5):
            g("pull", "--rebase", "-q")
            if g("push", "-q").returncode == 0: break
            time.sleep(4)
        else:
            raise RuntimeError("push 실패")
        sha = g("rev-parse", "HEAD").stdout.strip()
        u = f"https://cdn.jsdelivr.net/gh/Kim-beomjun-0112/wp-autopost@{sha}/threads/_host/{urllib.parse.quote(dst.name)}"
        for _ in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=60) as r:
                    ct = r.headers.get("Content-Type", ""); n = int(r.headers.get("Content-Length") or 0)
                if ct.startswith(mime) and n == dst.stat().st_size:
                    print("  (호스팅: jsdelivr)"); return u
                print(f"  (jsdelivr 확인 불일치: {ct} {n})")
            except Exception as e:
                print(f"  (jsdelivr 실패: {str(e)[:70]})")
            time.sleep(5)
    except Exception as e:
        print(f"  (저장소 호스팅 실패: {str(e)[:70]})")
    return None


def host_video(path):
    import hosting
    return repo_cdn(path, "video/mp4") or hosting.upload(path, "video/mp4")


def wait(cid, token, tries=60):
    for _ in range(tries):
        st = tp.call("GET", f"{API}/{cid}", {"fields": "status_code", "access_token": token}).get("status_code")
        if st == "FINISHED": return
        if st in ("ERROR", "EXPIRED"): raise RuntimeError(f"컨테이너 {cid} 상태 {st}")
        time.sleep(5)
    raise RuntimeError("릴스 처리 시간 초과")


def caption(name):
    head = {"신규 소개": "마라톤 대회, 아직도 하나씩 검색하세요? 🏃\n전국 대회 일정·접수·코스·참가비를 한 곳에서, 러닝화 계급표와 준비 팁까지 모았어요.\n여러분은 그냥 뛰기만 하세요^_^",
            "이번 주 대회": "이번 주말, 어디서 뛸까요? 🏃\n이번 주 대회를 한눈에 확인하고 저장해 두세요.",
            "대회 전날": "대회 전날 이것만은 꼭! ✅\n러닝화·번호표 챙기고, 탄수화물 식사에 충분한 수면까지.",
            "러닝화": "내 발에 맞는 러닝화는? 👟\n입문·훈련·대회용까지 계급표로 한눈에 비교해 보세요.",
            "초보 응원": "처음 뛰는 10km, 걱정 마세요 💛\n준비는 RUN42195가, 달리기는 여러분이.",
            "매거진": "달리기 전에 5분만 읽어요 📖\n대회 후기와 코스 팁을 매거진에 모았어요.",
            "힘 메시지": "오늘도 달리는 당신에게 🔥\n힘들 땐 저장해 두고, 뛰기 전에 한 번씩 다시 꺼내 보세요."}[name]
    return f"{head}\n👉 프로필 링크에서 확인하세요 (run-42195.com)\n.\n{HASH}"


def main():
    now = tp.now_kst(); mode = os.environ.get("MODE", "auto").strip()
    rows = read_log(); token, uid = os.environ.get("RUN_IG_TOKEN", ""), os.environ.get("RUN_IG_USER_ID", "")
    if "--due" in sys.argv:
        print("yes" if mode in ("now", "dry") or is_due(now, rows) else ""); return
    if mode == "auto" and not is_due(now, rows):
        print("아직 올릴 때가 아니에요"); return
    n = today_count(now, rows, "posted")
    k = sum(1 for r in rows if r["status"] == "posted" and r["episode"] != "M")   # 정보편 순번(힘 메시지 'M' 제외)
    power = n == len(SLOTS) - 1                    # 마지막 슬롯 = 하루 한 편 힘 메시지 20초
    if power:
        mi, scenes = moti_pick(now.date(), rows); ep, name = "M", "힘 메시지"
    elif n == 0:                                   # 첫 슬롯은 매일 '이번 주 대회 N곳' 숫자 후크(대회 없으면 순번대로)
        ep, name, scenes = pick_episode(now.date(), 1)
        if name != "이번 주 대회":
            ep, name, scenes = pick_episode(now.date(), k)
    else:
        ep, name, scenes = pick_episode(now.date(), k + 2)
        if name == "이번 주 대회":
            ep, name, scenes = pick_episode(now.date(), k + 3)
    print(f"KST {now:%F %H:%M} · 편 {ep} '{name}' · 장면 {len(scenes)}개")
    video = build_video(scenes, now.toordinal() * 10 + n, power=power)
    cap = caption(name)
    if mode == "dry":
        print(cap, "\n영상:", video, video.stat().st_size // 1024, "KB"); return
    if not (token and uid): sys.exit("RUN_IG_TOKEN / RUN_IG_USER_ID 가 없어요")
    try:
        url = host_video(video)
        params = {"media_type": "REELS", "video_url": url, "caption": cap, "share_to_feed": "true", "access_token": token}
        try:   # 커버(썸네일): 실패해도 영상 업로드는 계속
            import hosting
            cov = build_cover(scenes, now.toordinal() * 10 + n, name)
            params["cover_url"] = repo_cdn(cov, "image/jpeg") or hosting.upload(cov, "image/jpeg")
        except Exception as e:
            print("커버 생략:", e)
        cid = tp.call("POST", f"{API}/{uid}/media", params)["id"]
        wait(cid, token); time.sleep(3)
        pid = tp.call("POST", f"{API}/{uid}/media_publish", {"creation_id": cid, "access_token": token})["id"]
        note = name + (f" #{mi}" if power else "")
        tt = os.environ.get("RUN_THREADS_TOKEN", "")
        if tt:
            try:
                # 스레드 본문엔 링크를 넣지 않고, 링크는 항상 첫 댓글로
                body = cap.replace("👉 프로필 링크에서 확인하세요 (run-42195.com)", "👇 링크는 첫 댓글에 있어요")
                tid = tp.create({"media_type": "VIDEO", "video_url": url, "text": body[:480], "access_token": tt})
                tp.wait(tid, tt, tries=60); thread_id = tp.publish(tid, tt); print("스레드 릴스 완료")
                try:
                    time.sleep(5)
                    rp = {"media_type": "TEXT", "text": "전국 대회 일정 한눈에 👉 https://run-42195.com", "reply_to_id": thread_id,
                          "link_attachment": "https://run-42195.com", "access_token": tt}
                    rid = tp.create(rp); tp.wait(rid, tt); tp.publish(rid, tt); print("스레드 첫 댓글(링크) 완료")
                except Exception as e:
                    print("  (스레드 링크 댓글 실패)", str(e)[:150]); note += " / threads_link_failed"
            except Exception as e:
                print("  (스레드 영상 실패)", str(e)[:150]); note += " / threads_failed"
        write_log([now.date(), f"{now:%H:%M}", ep, "posted", pid, note]); print("릴스 발행 완료", pid)
        try:
            time.sleep(5); tp.call("POST", f"{API}/{pid}/comments", {"message": "전국 대회 일정 👉 https://run-42195.com", "access_token": token})
        except Exception as e:
            print("  (댓글 실패)", str(e)[:150])
    except Exception as e:
        write_log([now.date(), f"{now:%H:%M}", ep, "error", "", str(e)[:150].replace("\n", " ")]); print("실패:", e); sys.exit(1)


if __name__ == "__main__":
    main()
