"""리리뷰(re-reviews.com) 발행 도구.
모드:
  cleanup  : cleanup_ids.json 의 draft_ids 를 임시글(비공개)로 전환
  excerpt  : keep_ids 글에 요약(excerpt)이 없으면 첫 문단으로 채움
  update   : queue/*.json 의 본문을 이미 예약된 글에 반영 (예약 상태 유지)
  schedule : queue/*.json 중 아직 없는 글을 09:10 / 14:10 / 20:10 (한국시간) 슬롯에 예약 발행
"""
import base64, datetime, glob, html, json, os, re, sys, urllib.parse, urllib.request

BASE = "https://www.re-reviews.com/wp-json/wp/v2"
HERE = os.path.dirname(os.path.abspath(__file__))
KST = datetime.timezone(datetime.timedelta(hours=9))
SLOTS = ["09:10", "14:10", "20:10"]
START = datetime.datetime(2026, 11, 17, 0, 0, tzinfo=KST)


def auth_header():
    user = os.environ["RR_WP_USER"]
    pw = os.environ["RR_WP_APP_PASSWORD"]
    return "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()


def call(method, path, body=None, auth=True):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "rr-autopost/1.0"}
    if auth:
        headers["Authorization"] = auth_header()
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def plain(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def mode_cleanup():
    ids = json.load(open(os.path.join(HERE, "cleanup_ids.json")))["draft_ids"]
    for pid in ids:
        r = call("POST", f"/posts/{pid}", {"status": "draft"})
        print("draft", pid, r.get("status"), r.get("title", {}).get("rendered", "")[:40])


def mode_excerpt():
    ids = json.load(open(os.path.join(HERE, "cleanup_ids.json")))["keep_ids"]
    for pid in ids:
        p = call("GET", f"/posts/{pid}?context=edit")
        if plain(p.get("excerpt", {}).get("raw", "")):
            print("skip (has excerpt)", pid)
            continue
        m = re.search(r"<p>(.*?)</p>", p["content"]["raw"], re.S)
        text = plain(m.group(1)) if m else plain(p["content"]["raw"])
        text = text[:120].rstrip() + ("…" if len(text) > 120 else "")
        call("POST", f"/posts/{pid}", {"excerpt": text})
        print("excerpt set", pid)


def mode_schedule():
    files = sorted(glob.glob(os.path.join(HERE, "queue", "*.json")))
    slots = []
    day = START
    while len(slots) < len(files):
        for hm in SLOTS:
            h, m = map(int, hm.split(":"))
            slots.append(day.replace(hour=h, minute=m))
        day += datetime.timedelta(days=1)
    for f, when in zip(files, slots):
        post = json.load(open(f, encoding="utf-8"))
        existing = call("GET", "/posts?status=any&slug=" + urllib.parse.quote(post["slug"]) + "&_fields=id,status")
        if existing:
            print("skip (exists)", post["slug"], existing[0]["status"])
            continue
        body = {
            "title": post["title"],
            "slug": post["slug"],
            "content": post["content"],
            "excerpt": post["excerpt"],
            "categories": [post["category"]],
            "status": "future",
            "date": when.strftime("%Y-%m-%dT%H:%M:%S"),
            "comment_status": "closed",
        }
        r = call("POST", "/posts", body)
        print("scheduled", r["id"], r["date"], post["title"][:40])
    for step in (mode_coupang, mode_banner):
        try:
            step()
        except (Exception, SystemExit) as e:
            print("skip", step.__name__, e)


def mode_update():
    """이미 예약된 글(같은 slug)의 제목·본문·요약을 queue 파일 내용으로 갱신. 예약 상태는 유지."""
    files = sorted(glob.glob(os.path.join(HERE, "queue", "*.json")))
    for f in files:
        post = json.load(open(f, encoding="utf-8"))
        found = call("GET", "/posts?status=any&slug=" + urllib.parse.quote(post["slug"]) + "&_fields=id,status")
        if not found:
            print("missing (run schedule first)", post["slug"])
            continue
        pid = found[0]["id"]
        r = call("POST", f"/posts/{pid}", {"title": post["title"], "content": post["content"], "excerpt": post["excerpt"]})
        print("updated", pid, r.get("status"), len(post["content"]))


def mode_inspect():
    """헤더 위젯 중 '10월 올영픽' 문구가 있는 위젯을 찾아 구조만 출력(값 비밀 없음)."""
    widgets = call("GET", "/widgets?context=edit&per_page=100")
    for w in widgets:
        raw = json.dumps(w, ensure_ascii=False)
        if "올영픽" in raw:
            inst = w.get("instance", {})
            print("widget", w.get("id"), "sidebar", w.get("sidebar_id"), "keys", list(inst.keys()))
            print("instance_raw_keys", list((inst.get("raw") or {}).keys()) if isinstance(inst.get("raw"), dict) else type(inst.get("raw")).__name__)
            print("snippet", raw[raw.find("올영픽")-120: raw.find("올영픽")+60])


def _swap(obj, old, new):
    n = 0
    if isinstance(obj, dict):
        for k in obj:
            v, c = _swap(obj[k], old, new)
            obj[k] = v
            n += c
    elif isinstance(obj, list):
        for i in range(len(obj)):
            v, c = _swap(obj[i], old, new)
            obj[i] = v
            n += c
    elif isinstance(obj, str) and old in obj:
        return obj.replace(old, new), obj.count(old)
    return obj, n


def mode_notice():
    """상단 고정 문구의 '10월 올영픽' 부분을 날짜 없는 문구로 교체(위젯 raw 필드만 갱신)."""
    old = "<b>10월 올영픽</b> 리뷰 요약 업데이트"
    new = "올리브영 고르는 법과 어워즈 정리를 계속 올립니다"
    widgets = call("GET", "/widgets?context=edit&per_page=100")
    done = 0
    for w in widgets:
        inst = w.get("instance", {})
        raw = inst.get("raw")
        if not isinstance(raw, dict) or "10월 올영픽" not in json.dumps(raw, ensure_ascii=False):
            continue
        new_raw, cnt = _swap(json.loads(json.dumps(raw)), old, new)
        if cnt == 0:
            new_raw, cnt = _swap(json.loads(json.dumps(raw)), "10월 올영픽", "올리브영 어워즈")
        r = call("POST", f"/widgets/{w['id']}", {"instance": {"raw": new_raw}})
        print("widget updated", w["id"], "replaced", cnt, "result_id", r.get("id") if isinstance(r, dict) else r)
        done += 1
    print("widgets changed:", done)


def mode_olympick():
    """올영픽 카테고리(7) 빈 섹션을 채우는 글 발행(즉시 공개)."""
    sys.path.insert(0, HERE)
    from olympick import OLYMPICK
    for title, slug, content in OLYMPICK:
        found = call("GET", "/posts?status=any&slug=" + urllib.parse.quote(slug) + "&_fields=id,status")
        if found:
            print("skip (exists)", slug, found[0]["status"])
            continue
        excerpt = plain(re.search(r"<p>(.*?)</p>", content, re.S).group(1))[:120]
        r = call("POST", "/posts", {"title": title, "slug": slug, "content": content, "excerpt": excerpt,
                                    "categories": [7], "status": "publish", "comment_status": "closed"})
        print("published", r["id"], title[:40])

COUPANG_PATH = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
COUPANG_DISCLOSURE = "쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
BANNER_RE = re.compile(r'올리브영 고르는 법[^<"\\]*?(?:계속 올립니다|편 공개 중[^<"\\]*)')


def coupang_auth(method, path, query=""):
    """쿠팡 파트너스 HMAC-SHA256 CEA 서명 헤더."""
    import hmac, hashlib
    access = os.environ["COUPANG_ACCESS_KEY"]
    secret = os.environ["COUPANG_SECRET_KEY"]
    signed_date = datetime.datetime.now(datetime.timezone.utc).strftime("%y%m%dT%H%M%SZ")
    message = signed_date + method + path + query
    sig = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return f"CEA algorithm=HmacSHA256, access-key={access}, signed-date={signed_date}, signature={sig}"


def coupang_short_links(keywords):
    """키워드 목록을 한 번의 API 호출로 추적 단축링크 목록으로 변환 (호출 횟수 제한 때문에 묶어서 요청)."""
    urls = ["https://www.coupang.com/np/search?q=" + urllib.parse.quote(k) for k in keywords]
    body = json.dumps({"coupangUrls": urls}).encode()
    req = urllib.request.Request(
        "https://api-gateway.coupang.com" + COUPANG_PATH, data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": coupang_auth("POST", COUPANG_PATH)})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"쿠팡 API 오류 {e.code}: {e.read().decode(errors='replace')[:300]}")
    if not res.get("data"):
        raise SystemExit(f"쿠팡 API 응답 이상: {json.dumps(res, ensure_ascii=False)[:300]}")
    return [d["shortenUrl"] for d in res["data"]]


def coupang_keyword(title):
    base = title.split(":")[0].split("|")[0].strip()
    return base[:40] if base else title[:40]


def insert_coupang_block(content, keyword, link):
    block = (f'<p><strong>{html.escape(keyword)}</strong> 가격과 구매 옵션은 아래에서 확인할 수 있어요: '
             f'<a href="{link}" target="_blank" rel="nofollow sponsored noopener">쿠팡에서 가격 보기</a></p>'
             f'<p><small>{COUPANG_DISCLOSURE}</small></p>')
    m = re.search(r"<p>\s*(※|\*|<small>|<em>)?[^<]*(면책|본 글|참고)", content)
    if m:
        return content[:m.start()] + block + content[m.start():]
    return content + block


def mode_restore():
    """cleanup 때 비공개로 돌린 제품 후기 글을 다시 공개."""
    ids = json.load(open(os.path.join(HERE, "cleanup_ids.json")))["draft_ids"]
    for pid in ids:
        r = call("POST", f"/posts/{pid}", {"status": "publish"})
        print("restored", pid, r.get("status"))


def mode_coupang():
    """공개·예약 글 중 쿠팡 링크가 없는 글에 추적 링크 블록을 추가 (API 호출 1회로 묶어서 처리)."""
    if not os.environ.get("COUPANG_ACCESS_KEY") or not os.environ.get("COUPANG_SECRET_KEY"):
        print("COUPANG_ACCESS_KEY / COUPANG_SECRET_KEY 시크릿이 없습니다.")
        sys.exit(1)
    posts = call("GET", "/posts?status=publish,future&per_page=100&context=edit&_fields=id,title,content")
    todo = [p for p in posts if "link.coupang.com" not in p["content"]["raw"]]
    print("대상 글:", len(todo))
    if not todo:
        return
    keys = [coupang_keyword(plain(p["title"]["raw"] if "raw" in p["title"] else p["title"]["rendered"])) for p in todo]
    links = []
    for i in range(0, len(keys), 20):  # 쿠팡 API는 한 번에 최대 20개 URL
        links += coupang_short_links(keys[i:i + 20])
    for p, kw, link in zip(todo, keys, links):
        new = insert_coupang_block(p["content"]["raw"], kw, link)
        call("POST", f"/posts/{p['id']}", {"content": new})
        print("coupang", p["id"], kw[:30])


def mode_banner():
    """상단 안내 문구의 편수를 현재 공개 글 수로 갱신 (위젯 raw만 수정)."""
    req = urllib.request.Request(BASE + "/posts?status=publish&per_page=1",
                                 headers={"User-Agent": "rr-autopost/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("X-WP-Total", "0"))
    text = f"올리브영 고르는 법 가이드 {total}편 공개 중 · 어워즈 정리를 계속 올립니다"
    widgets = call("GET", "/widgets?context=edit&per_page=100")
    for w in widgets:
        raw = w.get("instance", {}).get("raw")
        if not isinstance(raw, dict):
            continue
        dumped = json.dumps(raw, ensure_ascii=False)
        if not BANNER_RE.search(dumped):
            continue
        new_raw = json.loads(BANNER_RE.sub(text, dumped))
        call("POST", f"/widgets/{w['id']}", {"instance": {"raw": new_raw}})
        print("banner updated", w["id"], text)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    {"cleanup": mode_cleanup, "excerpt": mode_excerpt, "schedule": mode_schedule, "update": mode_update, "inspect": mode_inspect, "notice": mode_notice, "olympick": mode_olympick, "coupang": mode_coupang, "restore": mode_restore, "banner": mode_banner}[mode]()
