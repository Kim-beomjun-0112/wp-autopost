"""알쓸생활 글 조립 도우미 — 요약상자·표·버튼·Q&A·출처 상자를 같은 모양으로 만든다.
주제(category)별 색은 사이트 CSS(theme.css)와 같은 값. 소제목(h3)·형광펜·들여쓰기는 사이트 CSS가 처리하니 인라인 스타일을 넣지 않는다.

    from lifekit import Kit
    k = Kit("saving")            # admin / saving / welfare / season
    html = k.summary([...]) + ... ; k.save(path, title=..., slug=..., keyword=..., description=..., body=html)
"""
import re
from pathlib import Path

PALETTE = {  # bg(연한 바탕) / mid(선·점) / ink(진한 글자) / btn(버튼 바탕)
    "admin":   ("#fdeee8", "#f0997b", "#8a3415", "#c4572c"),
    "saving":  ("#e3f6ef", "#5dcaa5", "#0a5b47", "#16866a"),
    "welfare": ("#efeefe", "#afa9ec", "#3f3792", "#5a50b8"),
    "season":  ("#fbf0dc", "#efb04f", "#6f4307", "#a9690c"),
}
CELL = 'style="border:1px solid #e8e6e1; padding:10px;"'


class Kit:
    def __init__(self, category):
        self.cat = category
        self.bg, self.mid, self.ink, self.btn = PALETTE[category]

    def hl(self, s):
        return f'<strong class="hl">{s}</strong>'

    def card(self, line):
        """소제목(<h3>) 바로 다음 줄에 둔다. 그 구간의 '핵심 한 줄' 그림에 들어갈 문장(40자 안팎, 그 자체로 뜻이 통하게)."""
        return f"<!-- 카드: {line} -->\n"

    def ad(self, where):  # 실제 광고는 WPCode가 넣는다. 위치 표시 주석만.
        return f"\n<!-- 광고 위치 (본문 {where}) -->\n"

    def summary(self, items, title="한눈에 보는 핵심"):
        lis = "".join(f"<li>{i}</li>\n" for i in items)
        return (f'<div style="background:{self.bg}; border-radius:16px; padding:20px; margin:25px 0;">\n'
                f'<p style="margin:0 0 10px; font-size:18px; font-weight:bold; color:{self.ink};">{title}</p>\n'
                f'<ul style="margin:0; padding-left:20px; line-height:1.9;">\n{lis}</ul>\n</div>\n')

    def table(self, head, rows):
        s = ('<table style="width:100%; border-collapse:collapse; margin:15px 0; text-align:center;">\n<thead>\n<tr>'
             + "".join(f"<th {CELL}>{h}</th>" for h in head) + "</tr>\n</thead>\n<tbody>\n")
        for r in rows:
            s += "<tr>" + "".join(f"<td {CELL}>{c}</td>" for c in r) + "</tr>\n"
        return s + "</tbody>\n</table>\n"

    def buttons(self, links, title="함께 보면 좋은 사이트"):
        """links: [(url, 문구), ...] 3개. 누를 때만 이동(자동 이동 금지)."""
        st = (f'style="display:inline-block; padding:12px 18px; background:{self.btn}; color:#ffffff; '
              'text-decoration:none; border-radius:999px; font-weight:bold; font-size:15px;"')
        a = "".join(f'<a href="{u}" target="_blank" rel="noopener" {st}>{t} →</a>\n' for u, t in links)
        return (f'<div style="margin:30px 0; padding:20px; border:2px dashed {self.mid}; border-radius:16px;">\n'
                f'<p style="margin:0 0 12px; font-weight:bold; color:{self.ink};">{title}</p>\n'
                f'<div style="display:flex; flex-wrap:wrap; gap:10px;">\n{a}</div>\n</div>\n')

    def related(self, links):
        return "".join(f'<p>▶ [함께 보면 좋은 글] <a href="{u}">{t}</a></p>\n' for u, t in links)

    def faq(self, qas):
        body = ""
        for i, (q, a) in enumerate(qas, 1):
            gap = 0 if i == len(qas) else 15
            body += (f'<p style="margin:0 0 4px;"><strong>Q{i}. {q}</strong></p>\n'
                     f'<p style="margin:0 0 {gap}px;">A{i}. {a}</p>\n')
        return ('<div style="background:#fbfaf7; border:1px solid #e8e6e1; border-radius:16px; padding:20px; margin:30px 0;">\n'
                f'<p style="margin:0 0 15px; font-size:18px; font-weight:bold; color:{self.ink};">자주 묻는 질문</p>\n{body}</div>\n')

    def sources(self, items, note):
        """items: [(설명, url, 링크문구), ...] — 실제로 열어서 확인한 URL만."""
        lines = "".join(f'· {d}: <a href="{u}" target="_blank" rel="noopener">{t}</a><br>\n' for d, u, t in items)
        return ('<div style="background:#f4f3ef; border-radius:12px; padding:15px; margin:25px 0; font-size:14px; line-height:1.7;">\n'
                f"<strong>출처 및 안내</strong><br>\n{lines}· {note}\n</div>\n")

    def save(self, path, *, title, slug, keyword, description, body):
        txt = re.sub(r"<!--.*?-->", "", body, flags=re.S)
        txt = re.sub(r"<[^>]+>", "", txt)
        n = len(re.sub(r"\s", "", txt)); k = txt.count(keyword)
        dens = k * len(keyword.replace(" ", "")) / max(n, 1) * 100
        print(f"{Path(path).name}: 글자 {n} · 키워드 {k}회 · 밀도 {dens:.2f}% · 제목 {len(title)}자 · 설명 {len(description)}자"
              f" · 형광펜 {body.count('class=\"hl\"')} · h3 {body.count('<h3')} · 카드문장 {body.count('<!-- 카드:')} · 표 {body.count('<table')}")
        front = (f"---\ntitle: {title}\nslug: {slug}\nkeyword: {keyword}\n"
                 f"description: {description}\ncategory: {self.cat}\n---\n")
        Path(path).write_text(front + body, encoding="utf-8")
