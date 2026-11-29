"""매일매일e축제 글 한 편에서 카드뉴스·게시글에 쓸 정보를 뽑는다.

입력: festival/published/*.html (frontmatter + 본문)  → 일정·장소·요금·볼거리
      사이트 공개 REST(/wp-json/wp/v2/posts?slug=…)   → 글 주소, 본문 사진(한국관광공사 / 참고 사진 / 없음)
출력: dict (cards.py / sns_post.py 가 그대로 씀)
"""
import datetime as dt
import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FEST = HERE.parent
SITE = "https://festival.happylife9004.com"
KST = dt.timezone(dt.timedelta(hours=9))
WD = "월화수목금토일"


# ---------- 글 읽기 ----------
def read_post(path):
    t = Path(path).read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?(.*)$", t, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2)


def find_source(slug, file=None):
    if file:
        for folder in ("published", "queue"):
            if (FEST / folder / file).exists():
                return FEST / folder / file
    for folder in ("published", "queue"):
        for p in (FEST / folder).glob(f"*-{slug}.html"):
            return p
    # 발행 때 주소(slug)가 바뀐 글: 파일 이름이 주소의 일부이거나 그 반대인 것
    for folder in ("published", "queue"):
        for p in sorted((FEST / folder).glob("*-festival-*.html")):
            fs = re.sub(r"^\d+-festival-", "", p.stem)
            if fs in slug or slug in fs:
                return p
    return None


