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


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    {"cleanup": mode_cleanup, "excerpt": mode_excerpt, "schedule": mode_schedule, "update": mode_update, "inspect": mode_inspect, "notice": mode_notice, "olympick": mode_olympick}[mode]()
