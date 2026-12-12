"""RUN42195 Threads 자동 발행.
- A 일정 카드: 매일 08:30 이후, 7일 안에 대회가 있을 때만 (없으면 그날은 건너뜀)
- B 팁 카드: 매일 20:30 이후, 30일 로테이션
- C 브랜드 카드: 토요일 12:00 이후, 주 1회
예약 실행이 누락돼도 다음 실행 때 못 올린 것을 보충한다(log.csv 기준).

환경변수: RUN_THREADS_TOKEN (필수, 실제 발행 시)
  MODE=auto|A|B|C (기본 auto), DRY_RUN=1 (카드만 만들고 올리지 않음), NOW=YYYY-MM-DDTHH:MM (테스트용 KST 시각)
"""
import csv, datetime as dt, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

KST = dt.timezone(dt.timedelta(hours=9))
API = "https://graph.threads.net/v1.0"
WP = "https://marathon.happylife9004.com/"
MAIN = "https://run-42195.com/"
LOG = HERE / "log.csv"
TIP_START = dt.date(2026, 10, 28)   # 이 날이 팁 1번


def now_kst():
    v = os.environ.get("NOW")
    if v:
        return dt.datetime.fromisoformat(v).replace(tzinfo=KST)
    return dt.datetime.now(KST)


# ---------- 로그 ----------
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
            w.writerow(["date", "time", "kind", "status", "post_id", "note"])
        w.writerow(row)


def done(kind, rows, day, week=False):
    for r in rows:
        if r["kind"] != kind or r["status"] not in ("posted", "skipped"):
            continue
        d = dt.date.fromisoformat(r["date"])
        if week:
            if d.isocalendar()[:2] == day.isocalendar()[:2]:
                return True
        elif d == day:
            return True
    return False


# ---------- 대회 일정 ----------
def front(path):
    t = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---", t, re.S)
    d = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                d[k.strip()] = v.strip()
    return d


def log_links():
    out = {}
    p = ROOT / "marathon" / "log.csv"
    if p.exists():
        with open(p, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["status"] in ("publish", "public") and r["link"].startswith("http"):
                    out[r["file"]] = (r["link"], r["title"], r["category"])
    return out


def short_name(s):
    s = re.sub(r"제\s*\d+\s*회\s*", "", s)
    s = re.sub(r"20\d\d\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= 18:
        return s
    cut = s[:18]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut[:17]) + "…"


WD = "월화수목금토일"


def upcoming_races(today, days=7):
    links = log_links()
    seen, races = set(), []
    for folder in ("published", "queue"):
        for p in sorted((ROOT / "marathon" / folder).glob("*-race-*.html")):
            if p.name in seen:
                continue
            seen.add(p.name)
            fm = front(p)
            try:
                ds = dt.date.fromisoformat(fm.get("date_start", ""))
                de = dt.date.fromisoformat(fm.get("date_end") or fm.get("date_start"))
            except ValueError:
                continue
            if de < today or ds > today + dt.timedelta(days=days):
                continue
            link = links.get(p.name, (None,))[0] or fm.get("cta_url") or MAIN + "races.html"
            races.append(dict(ds=ds, name=short_name(fm.get("keyword") or fm.get("title", "")), place=fm.get("place", ""), link=link))
    races.sort(key=lambda r: (r["ds"], r["name"]))
    return races


# ---------- Threads API ----------
def call(method, url, params):
    data = urllib.parse.urlencode(params).encode() if method == "POST" else None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        msg = re.sub(r"access_token=[^&\s\"]+", "access_token=***", e.read().decode()[:400])
        raise RuntimeError(f"{method} {url.split('?')[0]} → {e.code}: {msg}")


def create(params, tries=6):
    for i in range(tries):
        try:
            return call("POST", f"{API}/me/threads", params)["id"]
        except RuntimeError as e:
            if i == tries - 1 or "2207052" not in str(e):
                raise
            print(f"  (이미지 가져오기 재시도 {i + 1})")
            time.sleep(10 * (i + 1))


def wait(cid, token, tries=30):
    for _ in range(tries):
        st = call("GET", f"{API}/{cid}", {"fields": "status", "access_token": token}).get("status")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"컨테이너 {cid} 상태 {st}")
        time.sleep(3)
    raise RuntimeError(f"컨테이너 {cid} 준비 시간 초과")