def text(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def shorten(s, n):
    s = text(s)
    if len(s) <= n:
        return s
    cut = s[:n]
    if " " in cut[n // 2:]:
        cut = cut.rsplit(" ", 1)[0]
    cut = cut.rstrip(" ,·.")
    # 문장 중간에서 잘렸으면 끝에 남은 조사(…가, …을)는 뗀다
    cut = re.sub(r"(?<=[가-힣])(이|가|을|를|은|는|의|도|와|과|에|로|에서|까지)$", "", cut)
    return cut + "…"


# ---------- 본문 조각 ----------
def summary_items(body):
    m = re.search(r'<div class="summary">(.*?)</div>', body, re.S)
    out = []
    if not m:
        return out
    for li in re.findall(r"<li>(.*?)</li>", m.group(1), re.S):
        lm = re.match(r"\s*<strong>(.*?)</strong>\s*[:：]?\s*(.*)$", li, re.S)
        if lm:
            out.append((text(lm.group(1)), text(lm.group(2))))
        else:
            out.append(("", text(li)))
    return out


def table_rows(body):
    out = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S):
        tds = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        if len(tds) >= 2:
            out.setdefault(text(tds[0]), text(tds[1]))
    return out


SKIP_HEAD = r"기본 정보|가는 법|주차|교통|어떤 곳|마무리|정리|FAQ|자주 묻는|꿀팁|준비물|날씨|숙소|주의|좌석|예매|티켓|요금|입장료|가격"


def program_points(body, any_section=False):
    """'프로그램·볼거리' 소제목 아래 첫 목록에서 (이름, 설명) 3개. any_section=True 면 아무 소제목이나."""
    secs = re.split(r"<h2>", body)
    pts = []
    for sec in secs[1:]:
        head = text(sec.split("</h2>")[0])
        if re.search(SKIP_HEAD, head):
            continue
        if not any_section and not re.search(r"볼거리|프로그램|즐길|체험|하이라이트|라인업|먹거리|행사|공연", head):
            continue
        m = re.search(r"<ul>(.*?)</ul>", sec, re.S)
        if not m:
            continue
        for li in re.findall(r"<li>(.*?)</li>", m.group(1), re.S):
            lm = re.match(r"\s*<strong>(.*?)</strong>\s*[:：]?\s*(.*)$", li, re.S)
            if lm:
                name, desc = text(lm.group(1)), text(lm.group(2))
            else:
                t = text(li)
                name, desc = (t.split(":", 1) + [""])[:2] if ":" in t else (shorten(t, 14), "")
            name = re.sub(r"\(.*?\)", "", name).strip()
            name = re.sub(r"^\d+\s*[.)]\s*", "", name)
            name = re.sub(r"^20\d\d\s*", "", name).strip()
            if name and name not in [p[0] for p in pts]:
                pts.append((shorten(name, 16), first_sentence(desc)))
        if len(pts) >= 3:
            break
    return pts[:3]


def tail_words(s, n):
    """'광안대교를 배경으로 한 대형 불꽃 연출' → 뒤에서부터 n자 안에 드는 낱말만: '대형 불꽃 연출'."""
    s = text(s)
    if len(s) <= n:
        return s
    words = s.split()
    out = []
    for w in reversed(words):
        if len(" ".join([w] + out)) > n:
            break
        out.insert(0, w)
    while len(out) > 1 and out[0] in ("한", "및", "등", "그", "이", "또", "같은", "다양한"):
        out.pop(0)
    return " ".join(out) if out else s[:n]


def first_sentence(s, n=40):
    s = text(s)
    s = re.split(r"(?<=[요다죠])[.!]\s", s + " ")[0].strip()
    s = re.sub(r"(라고|고)\s*(알려졌|안내돼|소개돼|해요|합니다).*$", "", s).strip(" ,.")
    return shorten(s, n)


# ---------- 요금 ----------
def fee_of(summary, table, body):
    cands = []
    for k, v in summary:
        if re.search(r"요금|입장|관람|참가|티켓|가격", k):
            cands.append(v)
    for k, v in table.items():
        if re.search(r"요금|입장|관람|참가|티켓|가격|유료|좌석|예매", k):
            cands.append(v)
    for k, v in summary:
        if k in ("특징", "내용"):
            cands.append(v)
    joined = " ".join(cands)
    if re.search(r"일부\s*유료|유료\s*(좌석|석|존|구역|프로그램|체험)|무료.*유료|유료.*무료", joined):
        m = re.search(r"일부\s*유료\s*\((.*?)\)", joined) or re.search(r"([^,.(]*유료[^,.)]*)", joined)
        return "일부 유료", shorten(m.group(1).strip() if m else joined, 22)
    if re.search(r"무료", joined):
        return "무료", "입장 무료"
    if re.search(r"\d[\d,]*\s*원|유료|예매|티켓", joined):
        m = re.search(r"\d[\d,]*\s*원", joined)
        return "유료", (m.group(0) + "부터" if m else "예매 필요")
    if re.search(r"입장\s*무료|무료\s*(관람|입장|행사|축제)", text(body)):
        return "무료", "입장 무료"
    return "요금 확인", "공식 안내 확인"


# ---------- 시간 ----------
def time_of(summary, table):
    for src in [dict(summary), table]:
        for k, v in src.items():
            if re.search(r"기간|시간|일시|회차", k):
                m = re.search(r"(\d{1,2})[:시]\s*(\d{2})?", v)
                if m:
                    return int(m.group(1)), v
    return None, ""


def evening_hint(body):
    """표에 시각이 없을 때 본문에서 '저녁 7시'·'오후 7시' 같은 표현을 찾는다."""
    t = text(body)
    m = re.search(r"(?:저녁|오후|밤)\s*(\d{1,2})\s*시", t)
    if m:
        h = int(m.group(1))
        return h + 12 if h < 12 else h
    m = re.search(r"(?:시작|개막|점화|불꽃쇼|공연)[^.]{0,20}?(\d{2}):(\d{2})", t) or re.search(r"(\d{2}):(\d{2})[^.]{0,12}(?:시작|개막|점화)", t)
    if m:
        return int(m.group(1))
    return None


# ---------- 사이트 ----------
def fetch_live(slug):
    """공개 REST 로 글 주소·본문 사진을 읽는다. 실패하면 None."""
    u = f"{SITE}/wp-json/wp/v2/posts?slug={urllib.parse.quote(slug)}&_fields=id,link,content,status"
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (efestival-sns)"})
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.load(r)
    except Exception as e:  # noqa: BLE001
        print("  (사이트 조회 실패)", str(e)[:100])
        return None
    if not d:
        return None
    p = d[0]
    c = p["content"]["rendered"]
    m = re.search(r'class="ef-photo"[^>]*>\s*<img[^>]*src="([^"]+)"[^>]*>.*?<figcaption[^>]*>(.*?)</figcaption>', c, re.S)
    photo = None
    if m:
        credit = text(m.group(2))
        kind = "kto" if "한국관광공사" in credit else "stock"
        photo = dict(src=html.unescape(m.group(1)), credit=credit, kind=kind)
    return dict(link=p["link"], photo=photo, wp_id=p["id"], status=p.get("status"))


# ---------- 날짜 ----------
def dday(start, end, today):
    if today < start:
        n = (start - today).days
        return f"D-{n}", "개최까지\n남은 날"
    if today <= end:
        if start == end or today == start:
            return "D-DAY", "오늘\n열려요"
        return "진행 중", f"{end.month}월 {end.day}일까지"
    return "종료", "축제가\n끝났어요"


def date_label(start, end, hour):
    """표지 큰 날짜 옆 글귀. 하루짜리: '토 저녁' / 여러 날: '토~일 · 2일간'."""
    if start == end:
        if hour is not None and hour >= 17:
            return f"{WD[start.weekday()]} 저녁"
        if hour is not None and hour < 12:
            return f"{WD[start.weekday()]} 오전부터"
        return f"{WD[start.weekday()]} 하루"
    days = (end - start).days + 1
    if days <= 7:
        return f"{WD[start.weekday()]}~{WD[end.weekday()]} · {days}일간"
    return f"~{end.month}.{end.day:02d} · {days}일간"


def period_compact(start, end, period_text):
    """안내 카드 '기간' 줄: '11월 7일(토)~8일(일) · 2일간 · 10:00~17:00'."""
    a = f"{start.month}월 {start.day}일({WD[start.weekday()]})"
    if end == start:
        s = a
    else:
        b = f"{end.day}일({WD[end.weekday()]})" if end.month == start.month else f"{end.month}월 {end.day}일({WD[end.weekday()]})"
        s = f"{a}~{b} · {(end - start).days + 1}일간"
    m = re.search(r"(\d{1,2}:\d{2})\s*[~–-]\s*(\d{1,2}:\d{2})", period_text or "")
    if m:
        s += f"\n{m.group(1)}~{m.group(2)}"
    elif re.search(r"\d{1,2}:\d{2}", period_text or ""):
        s += "\n" + re.search(r"\d{1,2}:\d{2}", period_text).group(0) + "부터"
    return s


METRO = ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "제주")


