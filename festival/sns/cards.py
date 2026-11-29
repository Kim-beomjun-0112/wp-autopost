"""매일매일e축제 카드뉴스(티켓 디자인) 4장 렌더링.

  1장 표지  : 한국관광공사 공식 사진이 있으면 원본 그대로(자르기·글씨 얹기 없음) + 출처,
              없으면 정보판 4칸(장소 / 관람 / 볼거리 / D-DAY)
  2장 안내  : 기간·장소·내용·특징
  3장 포인트: 볼거리 3가지
  4장 마무리: 전국 축제 캘린더 안내
크기 1080×1350(4:5), JPEG. 이모지는 쓰지 않는다.
"""
import base64
import html
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT = HERE.parent / "fonts" / "Jua-Regular.ttf"
SITE_LABEL = "매일매일e축제"
CAL_LABEL = "fc.qjawnsl112.com"
W, H = 1080, 1350


def _uri(data, mime):
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def _icon(name):
    return _uri((HERE / "icons" / f"{name}_3d.png").read_bytes(), "image/png")


def esc(s):
    return html.escape(str(s or ""), quote=False)


BASE = """@font-face{font-family:Jua;src:url(%s)}
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1350px;position:relative;overflow:hidden;background:#23262d;color:#fff;
 font-family:'Noto Sans CJK KR','Noto Sans KR','Pretendard','Apple SD Gothic Neo',sans-serif;word-break:keep-all;text-wrap:balance}
body:before{content:'';position:absolute;inset:0;background:radial-gradient(circle at 85%% 8%%,#e6399555,transparent 45%%),radial-gradient(circle at 5%% 95%%,#00b4d855,transparent 45%%)}
.jua{font-family:Jua,'Noto Sans CJK KR',sans-serif;font-weight:400}
.top{position:absolute;top:48px;left:60px;right:60px;display:flex;justify-content:space-between;font-size:30px;font-weight:700;color:#ffffffb0;letter-spacing:2px}
.foot{position:absolute;bottom:40px;left:0;right:0;text-align:center;font-size:30px;font-weight:700;color:#ffffffb0}
.hd{background:#ffe45c;padding:24px 54px;font-size:30px;font-weight:900;letter-spacing:6px;display:flex;justify-content:space-between;color:#23262d}
.tk{position:relative;background:#fff8ec;color:#23262d;border-radius:40px;overflow:hidden}
.cut{position:relative;border-top:5px dashed #23262d55;margin:30px 50px 0}
.cut:before,.cut:after{content:'';position:absolute;width:76px;height:76px;border-radius:50%%;background:#23262d;top:-40px}
.cut:before{left:-88px}.cut:after{right:-88px}
.big{padding:30px 54px 0;display:flex;align-items:baseline;gap:18px;color:#e63995}
.big b{font-size:190px;line-height:1}.big span{font-size:58px;font-weight:900}
h1{padding:22px 54px 0;line-height:1.15;color:#23262d}
.meta{padding:14px 54px 0;font-size:40px;font-weight:700;color:#5b606a}
.wrap{position:absolute;left:60px;right:60px;top:130px;bottom:110px;display:flex;flex-direction:column;justify-content:center}
.list{list-style:none;padding:0 54px 10px}
.list li{display:flex;gap:22px;align-items:flex-start;padding:24px 0;border-bottom:3px dashed #23262d33}
.list li:last-child{border:0}
.list b{flex:none;font-size:32px;background:#23262d;color:#ffe45c;border-radius:12px;padding:8px 18px;margin-top:4px}
.list p{font-size:42px;font-weight:700;line-height:1.35}
.bar{height:90px;margin:0 54px 44px;background:repeating-linear-gradient(90deg,#23262d 0 6px,transparent 6px 12px,#23262d 12px 14px,transparent 14px 26px)}
""" % _uri(FONT.read_bytes(), "font/ttf")

HD = '<div class="hd"><span>ADMIT ONE</span><span>FESTIVAL %s</span></div>'


def _title_px(name):
    n = len(name)
    return 96 if n <= 9 else 82 if n <= 11 else 70 if n <= 13 else 60 if n <= 16 else 52


def _frame(inner, n, year, css=""):
    top = f'<div class="top"><span>{SITE_LABEL}</span><span>{CAL_LABEL}</span></div>'
    return f"<!doctype html><meta charset=utf-8><style>{BASE}{css}</style>{top}{inner}<div class=\"foot\">{n} / 4</div>"


def _panel_cell(label, big, sub, bg, fg="#23262d", acc="#e63995", big_px=64):
    return (f'<div style="background:{bg};color:{fg};border-radius:18px;padding:18px 26px;display:flex;flex-direction:column;justify-content:space-between;gap:4px;min-width:0">'
            f'<div style="font-size:30px;font-weight:900;color:{acc}">{esc(label)}</div>'
            f'<div class="jua" style="font-size:{big_px}px;line-height:1;white-space:nowrap;overflow:hidden">{esc(big)}</div>'
            f'<div style="font-size:29px;font-weight:700;line-height:1.28;opacity:.85;white-space:pre-line">{esc(sub)}</div></div>')


def _big_px(s, base=64, width=360):
    """정보판 핵심어가 칸을 넘치지 않게 글자 수에 맞춰 줄인다."""
    n = max(1, len(str(s)))
    return min(base, int(width / n / 0.95))