def publish(cid, token):
    time.sleep(3)
    return call("POST", f"{API}/me/threads_publish", {"creation_id": cid, "access_token": token})["id"]


def host_temp(path):
    """카드 그림을 메타가 가져갈 수 있는 임시 주소로 올린다."""
    from PIL import Image
    import hosting
    jpg = Path(path).with_suffix(".jpg")
    Image.open(path).convert("RGB").save(jpg, quality=92)
    # 저장소+jsDelivr 우선(임시 호스팅 사이트는 깃허브 서버를 막는 일이 잦음). 이름에 시각·프로세스를 넣어 Threads/인스타 동시 실행 충돌 방지
    uniq = f"card_{now_kst():%Y%m%d%H%M%S}_{os.getpid()}_{jpg.name}"
    return hosting.repo_cdn(jpg, "image/jpeg", uniq) or hosting.upload(jpg, "image/jpeg")


def post_carousel(pngs, text, reply, token):
    ids = []
    for p in pngs:
        url = host_temp(p)
        time.sleep(4)
        ids.append(create({"media_type": "IMAGE", "image_url": url, "is_carousel_item": "true", "access_token": token}))
    for c in ids:
        wait(c, token)
    car = create({"media_type": "CAROUSEL", "children": ",".join(ids), "text": text[:480], "access_token": token})
    wait(car, token)
    pid = publish(car, token)
    if reply:
      try:
        time.sleep(5)
        params = {"media_type": "TEXT", "text": reply["text"][:480], "reply_to_id": pid, "access_token": token}
        if reply.get("link"):
            params["link_attachment"] = reply["link"]
        rid = create(params)
        wait(rid, token)
        publish(rid, token)
      except Exception as e:   # 본글은 이미 올라갔으니 중복 발행을 막기 위해 댓글 실패는 기록만 한다
        print("  (댓글 실패)", str(e)[:200])
        return pid, "reply_failed"
    return pid, ""


# ---------- 카드 만들기 ----------
def build(kind, today, outdir):
    import cards, tips
    seed = today.toordinal()
    if kind == "A":
        races = upcoming_races(today)
        if not races:
            return None
        shown = races[:5]
        first, last = races[0]["ds"], races[-1]["ds"]
        label = f"{first.month}월 {first.day}일 주말" if first.weekday() >= 5 else f"{first.month}월 {first.day}일부터"
        if first.weekday() < 5 and (first - today).days == 0:
            label = "오늘부터 이번 주"
        rows = [dict(d=f"{r['ds'].month}/{r['ds'].day}({WD[r['ds'].weekday()]})", name=r["name"], place=r["place"]) for r in shown]
        htmls = cards.card_A(rows, seed, label, total=len(races))
        text = (f"이번 주 마라톤 {len(races)}곳 🏃\n" + "\n".join(f"· {r['ds'].month}/{r['ds'].day}({WD[r['ds'].weekday()]}) {r['name']}" for r in races[:6])
                + "\n\n자세한 내용은 댓글에서 확인하세요 👇\n#마라톤 #마라톤대회 #러닝 #RUN42195")
        rl = "\n".join(f"• {r['name']} {r['link']}" for r in races[:4])
        reply = dict(text=f"대회별 접수·코스·참가비 정리 👇\n{rl}", link=races[0]["link"])
        return htmls, text, reply
    if kind == "B":
        i = (today - TIP_START).days % len(tips.TIPS)
        tp = tips.TIPS[i]
        links = log_links()
        url = WP
        for _, (lk, title, cat) in links.items():
            if cat != "race" and tp["kw"] in title:
                url = lk
                break
        htmls = cards.card_B(tp, seed)
        text = f"{tp['text']}\n\n저장해두고 대회 전에 꺼내보세요 📌\n#마라톤 #러닝 #러닝팁 #RUN42195"
        reply = dict(text=f"자세한 내용은 여기서 👉 {url}", link=url)
        return htmls, text, reply
    if kind == "C":
        htmls = cards.card_C(seed)
        text = "전국 마라톤 정보를 책임집니다 🏃\n여러분은 그냥 뛰기만 하세요^_^\n\n#마라톤 #러닝 #RUN42195"
        reply = dict(text=f"전국 마라톤 일정 한눈에 👉 {MAIN}", link=MAIN)
        return htmls, text, reply


