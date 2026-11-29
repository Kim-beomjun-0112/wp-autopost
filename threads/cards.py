"""RUN42195 Threads 카드 렌더러 (1080x1350, 3장 캐러셀).
A = 이번 주 대회 일정, B = 대회 준비 팁, C = 브랜드 소개(주 1회)
사진은 photos/pNNN.jpg 풀에서 날짜 기반으로 돌려 쓴다(같은 사진 연속 사용 방지).
"""
import asyncio, base64, os, html
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
Y = "#F2C200"; K = "#101012"

# 주제별 사진 풀 (photos/pNNN.jpg 번호)
POOL = {
    "start":  [121, 122, 123, 124, 57, 58, 59, 60, 69, 70, 71, 72, 77, 78, 79, 80, 109, 110, 111, 112],          # 출발선·아치·스타트
    "crowd":  [125, 126, 127, 128, 25, 26, 27, 28, 43, 44, 41, 42, 113, 114, 115, 116],                           # 군중·그룹런
    "road":   [1, 2, 3, 4, 5, 6, 7, 73, 74, 75, 76, 36, 37, 38, 39, 40, 85, 86, 87, 88, 105, 106, 107, 108], # 길 위 러너
    "city":   [117, 118, 119, 120, 81, 82, 83, 84, 49, 50, 51, 52, 61, 62, 63, 64, 101, 102, 103, 104],          # 도시·야경·비
    "gear":   [8, 9, 10, 11, 17, 18, 19, 20, 65, 66, 67, 68, 53, 54, 55, 56, 12, 13, 14, 15, 16, 45, 46, 47, 48, 97, 98, 99, 100],
    "brand":  [21, 22, 23, 24, 29, 30, 31, 32, 33, 34, 35, 89, 90, 91, 92, 93, 94, 95, 96],
}


