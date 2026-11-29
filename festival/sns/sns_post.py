"""매일매일e축제 인스타·스레드 카드뉴스 자동 게시.

흐름: festival/log.csv 에서 최근 발행된 글 중 아직 안 올린 글을 찾는다
      → 글에서 정보 추출(extract.py) → 티켓 카드 4장(cards.py)
      → 임시 공개 주소(또는 사이트 미디어)에 올림 → Threads 캐러셀 + 첫 댓글 링크, Instagram 캐러셀
      → festival/sns/log.csv 에 기록

사용법 (저장소 맨 위에서)
  python festival/sns/sns_post.py                 # 올릴 글 찾아서 실제 게시
  python festival/sns/sns_post.py --dry           # 카드·문구만 만들고 올리지 않음 (festival/sns/out/)
  python festival/sns/sns_post.py --dry --slugs a,b   # 특정 글로 연습
  python festival/sns/sns_post.py --slugs a,b     # 특정 글을 지금 바로 게시
  python festival/sns/sns_post.py --whoami        # 토큰·계정 확인
  python festival/sns/sns_post.py --due           # 올릴 글 슬러그만 출력(워크플로가 설치 전에 묻는 용도)
환경변수
  FESTIVAL_THREADS_ACCESS_TOKEN   스레드 토큰 (없으면 스레드 건너뜀)
  FESTIVAL_IG_ACCESS_TOKEN / FESTIVAL_IG_USER_ID   인스타 토큰·계정 ID (없으면 인스타 건너뜀)
  SNS_CHANNELS=threads,ig   올릴 채널 (기본 둘 다)
  IG_DAILY_MAX=5            인스타 하루 최대 게시 수
  SNS_WINDOW_HOURS=36       이 시간 안에 발행된 글만 올림 (오래된 글이 한꺼번에 올라가는 것을 막음)
  WP_URL / WP_USER / WP_APP_PASSWORD   임시 호스팅이 안 될 때 사이트 미디어로 올리는 예비 경로
  NOW=YYYY-MM-DDTHH:MM      테스트용 한국시간
"""
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FEST = HERE.parent
sys.path.insert(0, str(HERE))
import cards     # noqa: E402
import extract   # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
IG_API = "https://graph.instagram.com/v21.0"
TH_API = "https://graph.threads.net/v1.0"
SITE = "https://festival.happylife9004.com"
CAL = "https://fc.qjawnsl112.com"
LOG = HERE / "log.csv"
OUT = HERE / "out"
WD = "월화수목금토일"


def now_kst():
    v = os.environ.get("NOW")
    return dt.datetime.fromisoformat(v).replace(tzinfo=KST) if v else dt.datetime.now(KST)


# ---------- 기록 ----------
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
            w.writerow(["date", "time", "slug", "channel", "status", "post_id", "note"])
        w.writerow(row)