def errors_today(kind, rows, today):
    return sum(1 for r in rows if r["kind"] == kind and r["status"] == "error" and r["date"] == str(today))


def due_kinds(now, rows):
    today = now.date()
    m = now.hour * 60 + now.minute
    out = []
    recent = any(r["kind"] == "A" and r["status"] == "posted" and (today - dt.date.fromisoformat(r["date"])).days < 2 for r in rows)
    if m >= 8 * 60 + 30 and m < 23 * 60 and not done("A", rows, today) and not recent:   # 카드는 이틀에 한 번
        out.append("A")
    # B(저녁 팁 카드)는 릴스 쪽이 도달이 10배 이상이라 중단 — 카드는 하루 1개(A)
    # C(토요일 브랜드 카드)는 릴스로 대체 — 하루 카드뉴스는 A·B 두 개
    return [k for k in out if errors_today(k, rows, today) < 3]


def main():
    now = now_kst()
    today = now.date()
    mode = os.environ.get("MODE", "auto").strip()
    dry = os.environ.get("DRY_RUN") == "1"
    rows = read_log()
    kinds = due_kinds(now, rows) if mode == "auto" else [k for k in mode.split(",") if k in "ABC"]
    if "--whoami" in sys.argv:   # 토큰 확인용(계정 이름만 출력)
        me = call("GET", f"{API}/me", {"fields": "id,username", "access_token": os.environ.get("RUN_THREADS_TOKEN", "")})
        print("토큰 확인 OK · 계정:", me.get("username"))
        return
    if "--due" in sys.argv:   # 워크플로가 설치 전에 "지금 올릴 게 있나"만 묻는 용도
        print(",".join(kinds))
        return
    print(f"KST {now:%F %H:%M} · 실행할 카드: {kinds or '없음'}")
    token = os.environ.get("RUN_THREADS_TOKEN", "")
    if kinds and not dry and not token:
        sys.exit("RUN_THREADS_TOKEN 이 없어요")
    failed = False
    for kind in kinds:
        out = HERE / "out" / f"{today:%Y%m%d}_{kind}"
        res = build(kind, today, out)
        if res is None:
            print(f"[{kind}] 올릴 대회가 없어서 건너뜀")
            if not dry:
                write_log([today, f"{now:%H:%M}", kind, "skipped", "", "no races"])
            continue
        htmls, text, reply = res
        import cards
        pngs = cards.render_sync(htmls, str(out), kind + "_")
        print(f"[{kind}] 카드 {len(pngs)}장 생성 → {out}")
        if dry:
            print(text, "\n--- 댓글 ---\n", reply["text"])
            continue
        try:
            pid, note = post_carousel(pngs, text, reply, token)
            write_log([today, f"{now:%H:%M}", kind, "posted", pid, note])
            print(f"[{kind}] 발행 완료 {pid}")
        except Exception as e:
            failed = True
            print(f"[{kind}] 실패: {e}")
            write_log([today, f"{now:%H:%M}", kind, "error", "", str(e)[:150].replace("\n", " ")])
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