def b64(n):
    with open(os.path.join(HERE, "photos", f"p{n:03d}.jpg"), "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


def _groups(theme):
    """사진 4장 = 한 장면의 변형(번호 (n-1)//4 이 같으면 같은 장면). 장면 묶음 단위로 돌려 쓴다."""
    g = {}
    for n in POOL[theme]:
        g.setdefault((n - 1) // 4, []).append(n)
    return list(g.values())


def pick(theme, seed, k=0, used=None):
    """장면 묶음을 먼저 고르고, 묶음 안 변형은 날마다 바꾼다. used(한 영상에서 이미 쓴 묶음)에 있으면 다른 주제에서라도 새 장면을 찾는다."""
    used = set() if used is None else used
    cand = _groups(theme)
    start = (seed * 3 + k * 5) % len(cand)
    order = cand[start:] + cand[:start]
    for th in POOL:   # 이 주제에 안 쓴 장면이 없으면 다른 주제에서
        if th != theme:
            order += _groups(th)
    for g in order:
        gid = (g[0] - 1) // 4
        if gid not in used:
            used.add(gid)
            return g[(seed // 7 + k) % len(g)]
    return order[0][0]


BASE = f"""<style>*{{margin:0;box-sizing:border-box}}
body{{width:1080px;height:1350px;font-family:'Pretendard','Noto Sans CJK KR',sans-serif;position:relative;overflow:hidden;color:#fff;background:{K}}}
.bg{{position:absolute;inset:0;background-size:cover;background-position:center}}
.logo{{position:absolute;left:72px;top:64px;display:flex;align-items:center;gap:18px;font-weight:900;font-size:34px}}
.logo i{{display:block;width:56px;height:56px;border-radius:16px;background:{Y};color:{K};font-style:normal;text-align:center;line-height:52px;font-size:38px}}
.pg{{position:absolute;right:72px;top:74px;font-size:28px;font-weight:700;opacity:.85}}
.foot{{position:absolute;left:72px;right:72px;bottom:64px;font-size:30px;font-weight:700;display:flex;justify-content:space-between}}
.tag{{display:inline-block;background:{Y};color:{K};font-size:38px;font-weight:900;padding:8px 24px;border-radius:12px}}
.hl{{color:{Y}}}</style>"""


def page(photo, grad, inner, n, tot=3):
    return (f"<html><head><meta charset=utf-8>{BASE}</head><body>"
            f"<div class=bg style=\"background-image:url('{b64(photo)}')\"></div>"
            f"<div class=bg style='background:{grad}'></div>"
            f"<div class=logo><i>R</i>RUN42195</div><div class=pg>{n}/{tot}</div>{inner}"
            f"<div class=foot><span>run-42195.com</span><span>@run_42195dotcom</span></div></body></html>")


G_COVER = "linear-gradient(180deg,rgba(16,16,18,.55) 0%,rgba(16,16,18,.05) 35%,rgba(16,16,18,.55) 62%,rgba(16,16,18,.92) 100%)"
G_DARK = "linear-gradient(180deg,rgba(16,16,18,.84) 0%,rgba(16,16,18,.8) 100%)"
G_END = "linear-gradient(180deg,rgba(16,16,18,.1) 0%,rgba(16,16,18,.35) 40%,rgba(16,16,18,.93) 100%)"
e = html.escape


def cover(tag, lines, photo, hl=None, size=132):
    """lines: 줄 리스트. hl: 노랑으로 강조할 줄 인덱스."""
    out = "<br>".join(f"<span class=hl>{e(l)}</span>" if hl is not None and i == hl else e(l) for i, l in enumerate(lines))
    return page(photo, G_COVER,
                f"<div style='position:absolute;left:72px;right:72px;bottom:190px'><div class=tag>{e(tag)}</div>"
                f"<div style='font-size:{size}px;font-weight:900;line-height:1.14;margin-top:28px;text-shadow:0 4px 30px rgba(0,0,0,.5)'>{out}</div></div>", 1)


def end(small, big, photo, n=3):
    big_html = "<br>".join(e(l) for l in big)
    return page(photo, G_END,
                f"<div style='position:absolute;left:72px;right:72px;bottom:190px'><div style='font-size:56px;font-weight:800'>{e(small)}</div>"
                f"<div style='font-size:136px;font-weight:900;line-height:1.1;margin-top:26px;color:{Y}'>{big_html}</div></div>", n)


def rows(title, items, photo, n=2):
    """items: [(번호/날짜, 제목, 부제)]"""
    h = ""
    wide = max(len(a) for a, _, _ in items) > 3
    pad = 34 if len(items) <= 4 else 24
    for a, t, s in items:
        h += (f"<div style='display:flex;gap:30px;padding:{pad}px 0;border-top:3px solid rgba(255,255,255,.35)'>"
              f"<div style='font-size:{54 if wide else 70}px;font-weight:900;color:{Y};width:{280 if wide else 120}px;flex:none;line-height:1.25'>{e(a)}</div>"
              f"<div><div style='font-size:54px;font-weight:900;line-height:1.2'>{e(t)}</div>"
              f"<div style='font-size:34px;margin-top:6px;opacity:.85'>{e(s)}</div></div></div>")
    return page(photo, G_DARK,
                f"<div style='position:absolute;left:72px;right:72px;top:210px'><div style='font-size:46px;font-weight:800;color:{Y};margin-bottom:22px'>{e(title)}</div>{h}"
                f"<div style='border-top:3px solid rgba(255,255,255,.35)'></div></div>", n)


# ---------- 카드 종류별 구성 ----------
def card_A(races, seed, date_label, total=None):
    """races: [{'d':'11/1(토)','name':..,'place':..}] 최대 4개"""
    items = [(r["d"], r["name"], r["place"]) for r in races[:4]]
    return [
        cover("이번 주 마라톤", [date_label, f"대회 {total or len(races)}곳"], pick("start", seed), hl=1, size=140),
        rows("놓치지 마세요", items, pick("crowd", seed), 2),
        end("일정은 매일 아침 올려드려요", ["팔로우하고", "일정 받기"], pick("road", seed), 3),
    ]


def card_B(tip, seed):
    """tip: {'tag','title':[줄],'items':[(번호,제목,부제)],'theme'}"""
    th = tip.get("theme", "gear")
    return [
        cover(tip["tag"], tip["title"], pick(th, seed), hl=tip.get("hl"), size=tip.get("size", 124)),
        rows(tip["list_title"], tip["items"], pick("city" if th == "gear" else "gear", seed, 1), 2),
        end(tip["end_small"], tip["end_big"], pick("road", seed, 2), 3),
    ]


def card_C(seed):
    return [
        cover("전국 마라톤 정보", ["여러분은", "그냥 뛰기만", "하세요"], pick("road", seed), hl=1),
        rows("RUN42195가 챙겨요", [("01", "전국 대회 일정", "날짜·장소·종목을 한눈에"), ("02", "접수·참가비", "마감 전에 놓치지 않게"),
                                   ("03", "코스·교통 가이드", "당일 동선까지 미리 확인"), ("04", "러닝화·장비", "고르는 법부터 관리까지")], pick("brand", seed), 2),
        end("전국 마라톤 정보를 책임집니다", ["팔로우하고", "일정 받기"], pick("start", seed, 2), 3),
    ]


async def render(htmls, outdir, prefix):
    os.makedirs(outdir, exist_ok=True)
    paths = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        for i, h in enumerate(htmls, 1):
            await pg.set_content(h)
            await pg.wait_for_timeout(250)
            path = os.path.join(outdir, f"{prefix}{i}.png")
            await pg.screenshot(path=path)
            paths.append(path)
        await b.close()
    return paths


def render_sync(htmls, outdir, prefix):
    return asyncio.run(render(htmls, outdir, prefix))