def region_tag(place):
    """해시태그·정보판에 쓸 지역 이름. '전남 화순' → 화순, '부산 수영구' → 부산, '서울 강남' → 서울."""
    parts = place.split()
    if parts and parts[0] in METRO:
        return parts[0]
    city = parts[-1] if parts else ""
    city = re.sub(r"(특별시|광역시|특별자치시|특별자치도|시|군|구)$", "", city) if len(city) > 2 else city
    return city


# ---------- 모아서 ----------
def extract(slug, today=None, live=None, file=None):
    today = today or dt.datetime.now(KST).date()
    src = find_source(slug, file)
    if not src:
        raise FileNotFoundError(f"festival/published 에 {slug} 글이 없어요")
    meta, body = read_post(src)
    summary = summary_items(body)
    table = table_rows(body)
    start = dt.date.fromisoformat(meta["date_start"])
    end = dt.date.fromisoformat(meta.get("date_end") or meta["date_start"])
    hour, period_text = time_of(summary, table)
    if hour is None:
        hour = evening_hint(body)
    if hour is None and re.search(r"불꽃|야경|빛\s*축제|등불|유등|야간|드론", meta["keyword"] + meta["title"]):
        hour = 19   # 밤에 하는 축제인데 시각이 안 적혀 있으면 '저녁'으로 둔다
    fee, fee_sub = fee_of(summary, table, body)
    sm = dict(summary)
    # 포인트 3개: 본문 '프로그램·볼거리' 목록에서 이름이 제대로 된 것(4자 이상)만 쓰고,
    # 모자라면 요약 상자의 '내용'·'볼거리'·'특징'을 쉼표·가운뎃점으로 쪼개 채운다
    prog = [p for p in program_points(body) if len(p[0]) >= 4] or [p for p in program_points(body, True) if len(p[0]) >= 4]
    pts = prog[:3]
    if len(pts) < 3:
        # 요약 상자(내용·볼거리·특징)의 항목을 앞에 두고, 본문 목록의 설명 있는 항목으로 뒤를 채운다
        def overlaps(name, names):
            words = [w for w in re.split(r"[\s·,]+", name) if len(w) >= 2]
            return any(w in n for w in words for n in names) or any(n[:4] in name for n in names)
        pts = []
        for k in ("내용", "볼거리", "특징"):
            raw = sm.get(k, "")
            pieces = re.split(r"\s*,\s*(?![^()]*\))", raw) if "," in raw else re.split(r"\s+·\s+", raw)
            for piece in pieces:
                piece = re.sub(r"\(.*?\)", "", piece).strip(" .")
                if len(piece) >= 2 and not overlaps(piece, [p[0] for p in pts]):
                    name = tail_words(piece, 14)
                    desc = next((d for n, d in prog if name in n or n in name), "" if name == piece else piece)
                    pts.append((name, desc))
                if len(pts) >= 3:
                    break
            if len(pts) >= 3:
                break
        for p in prog:
            if len(pts) >= 3:
                break
            if not overlaps(p[0], [q[0] for q in pts]):
                pts.append(p)
    if len(pts) < 3:   # 마지막 수단: 소제목을 볼거리로 쓴다
        for h in re.findall(r"<h2>(.*?)</h2>", body, re.S):
            h = text(h)
            h = re.sub(r"^" + re.escape(meta["keyword"]) + r"\s*", "", h).strip()
            h = re.sub(r"\s*\(.*?\)\s*", " ", h).strip()
            h = re.sub(r"^\d+\s*[.)]\s*", "", h)
            h = re.sub(r"^(20\d\d\s*)?" + re.escape(meta["keyword"]) + r"\s*(20\d\d)?\s*", "", h).strip(" ,:")
            if h and not re.search(r"기본 정보|일정|가는 법|주차|교통|어떤 곳|마무리|정리|FAQ|자주 묻는|날씨|숙소|문의", h) and len(pts) < 3 and all(h[:4] not in q[0] for q in pts):
                pts.append((shorten(h, 16), ""))
    pts = pts[:3]
    hl_big = tail_words(re.sub(r"\(.*?\)", "", pts[0][0]).split(",")[0].rstrip("…"), 7) if pts else meta["keyword"][:7]
    hl_sub = " · ".join(p[0] for p in pts[1:3]) or sm.get("특징", "")
    # 안내 카드 4줄: 요약 상자 그대로(기간·장소·내용·특징), 없으면 표에서
    info = []
    for k, v in summary:
        if k and len(info) < 4:
            info.append((k[:4], shorten(v, 44)))
    if len(info) < 2:
        for k in ("기간", "장소", "입장료", "요금", "운영 시간", "주요 내용"):
            if k in table and len(info) < 4:
                info.append((k[:4], shorten(table[k], 44)))
    venue = sm.get("장소") or table.get("장소") or meta["place"]
    # '전남 화순군 도암면 운주사 일원' → '도암면 운주사 일원' (앞의 도·시군 이름을 뗀다)
    parts = meta["place"].split()
    pat = r"^\s*" + r"\s*".join(re.escape(p) + r"(특별시|광역시|특별자치시|특별자치도|시|군|구|도)?" for p in parts) + r"\s*"
    venue_short = re.sub(pat, "", venue).strip(" ,·") or venue
    live = live if live is not None else fetch_live(slug)
    if live is None:
        live = dict(link=f"{SITE}/{slug}/", photo=None)
    if live.get("photo") and live["photo"]["kind"] != "kto":
        live["photo"] = None   # 참고(스톡) 사진은 표지에 쓰지 않는다 → 정보판
    dd, dd_sub = dday(start, end, today)
    region = region_tag(meta["place"])
    return dict(
        slug=slug, title=meta["title"], name=meta["keyword"], place=meta["place"], region=region,
        start=start, end=end, hour=hour, period=period_text, period_compact=period_compact(start, end, period_text),
        date_big=f"{start.month}.{start.day:02d}", date_label=date_label(start, end, hour),
        fee=fee, fee_sub=fee_sub, venue=venue, venue_short=shorten(venue_short, 18),
        info=info, points=pts, hl_big=hl_big, hl_sub=shorten(hl_sub, 24), dday=dd, dday_sub=dd_sub,
        link=live["link"], photo=live.get("photo"), ended=end < today,
        year=str(start.year),
    )


if __name__ == "__main__":
    import sys
    for s in sys.argv[1:]:
        d = extract(s)
        d["start"], d["end"] = str(d["start"]), str(d["end"])
        print(json.dumps(d, ensure_ascii=False, indent=1))