def card1(d, photo_bytes=None, photo_mime="image/jpeg"):
    name = d["name"]
    tpx = _title_px(name)
    meta = f'{esc(d["place"])} · {esc("요금은 공식 안내 확인" if d["fee"] == "요금 확인" else d["fee"])}'
    css = ".tk{position:absolute;left:60px;right:60px;top:130px;padding-bottom:30px}.ph{padding:34px 54px 0}"
    if photo_bytes:
        css += ".ph .box{width:100%;height:500px;display:flex;align-items:center;justify-content:center}.ph img{max-width:100%;max-height:500px;display:block}"
        css += ".cr{padding:10px 54px 0;font-size:24px;color:#5b606a}"
        body = (f'<div class="ph"><div class="box"><img src="{_uri(photo_bytes, photo_mime)}"></div></div>'
                f'<div class="cr">{esc(d["photo"]["credit"])}</div>')
        big_pad = "20px"
    else:
        css += ".pn{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:14px;height:479px}"
        cells = [
            _panel_cell("장소", d["region"], d["venue_short"], "#ffe45c", big_px=_big_px(d["region"])),
            _panel_cell("관람", d["fee"], d["fee_sub"], "#ffd6e8", big_px=_big_px(d["fee"])),
            _panel_cell("볼거리", d["hl_big"], d["hl_sub"], "#d4f1ff", acc="#0077b6", big_px=_big_px(d["hl_big"])),
            _panel_cell("D-DAY", d["dday"], d["dday_sub"], "#23262d", fg="#fff", acc="#ffe45c", big_px=_big_px(d["dday"])),
        ]
        body = f'<div class="ph"><div class="pn">{"".join(cells)}</div></div>'
        big_pad = "34px"
    inner = (f'<div class="tk">{HD % esc(d["year"])}{body}'
             f'<div class="big jua" style="padding-top:{big_pad}"><b>{esc(d["date_big"])}</b><span>{esc(d["date_label"])}</span></div>'
             f'<div class="cut"></div>'
             f'<h1 class="jua" style="font-size:{tpx}px">{esc(name)}</h1>'
             f'<p class="meta">{meta}</p></div>')
    return _frame(inner, 1, d["year"], css)


def card2(d):
    rows = []
    for label, val in d["info"][:4]:
        if label == "기간":
            val = d["period_compact"]
        rows.append(f'<li><b>{esc(label)}</b><p>{esc(val).replace(chr(10), "<br>")}</p></li>')
    inner = f'<div class="wrap"><div class="tk">{HD % esc(d["year"])}<ul class="list" style="padding-top:20px">{"".join(rows)}</ul></div></div>'
    css = ".tk:before,.tk:after{content:'';position:absolute;width:76px;height:76px;border-radius:50%;background:#23262d;top:60px;transform:translateY(-50%)}.tk:before{left:-38px}.tk:after{right:-38px}"
    return _frame(inner, 2, d["year"], css)


def card3(d):
    items = []
    for i, (name, desc) in enumerate(d["points"][:3], 1):
        sub = f'<span style="font-size:38px;color:#5b606a;line-height:1.35">{esc(desc)}</span>' if desc else ""
        items.append(f'<li style="flex-direction:column;align-items:flex-start;gap:6px"><span class="jua" style="font-size:58px;color:#e63995;line-height:1.15">{i}. {esc(name)}</span>{sub}</li>')
    inner = f'<div class="wrap"><div class="tk">{HD % esc(d["year"])}<ul class="list" style="padding-top:16px">{"".join(items)}</ul></div></div>'
    css = ".tk:before,.tk:after{content:'';position:absolute;width:76px;height:76px;border-radius:50%;background:#23262d;top:60px;transform:translateY(-50%)}.tk:before{left:-38px}.tk:after{right:-38px}"
    return _frame(inner, 3, d["year"], css)


def card4(d):
    inner = (f'<div class="wrap"><div class="tk" style="text-align:center">{HD % esc(d["year"])}'
             f'<div style="padding:50px 54px 0"><img src="{_icon("ferris_wheel")}" style="width:260px">'
             f'<h1 class="jua" style="font-size:88px;padding:10px 0 0">다음 축제 티켓은<br>어디일까?</h1></div>'
             f'<div class="cut" style="margin-top:40px"></div>'
             f'<div style="padding:34px 54px 0"><p class="jua" style="font-size:60px;color:#e63995">전국 축제 캘린더</p>'
             f'<p class="meta" style="padding:10px 0 0">프로필 링크에서 날짜별로 확인</p></div><div class="bar" style="margin-top:44px"></div></div></div>')
    return _frame(inner, 4, d["year"])


def build_html(d, photo_bytes=None, photo_mime="image/jpeg"):
    return [card1(d, photo_bytes, photo_mime), card2(d), card3(d), card4(d)]


def render_sync(htmls, outdir, prefix="card"):
    """HTML 4장을 1080×1350 JPEG 로 찍는다. 파일 경로 목록을 돌려준다."""
    from playwright.sync_api import sync_playwright
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        for i, h in enumerate(htmls, 1):
            pg.set_content(h)
            pg.wait_for_timeout(350)
            fp = out / f"{prefix}{i}.jpg"
            pg.screenshot(path=str(fp), type="jpeg", quality=90)
            paths.append(fp)
        b.close()
    return paths


def photo_ok(photo_bytes):
    """사진 크기·비율 확인: 세로로 긴 사진(가로/세로 < 1.1)은 표지에 안 쓰고 정보판으로 간다."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(photo_bytes))
        w, h = im.size
        return w >= 600 and w / h >= 1.1, im.format
    except Exception:  # noqa: BLE001
        return False, None
