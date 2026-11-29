#!/usr/bin/env python3
"""eco/published 의 '오늘의 경제 용어' 섹션을 모아 경제 용어 사전 페이지를 만든다.

  python3 eco/tools/build_dictionary.py
    → eco/dictionary/terms.json (용어 목록·처음 나온 날·관련 글)
    → eco/dictionary/page.html  (워드프레스 페이지 본문)
여러 번 실행해도 같은 결과가 나온다(published 글이 바뀌면 그만큼만 바뀐다).
"""
import csv, html, json, re
from pathlib import Path

ECO = Path(__file__).resolve().parents[1]
ROOT = ECO.parent
SITE = "https://eco.happylife9004.com"

def strip(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()

def first_sentences(t, n=2):
    parts = re.split(r"(?<=[.?!])\s+", t)
    return " ".join(parts[:n]).strip()

def norm(t):
    return re.sub(r"[\s()·]", "", t).lower()

terms = {}
for f in sorted((ECO / "published").glob("*.html")):
    date = f.stem
    s = f.read_text(encoding="utf-8")
    m = re.search(r'<h2 id="term">[^<:]*:\s*([^<]+)</h2>(.*?)(?=<h2|\Z)', s, re.S)
    if not m:
        continue
    word = strip(m.group(1))
    paras = [strip(p) for p in re.findall(r"<p(?: [^>]*)?>(.*?)</p>", m.group(2), re.S)]
    paras = [p for p in paras if p and not p.startswith("더 자세한 풀이")]
    define = first_sentences(paras[0]) if paras else ""
    res = ECO / "result" / f"{date}.json"
    link = json.loads(res.read_text(encoding="utf-8")).get("link") if res.exists() else None
    key = norm(word)
    if key not in terms:
        terms[key] = {"word": word, "define": define, "dates": [], "links": []}
    t = terms[key]
    t["dates"].append(date)
    if link:
        t["links"].append({"date": date, "url": link})

# 다른 사이트의 자세한 풀이 글 (공개된 것만)
more = []
log = ROOT / "log.csv"
if log.exists():
    for r in csv.DictReader(open(log, encoding="utf-8")):
        if r.get("category") == "economy" and r.get("status") == "publish" and r.get("link", "").startswith("http"):
            more.append((r["title"], r["link"]))
for t in terms.values():
    base = re.sub(r"\(.*?\)", "", t["word"]).strip()
    t["more"] = [{"title": ti, "url": u} for ti, u in more if base and base in ti][:1]

items = sorted(terms.values(), key=lambda t: (0 if re.match(r"[A-Za-z]", t["word"]) else 1, t["word"].lower()))
(ECO / "dictionary").mkdir(exist_ok=True)
(ECO / "dictionary" / "terms.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")

def md(d):
    y, m, dd = d.split("-")
    return f"{int(m)}월 {int(dd)}일"

rows = []
for t in items:
    news = " · ".join(f'<a href="{l["url"]}">{md(l["date"])} 뉴스</a>' for l in t["links"])
    extra = "".join(f' · 더 자세한 풀이: <a href="{x["url"]}">{html.escape(x["title"])}</a>' for x in t["more"])
    rows.append(f'''<div class="eco-term" id="t-{abs(hash(t["word"]))%100000}">
<h3>{html.escape(t["word"])}</h3>
<p>{html.escape(t["define"])}</p>
<p class="eco-links">이 용어가 나온 날: {news}{extra}</p>
</div>''')

eng = [t["word"] for t in items if re.match(r"[A-Za-z]", t["word"])]
kor = [t["word"] for t in items if not re.match(r"[A-Za-z]", t["word"])]
page = f'''<p>매일매일e경제의 <strong>경제 용어 사전</strong>이에요. 아침 경제 뉴스 카드에 나온 용어를 한곳에 모아, 뜻을 쉬운 말로 정리했어요. 용어마다 그 말이 나온 날의 뉴스로 바로 갈 수 있어요. 새 용어는 매주 일요일에 추가돼요.</p>
<div class="eco-summary" style="background:#FFF8D6;border:3px solid #F5B800;border-radius:14px;padding:18px 20px;margin:24px 0;">
<p style="margin:0 0 6px;font-weight:800;font-size:1.1em;color:#B26A00;">📚 지금까지 모은 용어 {len(items)}개</p>
<p style="margin:0;line-height:1.8;">{" · ".join(html.escape(w) for w in eng + kor)}</p>
</div>
<h2>영문 약어 경제 용어</h2>
{chr(10).join(r for r, t in zip(rows, items) if re.match(r"[A-Za-z]", t["word"]))}
<h2>한글 경제 용어 (가나다순)</h2>
{chr(10).join(r for r, t in zip(rows, items) if not re.match(r"[A-Za-z]", t["word"]))}
<p class="eco-notice">※ 뜻풀이는 뉴스 이해를 돕기 위한 쉬운 설명이에요. 투자 판단의 근거로 쓰지 마세요.</p>
<p>매일 아침 경제 뉴스는 <a href="/category/today-economy/">오늘의 경제</a>에서 볼 수 있어요.</p>
'''
(ECO / "dictionary" / "page.html").write_text(page, encoding="utf-8")
print(f"용어 {len(items)}개 (중복 날짜 포함 {sum(len(t['dates']) for t in items)}회)")
for t in items:
    print(" -", t["word"], t["dates"], "| 풀이링크:", len(t["more"]))
