#!/usr/bin/env python3
"""매일매일e경제 카드 렌더러 (HTML → PNG 1080×1350).

사용법:
  python3 eco/cards/render.py <cards.json> <출력폴더>
    → 출력폴더/card-1.png … card-5.png

cards.json 형식은 eco/cards/sample-2026-10-06.json 참고.
글자 안의 **굵게** 는 강조색(빨강)으로, ==형광== 은 노란 형광펜으로 표시된다.
디자인(색·폰트·크기)은 이 파일의 CSS 한 곳에서만 정한다 → 5장이 항상 같은 모양.
"""
import html, json, re, sys
from pathlib import Path

W, H = 1080, 1350

ICONS = {
 "chart": '<path d="M4 20V10M10 20V4M16 20v-8M22 20H2" stroke-width="2.4" stroke-linecap="round"/>',
 "bank": '<path d="M3 9l9-5 9 5M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
 "chip": '<rect x="7" y="7" width="10" height="10" rx="1.5" stroke-width="2.2"/><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" stroke-width="2.2" stroke-linecap="round"/>',
 "coin": '<circle cx="12" cy="12" r="9" stroke-width="2.2"/><path d="M9.5 8h4a2 2 0 010 4h-4zM9.5 12h4.5a2 2 0 010 4H9.5zM9.5 8v8M11 6v2M13 6v2M11 16v2M13 16v2" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
 "oil": '<path d="M12 3s6 6.5 6 11a6 6 0 01-12 0c0-4.500 6-11 6-11z" stroke-width="2.2" stroke-linejoin="round"/>',
 "globe": '<circle cx="12" cy="12" r="9" stroke-width="2.2"/><path d="M3 12h18M12 3c3 3.500 3 14.500 0 18M12 3c-3 3.500-3 14.500 0 18" stroke-width="2"/>',
 "calendar": '<rect x="3" y="5" width="18" height="16" rx="2" stroke-width="2.2"/><path d="M3 10h18M8 3v4M16 3v4" stroke-width="2.2" stroke-linecap="round"/>',
 "check": '<path d="M5 12.500l4.500 4.500L19 7.500" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>',
 "bulb": '<path d="M9 18h6M10 21h4M12 3a6 6 0 00-3.500 10.900c.6.5 1 1.300 1 2.100h5c0-.8.4-1.600 1-2.100A6 6 0 0012 3z" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
 "doc": '<path d="M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
 "home": '<path d="M3 11l9-7 9 7M5.500 10v10h13V10" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
 "shield": '<path d="M12 3l8 3v6c0 4.500-3.500 8-8 9-4.500-1-8-4.500-8-9V6z" stroke-width="2.2" stroke-linejoin="round"/>',
}

def icon(name, size=28, color="currentColor"):
    body = ICONS.get(name, ICONS["chart"])
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}">{body}</svg>'

def rich(t):
    t = html.escape(str(t))
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"==(.+?)==", r"<mark>\1</mark>", t)
    return t.replace("\n", "<br>")

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1350px}
body{font-family:'Noto Sans CJK KR','Noto Sans KR',sans-serif;background:#EDF1F8;color:#14213D;
  word-break:keep-all;overflow:hidden;-webkit-font-smoothing:antialiased}
