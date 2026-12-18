#!/usr/bin/env python3
"""당근함 페이지 생성: python3 build_page.py <영상폴더> <출력폴더> [날짜표시]
폴더의 NNN_*.mp4 / NNN_cover.jpg / NNN_caption.txt 를 읽어 index.html + d/NNN.{jpg,mp4} 생성."""
import sys, re, glob, os, shutil, html, json
src, out = sys.argv[1], sys.argv[2]
label = sys.argv[3] if len(sys.argv) > 3 else ""
os.makedirs(out + "/d", exist_ok=True)
items = []
for cap in sorted(glob.glob(src + "/*_caption.txt")):
    n = os.path.basename(cap).split("_")[0]
    mp4 = glob.glob(f"{src}/{n}_*.mp4"); cov = f"{src}/{n}_cover.jpg"
    if not mp4 or not os.path.exists(cov): continue
    txt = open(cap, encoding="utf-8").read().strip()
    m = re.match(r"\[제목\]\s*(.+)", txt)
    title = m.group(1).strip() if m else txt.splitlines()[0]
    body = txt[m.end():].strip() if m else txt
    shutil.copy(cov, f"{out}/d/{n}.jpg"); shutil.copy(mp4[0], f"{out}/d/{n}.mp4")
    items.append((n, title, body))
cards = ""
for n, title, body in items:
    cards += f'''<article class="card">
<h2><span class="no">{n}</span>{html.escape(title)}</h2>
<p class="hint">사진을 꾹 눌러 저장하세요</p>
<img class="cover" src="d/{n}.jpg" alt="{html.escape(title)} 썸네일" loading="lazy">
<p class="hint">영상은 꾹 눌러 저장하거나, 안 되면 아래 버튼으로 열어서 저장</p>
<video src="d/{n}.mp4" poster="d/{n}.jpg" controls playsinline preload="none"></video>
<div class="row"><a class="btn ghost" href="d/{n}.mp4" target="_blank" rel="noopener">영상 따로 열기</a><button class="btn" data-t="t{n}">당근 글 복사</button></div>
<pre id="t{n}">{html.escape(title + chr(10) + chr(10) + body)}</pre>
</article>
'''
page = f'''<title>춘천시민 당근함</title>
<style>
:root{{--bg:#fbf7f2;--card:#fff;--fg:#2b2118;--mute:#8a7a6c;--accent:#ff6f0f;--line:#eadfd3;--pre:#f6efe7}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#17120e;--card:#221b15;--fg:#f3ebe3;--mute:#a39385;--accent:#ff8a3d;--line:#382d23;--pre:#2a2119;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#17120e;--card:#221b15;--fg:#f3ebe3;--mute:#a39385;--accent:#ff8a3d;--line:#382d23;--pre:#2a2119;color-scheme:dark}}
*{{box-sizing:border-box}}
body{{background:var(--bg);color:var(--fg);font-family:system-ui,-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;padding-block:20px 48px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));line-height:1.55;font-size:15px}}
main{{max-width:520px;margin:0 auto;display:grid;gap:18px}}
header h1{{font-size:22px;margin:0 0 2px}}header p{{margin:0;color:var(--mute);font-size:13px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px;display:grid;gap:10px;min-width:0}}
h2{{font-size:16px;margin:0;line-height:1.4;text-wrap:balance}}
.no{{display:inline-block;background:var(--accent);color:#fff;border-radius:999px;font-size:12px;padding:1px 9px;margin-right:8px;vertical-align:1px}}
.hint{{margin:0;color:var(--mute);font-size:12px}}
.cover,video{{width:100%;border-radius:12px;display:block;background:#000;max-height:70vh;object-fit:contain}}
.row{{display:flex;gap:8px;flex-wrap:wrap}}
.btn{{flex:1;min-width:120px;text-align:center;padding:11px 12px;border-radius:10px;border:0;background:var(--accent);color:#fff;font:inherit;font-weight:600;text-decoration:none;cursor:pointer}}
.btn.ghost{{background:transparent;color:var(--accent);border:1.5px solid var(--accent)}}
pre{{margin:0;white-space:pre-wrap;word-break:break-word;background:var(--pre);border-radius:10px;padding:12px;font:13.5px/1.6 inherit;font-family:inherit;min-width:0}}
</style>
<main>
<header><h1>춘천시민 당근함</h1><p>{html.escape(label)} · 사진·영상은 꾹 눌러 저장, 글은 복사 버튼</p></header>
{cards}</main>
<script>
document.querySelectorAll('button[data-t]').forEach(function(b){{b.addEventListener('click',function(){{
 var el=document.getElementById(b.dataset.t),t=el.innerText;
 function fb(){{var r=document.createRange();r.selectNodeContents(el);var s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent='선택됨 · 길게 눌러 복사';}}
 try{{navigator.clipboard.writeText(t).then(function(){{b.textContent='복사됨 ✓';setTimeout(function(){{b.textContent='당근 글 복사'}},1800)}},fb)}}catch(e){{fb()}}
}})}});
</script>
'''
if os.environ.get("STANDALONE") == "1":
    i = page.index("<main>")
    page = ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="robots" content="noindex,nofollow">'
            + page[:i] + '</head><body>' + page[i:] + '</body></html>')
    page = page.replace('preload="none"', 'preload="metadata"').replace(' loading="lazy"', '')
open(out + "/index.html", "w", encoding="utf-8").write(page)
print(json.dumps({"count": len(items), "files": sorted(os.listdir(out + "/d"))}, ensure_ascii=False))