def published_recent(now, hours):
    """festival/log.csv 에서 최근에 공개 발행된 글 (오래된 순)."""
    out = []
    p = FEST / "log.csv"
    if not p.exists():
        return out
    with open(p, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("status") != "publish" or not r.get("link", "").startswith("http"):
                continue
            try:
                t = dt.datetime.strptime(r["time_kst"].strip(), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
            except ValueError:
                continue
            if now - t > dt.timedelta(hours=hours):
                continue
            slug = r["link"].rstrip("/").rsplit("/", 1)[-1]
            out.append(dict(slug=slug, link=r["link"], time=t, file=r.get("file", "")))
    seen, uniq = set(), []
    for r in out:
        if r["slug"] not in seen:
            seen.add(r["slug"])
            uniq.append(r)
    return uniq


def already(rows, slug, channel):
    return any(r["slug"] == slug and r["channel"] == channel and r["status"] in ("posted", "skipped") for r in rows)


def errors_today(rows, slug, channel, today):
    return sum(1 for r in rows if r["slug"] == slug and r["channel"] == channel and r["status"] == "error" and r["date"] == str(today))


def ig_count_today(rows, today):
    return sum(1 for r in rows if r["channel"] == "ig" and r["status"] == "posted" and r["date"] == str(today))


# ---------- 문구 ----------
def tag(s):
    return "#" + re.sub(r"[^\w가-힣]", "", s)


def date_line(d):
    s, e = d["start"], d["end"]
    a = f"{s.month}/{s.day}({WD[s.weekday()]})"
    if e == s:
        return a
    b = f"{e.day}({WD[e.weekday()]})" if e.month == s.month else f"{e.month}/{e.day}({WD[e.weekday()]})"
    return f"{a}~{b}"


def fee_line(d):
    return {"무료": "무료 관람", "유료": "유료 · 예매 확인", "일부 유료": "일부 유료 좌석", "요금 확인": "요금은 공식 안내 확인"}.get(d["fee"], d["fee"])


def points_line(d):
    return " · ".join(p[0] for p in d["points"][:3])


def dday_line(d):
    return d["dday"] if d["dday"] != "종료" else ""


def threads_text(d):
    tags = ["#축제", tag(d["region"] + "축제"), tag(d["name"]), "#이번주말뭐하지", tag(f"{d['start'].month}월축제")]
    return (f"{d['name']} {date_line(d)}\n{d['place']} · {fee_line(d)}\n{points_line(d)}\n\n"
            f"{dday_line(d)} · 자세한 일정은 댓글 링크에서 확인하세요\n" + " ".join(tags))


def threads_reply(d):
    return dict(text=f"일정·교통·주차 정보 전체 보기 👉 {d['link']}\n전국 축제 캘린더 👉 {CAL}", link=d["link"])


def ig_caption(d):
    tags = ["#축제", "#전국축제", tag(d["region"] + "축제"), tag(d["name"]), tag(f"{d['start'].month}월축제"),
            "#이번주말뭐하지", "#주말나들이", "#축제일정"]
    credit = f"\n{d['photo']['credit']}" if d.get("photo") else ""
    return (f"{d['name']} {date_line(d)}\n{d['place']} · {fee_line(d)}\n{points_line(d)}\n\n"
            f"{dday_line(d)} · 일정·교통·주차는 프로필 링크에서 확인하세요\n{SITE.replace('https://', '')}{credit}\n.\n" + " ".join(tags))


# ---------- 메타 API ----------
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


def create(url, params, tries=6):
    for i in range(tries):
        try:
            return call("POST", url, params)["id"]
        except RuntimeError as e:
            if i == tries - 1 or "2207052" not in str(e):
                raise
            print(f"    (이미지 가져오기 재시도 {i + 1})")
            time.sleep(10 * (i + 1))


def wait(api, cid, token, tries=30):
    field = "status" if api == TH_API else "status_code"
    for _ in range(tries):
        st = call("GET", f"{api}/{cid}", {"fields": field, "access_token": token}).get(field)
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"컨테이너 {cid} 상태 {st}")
        time.sleep(3)
    raise RuntimeError(f"컨테이너 {cid} 준비 시간 초과")


def post_threads(urls, text, reply, token):
    ids = []
    for u in urls:
        ids.append(create(f"{TH_API}/me/threads", {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true", "access_token": token}))
        time.sleep(4)
    for c in ids:
        wait(TH_API, c, token)
    car = create(f"{TH_API}/me/threads", {"media_type": "CAROUSEL", "children": ",".join(ids), "text": text[:490], "access_token": token})
    wait(TH_API, car, token)
    time.sleep(3)
    pid = call("POST", f"{TH_API}/me/threads_publish", {"creation_id": car, "access_token": token})["id"]
    note = ""
    try:
        time.sleep(5)
        params = {"media_type": "TEXT", "text": reply["text"][:490], "reply_to_id": pid, "access_token": token}
        if reply.get("link"):
            params["link_attachment"] = reply["link"]
        rid = create(f"{TH_API}/me/threads", params)
        wait(TH_API, rid, token)
        time.sleep(3)
        call("POST", f"{TH_API}/me/threads_publish", {"creation_id": rid, "access_token": token})
    except Exception as e:  # noqa: BLE001  본글은 올라갔으니 댓글 실패는 기록만
        print("    (댓글 실패)", str(e)[:200])
        note = "reply_failed"
    return pid, note


def post_instagram(urls, caption, token, uid):
    kids = []
    for u in urls:
        kids.append(create(f"{IG_API}/{uid}/media", {"image_url": u, "is_carousel_item": "true", "access_token": token}))
        time.sleep(4)
    for k in kids:
        wait(IG_API, k, token)
    car = create(f"{IG_API}/{uid}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption[:2100], "access_token": token})
    wait(IG_API, car, token)
    time.sleep(3)
    return call("POST", f"{IG_API}/{uid}/media_publish", {"creation_id": car, "access_token": token})["id"]


# ---------- 그림 공개 주소 ----------
def host_temp(path):
    """메타가 가져갈 수 있는 임시 주소(1시간 뒤 자동 삭제). 실패하면 None."""
    boundary = "----efestival" + str(int(time.time() * 1000))
    data = Path(path).read_bytes()
    parts = []
    for k, v in (("reqtype", "fileupload"), ("time", "1h")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="fileToUpload"; filename="{Path(path).name}"\r\n'
                  "Content-Type: image/jpeg\r\n\r\n").encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    for i in range(4):
        try:
            req = urllib.request.Request("https://litterbox.catbox.moe/resources/internals/api.php", data=b"".join(parts), method="POST",
                                         headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
            with urllib.request.urlopen(req, timeout=90) as r:
                u = r.read().decode().strip()
            if u.startswith("https://"):
                return u
        except Exception as e:  # noqa: BLE001
            print("    (임시 호스팅 재시도)", str(e)[:80])
        time.sleep(4 * (i + 1))
    return None


class WPMedia:
    """임시 호스팅이 안 될 때 사이트 미디어에 올렸다가 게시 후 지운다."""
    def __init__(self):
        import base64
        self.base = os.environ.get("WP_URL", SITE).rstrip("/") + "/wp-json/wp/v2"
        self.auth = "Basic " + base64.b64encode(f"{os.environ['WP_USER']}:{os.environ['WP_APP_PASSWORD']}".encode()).decode()

    @staticmethod
    def ready():
        return bool(os.environ.get("WP_USER") and os.environ.get("WP_APP_PASSWORD"))

    def upload(self, path):
        data = Path(path).read_bytes()
        req = urllib.request.Request(f"{self.base}/media", data=data, method="POST", headers={
            "Authorization": self.auth, "Content-Type": "image/jpeg",
            "Content-Disposition": f'attachment; filename="{Path(path).name}"'})
        with urllib.request.urlopen(req, timeout=120) as r:
            j = json.load(r)
        return j["id"], j["source_url"]

    def delete(self, mid):
        req = urllib.request.Request(f"{self.base}/media/{mid}?force=true", method="DELETE", headers={"Authorization": self.auth})
        urllib.request.urlopen(req, timeout=60).read()


class GitHubHost:
    """공개 GitHub 저장소(CARDS_REPO)에 카드 파일을 올리고 raw 주소를 쓴다. 가장 안정적인 경로.
    필요: GH_PAT(해당 저장소 contents 쓰기 권한). 파일은 cards/YYYY-MM-DD/ 아래에 두고 KEEP_DAYS 지난 날짜 폴더는 지운다."""
    API = "https://api.github.com"

    def __init__(self):
        self.repo = os.environ.get("CARDS_REPO", "Kim-beomjun-0112/festival-cards")
        self.branch = os.environ.get("CARDS_BRANCH", "main")
        self.headers = {"Authorization": "Bearer " + os.environ["GH_PAT"], "Accept": "application/vnd.github+json",
                        "User-Agent": "efestival-sns", "X-GitHub-Api-Version": "2022-11-28"}

    @staticmethod
    def ready():
        return bool(os.environ.get("GH_PAT"))

    def _req(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"{self.API}/repos/{self.repo}/{path}", data=data, method=method, headers=self.headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r) if r.status != 204 else None
        except urllib.error.HTTPError as e:
            if e.code == 404 and method == "GET":
                return None
            raise RuntimeError(f"GitHub {method} {path} → {e.code}: {e.read().decode()[:200]}")

    def upload(self, path, day):
        import base64
        name = f"cards/{day}/{Path(path).name}"
        self._req("PUT", f"contents/{name}", {"message": f"card {Path(path).name}", "branch": self.branch,
                                              "content": base64.b64encode(Path(path).read_bytes()).decode()})
        return f"https://raw.githubusercontent.com/{self.repo}/{self.branch}/{name}"

    def cleanup(self, today, keep_days=10):
        """오래된 날짜 폴더의 파일을 지운다 (실패해도 게시에는 영향 없음)."""
        try:
            days = self._req("GET", f"contents/cards?ref={self.branch}") or []
            for d in days:
                try:
                    if d["type"] != "dir" or (today - dt.date.fromisoformat(d["name"])).days <= keep_days:
                        continue
                except ValueError:
                    continue
                for f in self._req("GET", f"contents/cards/{d['name']}?ref={self.branch}") or []:
                    self._req("DELETE", f"contents/{f['path']}", {"message": f"cleanup {f['name']}", "sha": f["sha"], "branch": self.branch})
                print(f"    (오래된 카드 정리: {d['name']})")
        except Exception as e:  # noqa: BLE001
            print("    (카드 정리 건너뜀)", str(e)[:100])


def publish_urls(pngs, slug):
    """카드 4장을 공개 주소로. 순서: GitHub 공개 저장소 → 임시 호스팅 → 사이트 미디어(메타가 종종 못 가져옴).
    (주소 목록, 나중에 지울 WP 미디어 id 목록, WP 객체)"""
    urls, mids, wp = [], [], None
    stamp = int(time.time())
    gh = GitHubHost() if GitHubHost.ready() else None
    day = str(dt.datetime.now(KST).date())
    for i, p in enumerate(pngs, 1):
        uniq = Path(p).with_name(f"{slug}-card{i}-{stamp}.jpg")
        uniq.write_bytes(Path(p).read_bytes())
        u = None
        if gh:
            try:
                u = gh.upload(uniq, day)
            except Exception as e:  # noqa: BLE001
                print("    (GitHub 올리기 실패, 임시 호스팅으로)", str(e)[:120])
                gh = None
        if not u:
            u = host_temp(uniq)
        if not u and WPMedia.ready():
            wp = wp or WPMedia()
            mid, u = wp.upload(uniq)
            mids.append(mid)
        if not u:
            raise RuntimeError("카드 그림을 올릴 공개 주소를 못 만들었어요")
        urls.append(u)
    for u in urls:   # 메타가 가져가기 전에 한 번 열어 둔다
        try:
            urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "facebookexternalhit/1.1"}), timeout=30).read()
        except Exception:  # noqa: BLE001
            pass
    time.sleep(5)
    if gh:
        gh.cleanup(dt.datetime.now(KST).date())
    return urls, mids, wp


# ---------- 카드 만들기 ----------
def fetch_photo(photo):
    if not photo:
        return None, None
    try:
        req = urllib.request.Request(photo["src"], headers={"User-Agent": "Mozilla/5.0 (efestival-sns)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except Exception as e:  # noqa: BLE001
        print("    (사진 내려받기 실패 → 정보판)", str(e)[:80])
        return None, None
    ok, fmt = cards.photo_ok(data)
    if not ok:
        print("    (사진 비율이 세로형이라 정보판으로)")
        return None, None
    return data, "image/png" if fmt == "PNG" else "image/jpeg"


def make_cards(d):
    photo_bytes, mime = fetch_photo(d.get("photo"))
    if not photo_bytes:
        d["photo"] = None
    htmls = cards.build_html(d, photo_bytes, mime or "image/jpeg")
    out = OUT / d["slug"]
    pngs = cards.render_sync(htmls, out)
    (out / "threads.txt").write_text(threads_text(d) + "\n\n--- 첫 댓글 ---\n" + threads_reply(d)["text"], encoding="utf-8")
    (out / "instagram.txt").write_text(ig_caption(d), encoding="utf-8")
    return pngs


# ---------- 메인 ----------
def main():
    now = now_kst()
    today = now.date()
    args = sys.argv[1:]
    dry = "--dry" in args
    slugs_arg = args[args.index("--slugs") + 1] if "--slugs" in args else ""
    channels = [c.strip() for c in os.environ.get("SNS_CHANNELS", "threads,ig").split(",") if c.strip()]
    th_token = os.environ.get("FESTIVAL_THREADS_ACCESS_TOKEN", "")
    ig_token, ig_uid = os.environ.get("FESTIVAL_IG_ACCESS_TOKEN", ""), os.environ.get("FESTIVAL_IG_USER_ID", "")
    ig_max = int(os.environ.get("IG_DAILY_MAX", "5"))
    rows = read_log()

    if "--whoami" in args:
        if th_token:
            me = call("GET", f"{TH_API}/me", {"fields": "id,username", "access_token": th_token})
            print("스레드 토큰 OK · 계정:", me.get("username"), me.get("id"))
        else:
            print("스레드 토큰 없음")
        if ig_token and ig_uid:
            me = call("GET", f"{IG_API}/{ig_uid}", {"fields": "id,username", "access_token": ig_token})
            print("인스타 토큰 OK · 계정:", me.get("username"), me.get("id"))
        else:
            print("인스타 토큰/ID 없음")
        return

    if slugs_arg:
        targets = [dict(slug=s.strip(), link=f"{SITE}/{s.strip()}/") for s in slugs_arg.split(",") if s.strip()]
    else:
        hours = int(os.environ.get("SNS_WINDOW_HOURS", "36"))
        targets = published_recent(now, hours)
    todo = []
    for t in targets:
        need = [c for c in channels if slugs_arg or not already(rows, t["slug"], c)]
        need = [c for c in need if errors_today(rows, t["slug"], c, today) < 3]
        if need:
            todo.append((t, need))
    if "--due" in args:
        print(",".join(t["slug"] for t, _ in todo))
        return
    print(f"KST {now:%F %H:%M} · 올릴 글 {len(todo)}편 · 채널 {channels}")
    if not todo:
        return
    if not dry and "threads" in channels and not th_token:
        print("  (스레드 토큰이 없어 스레드는 건너뜀)")
    if not dry and "ig" in channels and not (ig_token and ig_uid):
        print("  (인스타 토큰/ID가 없어 인스타는 건너뜀)")

    failed = False
    for t, need in todo:
        slug = t["slug"]
        print(f"\n[{slug}]")
        try:
            d = extract.extract(slug, today, file=t.get("file"))
        except Exception as e:  # noqa: BLE001
            print("  정보 추출 실패:", e)
            failed = True
            if not dry:
                for c in need:
                    write_log([today, f"{now:%H:%M}", slug, c, "error", "", f"extract: {str(e)[:120]}"])
            continue
        if d["ended"]:
            print("  이미 끝난 축제라 건너뜀")
            if not dry:
                for c in need:
                    write_log([today, f"{now:%H:%M}", slug, c, "skipped", "", "ended"])
            continue
        pngs = make_cards(d)
        print(f"  카드 {len(pngs)}장 → {OUT / slug}  (표지: {'공식 사진' if d.get('photo') else '정보판'})")
        if dry:
            print("  --- 스레드 ---\n" + threads_text(d) + "\n  --- 첫 댓글 ---\n" + threads_reply(d)["text"] + "\n  --- 인스타 ---\n" + ig_caption(d))
            continue
        try:
            urls, mids, wp = publish_urls(pngs, slug)
        except Exception as e:  # noqa: BLE001
            print("  그림 올리기 실패:", e)
            failed = True
            for c in need:
                write_log([today, f"{now:%H:%M}", slug, c, "error", "", f"host: {str(e)[:120]}"])
            continue
        try:
            if "threads" in need and th_token:
                try:
                    pid, note = post_threads(urls, threads_text(d), threads_reply(d), th_token)
                    write_log([today, f"{now:%H:%M}", slug, "threads", "posted", pid, note])
                    print("  스레드 게시 완료", pid, note)
                except Exception as e:  # noqa: BLE001
                    failed = True
                    print("  스레드 실패:", e)
                    write_log([today, f"{now:%H:%M}", slug, "threads", "error", "", str(e)[:150].replace("\n", " ")])
            if "ig" in need and ig_token and ig_uid:
                if ig_count_today(read_log(), today) >= ig_max:
                    print(f"  인스타는 오늘 {ig_max}번을 다 채워서 건너뜀")
                    write_log([today, f"{now:%H:%M}", slug, "ig", "skipped", "", "daily max"])
                else:
                    try:
                        pid = post_instagram(urls, ig_caption(d), ig_token, ig_uid)
                        write_log([today, f"{now:%H:%M}", slug, "ig", "posted", pid, ""])
                        print("  인스타 게시 완료", pid)
                    except Exception as e:  # noqa: BLE001
                        failed = True
                        print("  인스타 실패:", e)
                        write_log([today, f"{now:%H:%M}", slug, "ig", "error", "", str(e)[:150].replace("\n", " ")])
        finally:
            for mid in mids:
                try:
                    wp.delete(mid)
                except Exception as e:  # noqa: BLE001
                    print(f"  (미디어 {mid} 삭제 실패)", str(e)[:80])
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