b{font-weight:800;color:#D92B2B} mark{background:linear-gradient(transparent 55%,#FFE066 55%);color:inherit;font-weight:800;padding:0 2px}
.card{width:1080px;height:1350px;display:flex;flex-direction:column}
/* 헤더 */
.hd{background:linear-gradient(135deg,#0A1B45 0%,#123A8C 100%);color:#fff;padding:30px 44px 34px;position:relative;overflow:hidden}
.hd:before{content:"";position:absolute;right:-90px;top:-120px;width:420px;height:420px;border-radius:50%;
  background:radial-gradient(circle,rgba(255,255,255,.13),rgba(255,255,255,0) 68%)}
.hd:after{content:"";position:absolute;left:0;right:0;bottom:0;height:8px;background:#FFC928}
.top{display:flex;justify-content:space-between;align-items:center;font-size:25px;font-weight:500;opacity:.95}
.brand{display:flex;align-items:center;gap:12px}
.brand i{font-style:normal;background:#FFC928;color:#0A1B45;font-weight:900;border-radius:8px;padding:2px 12px;font-size:23px}
.pg{background:#FFC928;color:#0A1B45;font-weight:900;border-radius:999px;padding:4px 20px;font-size:24px}
.kick{margin-top:24px;display:inline-flex;align-items:center;gap:10px;font-size:26px;font-weight:700;color:#FFC928}
.kick .no{background:#FFC928;color:#0A1B45;width:44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:27px}
h1{font-size:68px;line-height:1.16;font-weight:900;letter-spacing:-1.5px;margin-top:12px}
h1 em{font-style:normal;color:#FFC928}
.sub{margin-top:14px;font-size:28px;font-weight:400;opacity:.92;line-height:1.4}
/* 본문 */
.bd{flex:1;padding:26px 34px 6px;display:flex;flex-direction:column;gap:18px;min-height:0;justify-content:space-between}
.bd>*{flex:none}
.pn{background:#fff;border-radius:18px;border:2px solid var(--c);overflow:hidden;box-shadow:0 3px 0 rgba(10,27,69,.06)}
.pn>.h{background:var(--c);color:#fff;font-weight:800;font-size:30px;padding:9px 22px;display:flex;align-items:center;gap:12px}
.pn>.h small{font-size:24px;font-weight:500;opacity:.9;margin-left:auto}
.pn>.b{padding:14px 24px 16px}
.blue{--c:#1F5FD1}.green{--c:#0E8F5B}.orange{--c:#E8730C}.purple{--c:#6A3FC4}.navy{--c:#0A1B45}.red{--c:#D92B2B}.gold{--c:#C48A00}
ul.f{list-style:none;display:flex;flex-direction:column;gap:12px}
ul.f li{position:relative;padding-left:32px;font-size:31px;line-height:1.4;font-weight:500}
ul.f li:before{content:"";position:absolute;left:4px;top:18px;width:14px;height:14px;border-radius:3px;background:var(--c)}
.tx{font-size:31px;line-height:1.48;font-weight:500}
/* 숫자 타일 */
.tiles{display:grid;gap:16px}
.t3{grid-template-columns:repeat(3,1fr)} .t2{grid-template-columns:repeat(2,1fr)}
.tile{background:#fff;border-radius:16px;border:2px solid #D5DEEE;padding:16px 10px 16px;text-align:center;position:relative;overflow:hidden}
.tile:before{content:"";position:absolute;left:0;right:0;top:0;height:8px;background:var(--c,#1F5FD1)}
.tile .l{font-size:26px;font-weight:700;color:#44506B;margin-top:6px}
.tile .v{font-size:54px;font-weight:900;letter-spacing:-1px;line-height:1.2;color:#0A1B45;white-space:nowrap}
.tile .v.up{color:#D92B2B}.tile .v.down{color:#1F5FD1}
.tile .s{font-size:24px;font-weight:500;color:#5C6885;line-height:1.3}
/* 흐름 */
.flow{display:flex;align-items:stretch;gap:8px}
.flow .st{flex:1;background:var(--c);color:#fff;border-radius:14px;padding:13px 8px;text-align:center;font-size:26px;font-weight:800;line-height:1.3;display:flex;align-items:center;justify-content:center}
.flow .ar{align-self:center;color:#0A1B45;font-size:34px;font-weight:900}
/* 표지 목록 */
.lst{display:flex;flex-direction:column;gap:16px}
.it{display:flex;gap:18px;align-items:center;background:#fff;border-radius:18px;border:2px solid var(--c);padding:15px 22px}
.it .n{flex:none;width:80px;height:80px;border-radius:18px;background:var(--c);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:900;font-size:22px;line-height:1.1}
.it .n svg{margin-bottom:2px}
.it .tt{font-size:36px;font-weight:900;letter-spacing:-.5px;color:#0A1B45}
.it .ds{font-size:27px;font-weight:500;color:#33405E;margin-top:3px;line-height:1.35}
/* 표 */
table{width:100%;border-collapse:collapse;font-size:30px}
th{background:#0A1B45;color:#fff;font-weight:700;padding:6px 12px 14px;font-size:25px}
td{padding:13px 16px;border-bottom:2px solid #E3E9F4;vertical-align:middle;line-height:1.35;font-weight:500}
td.d{font-weight:900;color:#1F5FD1;white-space:nowrap;text-align:center;width:170px}
td.e{font-weight:800;width:360px}
tr.hot td{background:#FFF3F0} tr.hot td.d{color:#D92B2B}
tr:last-child td{border-bottom:0}
.tag{display:inline-block;background:#D92B2B;color:#fff;font-size:21px;font-weight:800;border-radius:6px;padding:1px 8px;margin-right:6px;vertical-align:3px}
/* 푸터 */
.ft{padding:14px 40px 20px;font-size:22px;color:#5C6885;display:flex;justify-content:space-between;gap:20px;align-items:flex-end;line-height:1.4}
.ft .r{white-space:nowrap;font-weight:700;color:#0A1B45}
.dis{font-size:23px;color:#5C6885;text-align:center}
/* 시장 대시보드 */
.mk{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.m{background:#F5F8FD;border:2px solid #D5DEEE;border-radius:14px;padding:7px 8px 9px;text-align:center}
.m .l{font-size:22px;font-weight:700;color:#44506B}
.m .v{font-size:35px;font-weight:900;letter-spacing:-.8px;color:#0A1B45;line-height:1.25;white-space:nowrap}
.m .c{font-size:23px;font-weight:800}
.m.up{background:#FFF4F2;border-color:#F3C6C0}.m.up .c{color:#D92B2B}
.m.down{background:#F1F6FF;border-color:#BFD3F5}.m.down .c{color:#1F5FD1}
.m.flat .c{color:#5C6885}
/* 뉴스 묶음 */
.nw{display:flex;flex-direction:column;gap:9px}
.nw div{font-size:28px;line-height:1.4;font-weight:500;padding-left:26px;position:relative}
.nw div:before{content:"";position:absolute;left:2px;top:15px;width:12px;height:12px;border-radius:50%;background:var(--c)}
/* 캘린더 */
.cal{display:flex;flex-direction:column}
.cal .r{display:grid;grid-template-columns:96px 84px 1fr 70px;align-items:center;gap:8px;padding:9px 20px;border-bottom:2px solid #E3E9F4;font-size:27px;font-weight:500}
.cal .r:last-child{border-bottom:0}
.cal .tm{font-weight:900;color:#1F5FD1}.cal .co{font-size:22px;font-weight:800;color:#fff;background:#44506B;border-radius:6px;text-align:center;padding:1px 0}
.cal .co.kr{background:#0E8F5B}.cal .co.us{background:#1F5FD1}.cal .co.fed{background:#6A3FC4}.cal .co.er{background:#E8730C}
.cal .st{color:#D92B2B;font-size:24px;letter-spacing:1px;text-align:right}
.cal .r.hot{background:#FFF3F0}
.pn>.h.sm{font-size:26px;padding:6px 20px}
.wy{font-size:29px;line-height:1.45;font-weight:500;margin-bottom:8px}.wy:last-child{margin-bottom:0}
.wy .lb{display:inline-block;background:#0A1B45;color:#FFC928;font-weight:800;font-size:23px;border-radius:8px;padding:1px 10px;margin-right:8px;vertical-align:2px}
.xp{display:block;font-size:22px;font-weight:600;color:#5C6885;margin-top:1px}
.xp i{font-style:normal;color:#0A1B45;font-weight:800}
/* 용어 */
.term{background:#fff;border-radius:22px;border:3px solid #0A1B45;padding:18px 30px 22px;text-align:center}
.term .w{font-size:68px;font-weight:900;letter-spacing:-2px;color:#0A1B45;line-height:1.2}
.term .e{font-size:27px;color:#5C6885;font-weight:500}
.term .d{font-size:33px;font-weight:700;line-height:1.45;margin-top:12px}
"""


THEMES = {
 "A": "",
 # B: 다크 프리미엄 (짙은 남색 + 민트)
 "B": """
body{background:#0A1020;color:#E8EEFB}
.hd{background:linear-gradient(160deg,#0E1830 0%,#13294B 100%)} .hd:after{background:linear-gradient(90deg,#5EEAD4,#3B82F6)}
.brand i,.pg{background:#5EEAD4;color:#06121F} .kick{color:#5EEAD4} .kick .no{background:#5EEAD4;color:#06121F}
h1 em{color:#5EEAD4} b{color:#FF7A7A} mark{background:linear-gradient(transparent 55%,rgba(94,234,212,.45) 55%);color:#fff}
.pn{background:#131C33;border:1.5px solid #26355C;box-shadow:none;border-radius:20px}
.pn>.h{background:transparent;color:var(--c);border-bottom:1.5px solid #26355C;padding:12px 22px 10px} .pn>.h svg{stroke:var(--c)}
.pn>.h small{color:#9FB0D0}
.blue{--c:#6EA8FF}.green{--c:#5EEAD4}.orange{--c:#FFB454}.purple{--c:#B79CFF}.navy{--c:#9FC2FF}.gold{--c:#FFD166}.red{--c:#FF7A7A}
.tile{background:#131C33;border:1.5px solid #26355C} .tile .l{color:#9FB0D0} .tile .v{color:#fff} .tile .s{color:#8898BA}
.tile .v.up{color:#FF7A7A} .tile .v.down{color:#6EA8FF}
.flow .st{background:#1B2747;color:var(--c);border:1.5px solid var(--c)} .flow .ar{color:#5EEAD4}
.it{background:#131C33;border:1.5px solid #26355C} .it .n{background:transparent;border:2px solid var(--c);color:var(--c)} .it .n svg{stroke:var(--c)}
.it .tt{color:#fff} .it .ds{color:#B8C5E0}
th{background:#1B2747;color:#9FC2FF} td{border-bottom:1.5px solid #26355C} td.d{color:#5EEAD4} tr.hot td{background:#2A1F2F} tr.hot td.d{color:#FF7A7A}
.ft,.dis{color:#8898BA} .ft .r{color:#5EEAD4}
""",
 # C: 컬러 매거진 (흰 바탕 + 카드마다 다른 선명한 색)
 "C": """
body{background:#FFFFFF;color:#1B1B1F}
.card{--k:#2457F5} .pg2{--k:#2457F5} .pg3{--k:#0A9B6B} .pg4{--k:#F26A1B} .pg5{--k:#7A45E6} .pg1{--k:#111827}
.hd{background:var(--k);padding:30px 44px 40px;border-radius:0 0 44px 44px} .hd:after{display:none} .hd:before{background:radial-gradient(circle,rgba(255,255,255,.22),rgba(255,255,255,0) 68%)}
.brand i{background:#fff;color:var(--k)} .pg{background:#fff;color:var(--k)} .kick{color:#fff;opacity:.95} .kick .no{background:#fff;color:var(--k)}
h1{font-size:72px} h1 em{color:#FFE14D}
b{color:var(--k)} .pg1 b{color:#E5372B}
mark{background:#FFE14D;padding:0 6px;border-radius:6px}
.pn{border:0;background:#F4F6FB;box-shadow:none;border-radius:26px}
.pn>.h{background:transparent;color:#1B1B1F;padding:16px 26px 0;font-size:31px} .pn>.h svg{stroke:var(--k);width:34px;height:34px}
.pn>.h small{color:#6B7280} .pn>.b{padding:10px 26px 20px}
.pn.gold{background:#FFF6CC} .pn.gold>.h svg{stroke:#B98900}
.blue,.green,.orange,.purple,.navy{--c:var(--k)} .pg1 .blue{--c:#2457F5}.pg1 .green{--c:#0A9B6B}.pg1 .orange{--c:#F26A1B}.pg1 .purple{--c:#7A45E6}
.tile{border:0;background:#F4F6FB;border-radius:26px;padding:18px 10px} .tile:before{display:none}
.tile .v{color:#1B1B1F;font-size:56px} .tile .v.up{color:#E5372B} .tile .v.down{color:#2457F5}
.tile:first-child{background:var(--k)} .tile:first-child .l,.tile:first-child .s{color:rgba(255,255,255,.9)} .tile:first-child .v{color:#fff}
.pg1 .pn.navy{background:transparent} .pg1 .pn.navy>.h{padding:0 6px 10px} .pg1 .pn.navy>.b{padding:0}
.flow .st{background:#fff;color:var(--k);border:3px solid var(--k);border-radius:999px} .flow .ar{color:var(--k)}
.it{border:0;background:#F4F6FB;border-radius:26px} .it .n{border-radius:50%} .it .tt{color:#1B1B1F}
table{background:#F4F6FB} th{background:var(--k)} td{border-bottom:2px solid #fff} td.d{color:var(--k)} tr.hot td{background:#FFF6CC} tr.hot td.d{color:#E5372B}
.pg5 .pn.navy{border-radius:26px;overflow:hidden} .pg5 .pn.navy>.h{padding:14px 26px 12px}
.ft .r{color:var(--k)}
""",
}

COLORS = ["blue", "green", "orange", "purple"]

def head(d, page, kicker, no=None, title=None, sub=None):
    t = title or ["", ""]
    k = f'<div class="kick">{f"<span class=no>{no}</span>" if no else ""}{rich(kicker)}</div>' if kicker else ""
    s = f'<div class="sub">{rich(sub)}</div>' if sub else ""
    return f'''<div class="hd"><div class="top"><div class="brand"><i>e경제</i>매일매일e경제 · {rich(d["date"])}</div><div class="pg">__P__/__T__</div></div>
{k}<h1>{rich(t[0])}<br><em>{rich(t[1])}</em></h1>{s}</div>'''

def tiles(ts, cols=3):
    out = []
    for i, t in enumerate(ts):
        c = {"blue":"#1F5FD1","green":"#0E8F5B","orange":"#E8730C","purple":"#6A3FC4","red":"#D92B2B"}.get(t.get("color", COLORS[i % 4]))
        out.append(f'<div class="tile" style="--c:{c}"><div class="l">{rich(t["label"])}</div><div class="v {t.get("dir","")}">{rich(t["value"])}</div><div class="s">{rich(t.get("sub",""))}</div></div>')
    return f'<div class="tiles t{cols}">{"".join(out)}</div>'

def panel(color, ic, title, body, small=""):
    sm = f"<small>{rich(small)}</small>" if small else ""
    return f'<div class="pn {color}"><div class="h">{icon(ic,30,"#fff")}{rich(title)}{sm}</div><div class="b">{body}</div></div>'

def foot(left, d):
    left = left[4:] if left.startswith("출처: 기준") else left
    return f'<div class="ft"><div>{rich(left)}</div><div class="r">eco.happylife9004.com</div></div>'

def cover(d):
    c = d["cover"]
    items = "".join(
        f'<div class="it {COLORS[i%4]}"><div class="n">{icon(it.get("icon","chart"),34,"#fff")}{i+1}</div><div><div class="tt">{rich(it["title"])}</div><div class="ds">{rich(it["desc"])}</div></div></div>'
        for i, it in enumerate(c["items"]))
    body = f'''{panel("navy","chart","오늘의 핵심 숫자", tiles(c["tiles"],3), c.get("basis",""))}
<div class="lst">{items}</div>'''
    return f'<div class="card">{head(d,1,c.get("kicker","오늘의 경제 3가지"),None,c["title"],c.get("sub"))}<div class="bd">{body}</div>{foot("옆으로 넘겨보세요 →",d)}</div>'

def issue(d, i):
    s = d["issues"][i]
    color = s.get("color", COLORS[i % 4])
    facts = "".join(f"<li>{rich(x)}</li>" for x in s["facts"])
    flow = ""
    if s.get("flow"):
        st = '<div class="ar">›</div>'.join(f'<div class="st">{rich(x)}</div>' for x in s["flow"])
        flow = f'<div class="flow {color}">{st}</div>'
    body = f'''{tiles(s["tiles"],3)}
{panel(color,"doc","사실", f'<ul class="f">{facts}</ul>', s.get("basis",""))}
{flow}
{panel("gold","bulb","왜 중요할까요" if s.get("why") else "해석", (f'<div class="wy"><span class="lb">왜 중요</span>{rich(s["why"])}</div><div class="wy"><span class="lb">내 생활엔</span>{rich(s["life"])}</div>') if s.get("why") else f'<div class="tx">{rich(s["interp"])}</div>')}'''
    return f'<div class="card">{head(d,i+2,s.get("kicker","이슈"),i+1,s["title"])}<div class="bd">{body}</div>{foot("출처: "+s["source"],d)}</div>'

def checklist(d):
    c = d["check"]
    rows = "".join(
        f'<tr class="{"hot" if r.get("hot") else ""}"><td class="d">{rich(r["date"])}</td><td class="e">{"<span class=tag>주목</span>" if r.get("hot") else ""}{rich(r["event"])}</td><td>{rich(r["point"])}</td></tr>'
        for r in c["rows"])
    table = f'<table><tr><th>날짜</th><th>일정</th><th>볼 포인트</th></tr>{rows}</table>'
    keys = "".join(f'<div class="st">#{rich(x)}</div>' for x in c.get("keywords", []))
    body = f'''<div class="pn navy"><div class="h">{icon("calendar",30,"#fff")}이번 주 일정<small>{rich(c.get("basis",""))}</small></div>{table}</div>
{f'<div class="flow navy">{keys}</div>' if keys else ""}
{panel("gold","bulb","오늘의 한 줄 해석", f'<div class="tx">{rich(c["interp"])}</div>')}
<div class="pn green"><div class="h">{icon("check",30,"#fff")}오늘 기억할 것</div><div class="b"><ul class="f">{"".join(f"<li>{rich(x)}</li>" for x in c.get("todo",[]))}</ul></div></div>
<div class="dis">※ 해석은 사실이 아닌 관점이에요. 투자 판단의 책임은 본인에게 있습니다.</div>'''
    return f'<div class="card">{head(d,5,c.get("kicker","개장 전 체크"),None,c["title"])}<div class="bd">{body}</div>{foot("출처: "+c["source"],d)}</div>'

ARW = {"up": "▲", "down": "▼", "flat": "–"}

def market(d):
    c = d["market"]
    ps = []
    for i, g in enumerate(c["groups"]):
        cells = "".join(
            f'<div class="m {x.get("dir","flat")}"><div class="l">{rich(x["label"])}</div><div class="v">{rich(x["value"])}</div><div class="c">{ARW[x.get("dir","flat")]} {rich(x.get("chg",""))}</div></div>'
            for x in g["items"])
        ps.append(panel(g.get("color", COLORS[i % 4]), g.get("icon", "chart"), g["title"], f'<div class="mk">{cells}</div>', g.get("basis", "")).replace('class="b"','class="b" style="padding:12px 16px 14px"'))
    note = panel("gold", "bulb", "한 줄 정리", f'<div class="tx">{rich(c["interp"])}</div>') if c.get("interp") else ""
    return f'<div class="card">{head(d,0,c.get("kicker","시장 한눈에"),None,c["title"])}<div class="bd">{"".join(ps)}{note}</div>{foot("출처: "+c["source"],d)}</div>'

def etf(d):
    c = d["etf"]
    rows = "".join(
        f'<tr class="{"hot" if r.get("hot") else ""}"><td class="d" style="color:#0A1B45">{rich(r["asset"])}</td><td>{rich(r["fund"])}</td><td style="text-align:right;font-weight:900;color:{"#D92B2B" if r.get("dir")=="up" else "#1F5FD1"};white-space:nowrap">{rich(r["flow"])}</td></tr>'
        for r in c["rows"])
    table = f'<table><tr><th>코인</th><th>상품(운용사)</th><th>순유출입</th></tr>{rows}</table>'
    body = f"""{tiles(c["tiles"],3)}
<div class="pn orange"><div class="h">{icon("coin",30,"#fff")}{rich(c.get("table_title","현물 ETF 자금 흐름"))}<small>{rich(c.get("basis",""))}</small></div>{table}</div>
{panel("gold","bulb","읽는 법", f'<div class="tx">{rich(c["interp"])}</div>')}"""
    return f'<div class="card">{head(d,0,c.get("kicker","크립토 자금 흐름"),None,c["title"])}<div class="bd">{body}</div>{foot("출처: "+c["source"],d)}</div>'

def world(d):
    c = d["world"]
    ps = "".join(
        panel(g.get("color", COLORS[i % 4]), g.get("icon", "globe"), g["title"],
              '<div class="nw">' + "".join(f"<div>{rich(x)}</div>" for x in g["items"]) + "</div>")
        for i, g in enumerate(c["groups"]))
    return f'<div class="card">{head(d,0,c.get("kicker","세계 한 바퀴"),None,c["title"])}<div class="bd">{ps}</div>{foot("출처: "+c["source"],d)}</div>'

def xp(r):
    parts = []
    if r.get("exp"): parts.append(f'예상 <i>{rich(r["exp"])}</i>')
    if r.get("prev"): parts.append(f'직전 <i>{rich(r["prev"])}</i>')
    return f'<span class="xp">{" · ".join(parts)}</span>' if parts else ""

def calendar(d):
    c = d["calendar"]
    ps = []
    for g in c["days"]:
        rows = "".join(
            f'<div class="r {"hot" if r.get("star",1)>=3 else ""}"><div class="tm">{rich(r["time"])}</div><div class="co {r.get("kind","")}">{rich(r["tag"])}</div><div class="ev">{rich(r["event"])}{xp(r)}</div><div class="st">{"★"*r.get("star",1)}</div></div>'
            for r in g["rows"])
        ps.append(f'<div class="pn navy"><div class="h sm">{icon("calendar",26,"#fff")}{rich(g["date"])}<small>{rich(g.get("note",""))}</small></div><div class="cal">{rows}</div></div>')
    legend = '<div class="dis">★★★ 중요 · ★★ 보통 · ★ 참고 &nbsp;|&nbsp; 시간은 한국 시간 기준</div>'
    return f'<div class="card">{head(d,0,c.get("kicker","이번 주 캘린더"),None,c["title"])}<div class="bd">{"".join(ps)}{legend}</div>{foot("출처: "+c["source"],d)}</div>'

def term(d):
    c = d["term"]
    body = f"""<div class="term"><div class="e">{rich(c.get("en",""))}</div><div class="w">{rich(c["word"])}</div><div class="d">{rich(c["define"])}</div></div>
{panel("blue","bulb","쉽게 말하면", f'<div class="tx">{rich(c["easy"])}</div>')}
{panel("green","doc","오늘 뉴스에서는", f'<div class="tx">{rich(c["today"])}</div>')}
{panel("navy","doc","용어 사전에서 더 보기", f'<div class="tx">{rich(c["dict"])}</div>') if c.get("dict") else ""}
{panel("purple","check","같이 알아두면 좋은 말", '<ul class="f">' + "".join(f"<li>{rich(x)}</li>" for x in c["related"]) + "</ul>") if c.get("related") else ""}"""
    return f'<div class="card">{head(d,0,c.get("kicker","오늘의 경제 용어"),None,c["title"])}<div class="bd">{body}</div>{foot(c.get("foot","뉴스에 자주 나오는 말을 하루 하나씩 풀어 드려요"),d)}</div>'

def pages(d):
    out = [cover(d)]
    if d.get("market"): out.append(market(d))
    out += [issue(d, i) for i in range(len(d["issues"]))]
    for key, fn in (("etf", etf), ("world", world), ("calendar", calendar), ("term", term)):
        if d.get(key): out.append(fn(d))
    out.append(checklist(d))
    return out

def main():
    theme = "A"
    if "--theme" in sys.argv:
        i = sys.argv.index("--theme"); theme = sys.argv[i+1]; del sys.argv[i:i+2]
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    problems = []
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
        pg = b.new_page(viewport={"width": W, "height": H})
        allp = pages(data)
        for n, body in enumerate(allp, 1):
            body = body.replace('__P__', str(n)).replace('__T__', str(len(allp)))
            pg.set_content(f"<!doctype html><meta charset=utf-8><style>{CSS}{THEMES[theme]}</style>" + body.replace('<div class="card">', f'<div class="card pg{n}">', 1))
            pg.wait_for_timeout(150)
            # 넘침 검사: 본문이 푸터를 밀어내거나 글자가 잘리면 알린다
            over = pg.evaluate("""()=>{const c=document.querySelector('.card');const r=[];
              const tot=document.querySelector('.hd').offsetHeight+document.querySelector('.bd').scrollHeight+document.querySelector('.ft').offsetHeight; if(tot>1350) r.push('세로 넘침 '+(tot-1350)+'px (문장을 줄이세요)');
              document.querySelectorAll('.tile .v,.it .tt,h1').forEach(e=>{if(e.scrollWidth>e.clientWidth+1) r.push('가로 넘침: '+e.textContent.slice(0,14))});
              const ft=document.querySelector('.ft').getBoundingClientRect(); if(ft.bottom>1351) r.push('푸터 밀림 '+Math.round(ft.bottom-1350)+'px');
              const bd=document.querySelector('.bd'); const last=bd.lastElementChild.getBoundingClientRect(); const gap=Math.round(ft.top-last.bottom);
              if(gap>60) r.push('아래 빈 공간 '+gap+'px (내용을 더 채우세요)');
              return r}""")
            pg.screenshot(path=str(out / f"card-{n}.png"), clip={"x": 0, "y": 0, "width": W, "height": H})
            for o in over:
                problems.append(f"card-{n}: {o}")
        b.close()
    print("\n".join(problems) if problems else f"OK: {len(allp)}장 모두 넘침 없음")
    sys.exit(1 if any("넘침" in x or "밀림" in x for x in problems) else 0)

if __name__ == "__main__":
    main()
