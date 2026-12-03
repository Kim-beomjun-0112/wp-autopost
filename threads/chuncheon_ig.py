"""춘천시민 인스타 릴스 발행기 (@chuncheon_simin) — 대기함(q/queue)에 쌓인 영상을 약속한 시각에 Instagram API 로 올린다.

대기함 한 칸 = q/queue/<폴더>/ 안에 reel.mp4, cover.jpg, meta.json
meta.json: {"publish_at": "2026-11-11T08:00", "caption": "...전체 캡션(해시태그 포함)...", "title": "관리용 제목"}  (시각은 한국시간)
기록: q/ig_log.csv (date,time,item,status,post_id,note)

meta.json 에 "thread"(스레드 본문, 선택)가 있으면 릴스 발행 직후 @춘천시민 스레드에 본문을 올리고 첫 댓글에 릴스 주소를 단다.
환경변수: CHUNCHEON_IG_TOKEN, CHUNCHEON_IG_USER_ID (실제 발행 시), CHUNCHEON_THREADS_TOKEN (스레드용, 없으면 스레드는 건너뜀) / MODE=auto|dry / QDIR (기본 ./q) / NOW=YYYY-MM-DDTHH:MM
  CHUNCHEON_AI_LABEL=0 이면 AI 생성 표시(is_ai_generated)를 보내지 않는다(기본은 보냄). 표시가 거절되면 멈춤(CHUNCHEON_AI_FALLBACK=1 이면 표시 없이 올림).
사용: python threads/chuncheon_ig.py --due   → 지금 올릴 칸이 있으면 폴더 이름을 출력(없으면 빈 줄)
      python threads/chuncheon_ig.py --check → 대기함 전체를 검사만 한다(올리지 않음)
"""
import csv, datetime as dt, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import threads_post as tp

TAPI = "https://graph.threads.net/v1.0"
THREAD_MAX_LATE_H = 8    # 릴스 발행 후 이 시간 안에만 스레드 재시도

API = "https://graph.instagram.com/v21.0"
QDIR = Path(os.environ.get("QDIR", HERE.parent / "q"))
QUEUE = QDIR / "queue"
LOG = QDIR / "ig_log.csv"
MIN_GAP_MIN = 90         # 앞 영상과 최소 간격(분) — 2026-11-18 사용자 지시로 하루 5~7개 가능하게 완화
MAX_LATE_H = 10          # 약속 시각보다 이만큼 넘게 늦으면 올리지 않고 '만료'로 기록
MAX_ERRORS = 3


def read_log():
    if not LOG.exists():
        return []
    with open(LOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_log(row):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    new = not LOG.exists()
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "time", "item", "status", "post_id", "note"])
        w.writerow(row)


def items():
    if not QUEUE.exists():
        return []
    out = []
    for d in sorted(p for p in QUEUE.iterdir() if p.is_dir()):
        mp = d / "meta.json"
        if not mp.exists():
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
            at = dt.datetime.fromisoformat(meta["publish_at"]).replace(tzinfo=tp.KST)
        except Exception as e:
            print(f"  ({d.name}: meta.json 읽기 실패 — {e})")
            continue
        out.append((at, d, meta))
    return sorted(out, key=lambda x: x[0])


def state(rows, name):
    posted = any(r["item"] == name and r["status"] == "posted" for r in rows)
    expired = any(r["item"] == name and r["status"] == "expired" for r in rows)
    errs = sum(1 for r in rows if r["item"] == name and r["status"] == "error")
    return posted, expired, errs


def pick_due(now, rows):
    """지금 올릴 칸 하나(없으면 None). 늦게 깬 경우에도 순서대로, 간격 규칙을 지키며 하나씩."""
    last = None
    for r in rows:
        if r["status"] == "posted":
            try:
                last = dt.datetime.fromisoformat(f'{r["date"]}T{r["time"]}').replace(tzinfo=tp.KST)
            except Exception:
                pass
    for at, d, meta in items():
        posted, expired, errs = state(rows, d.name)
        if posted or expired or errs >= MAX_ERRORS or at > now:
            continue
        if (now - at) > dt.timedelta(hours=MAX_LATE_H):
            write_log([f"{now:%F}", f"{now:%H:%M}", d.name, "expired", "", f"약속 {at:%m/%d %H:%M} 보다 {MAX_LATE_H}시간 넘게 늦어 건너뜀"])
            print(f"만료: {d.name}")
            continue
        if last and (now - last) < dt.timedelta(minutes=MIN_GAP_MIN):
            print(f"간격 대기: {d.name} (마지막 발행 {last:%H:%M})")
            return None
        return at, d, meta
    return None


def probe(path):
    try:
        j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration,size",
                                       "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout)
        s = j["streams"][0]
        return int(s["width"]), int(s["height"]), float(j["format"]["duration"]), int(j["format"]["size"])
    except FileNotFoundError:
        return None
    except Exception as e:
        raise RuntimeError(f"영상 검사 실패: {e}")


def validate(d, meta):
    """올리기 전 점검. 문제 목록을 돌려준다(비어 있으면 통과)."""
    bad = []
    v, c = d / "reel.mp4", d / "cover.jpg"
    if not v.exists():
        bad.append("reel.mp4 없음")
    else:
        p = probe(v)
        if p:
            w, h, sec, size = p
            if abs(w / h - 9 / 16) > 0.012:
                bad.append(f"세로 9:16 이 아님 ({w}x{h}) — 인스타에서 잘릴 수 있어요")
            if not 3 <= sec <= 90:
                bad.append(f"길이 {sec:.0f}초 (3~90초만 가능)")
            if size > 300 * 1024 * 1024:
                bad.append("파일이 너무 커요")
    if not c.exists():
        bad.append("cover.jpg 없음(커버 필수)")
    cap = meta.get("caption", "")
    if not cap.strip():
        bad.append("caption 비어 있음")
    if len(cap) > 2200:
        bad.append(f"캡션 {len(cap)}자 (2200자 초과)")
    if len(re.findall(r"#\w+", cap)) > 30:
        bad.append("해시태그 30개 초과")
    if re.search(r"AI로 제작된 연출 이미지", cap):
        bad.append("캡션에 AI 연출 문구가 들어 있어요(넣지 않기로 한 규칙)")
    th = (meta.get("thread") or "").strip()
    if th:
        if len(th) > 500:
            bad.append(f"스레드 본문 {len(th)}자 (500자 초과)")
        if re.search(r"https?://|www\.", th):
            bad.append("스레드 본문에 링크 금지(링크는 첫 댓글로 자동)")
        if len(re.findall(r"#\w+", th)) > 3:
            bad.append("스레드 해시태그 3개 초과")
    return bad


def wait(cid, token, tries=60):
    for _ in range(tries):
        r = tp.call("GET", f"{API}/{cid}", {"fields": "status_code,status", "access_token": token})
        st = r.get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"컨테이너 {cid} 상태 {st}: {str(r.get('status'))[:120]}")
        time.sleep(5)
    raise RuntimeError("릴스 처리 시간 초과")


def cdn_url(path, mime):
    """공개 저장소의 대기함 파일을 jsDelivr 주소로 바로 넘긴다(임시 호스팅 사이트가 죽어도 됨). 확인 실패면 None."""
    import urllib.parse, urllib.request
    try:
        path = Path(path).resolve(); root = QUEUE.parent.resolve()
        sha = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        rel = urllib.parse.quote(path.relative_to(root).as_posix())
        u = f"https://cdn.jsdelivr.net/gh/Kim-beomjun-0112/wp-autopost@{sha}/{rel}"
        for k in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=60) as r:
                    ct = r.headers.get("Content-Type", ""); n = int(r.headers.get("Content-Length") or 0)
                if ct.startswith(mime) and n == path.stat().st_size:
                    print("  (호스팅: jsdelivr)")
                    return u
                print(f"  (jsdelivr 확인 불일치: {ct} {n})")
            except Exception as e:
                print(f"  (jsdelivr 실패: {str(e)[:70]})")
            time.sleep(5)
    except Exception as e:
        print(f"  (jsdelivr 주소 만들기 실패: {str(e)[:70]})")
    return None


def post(d, meta, token, uid):
    import hosting
    url = cdn_url(d / "reel.mp4", "video/mp4") or hosting.upload(d / "reel.mp4", "video/mp4")
    cover = cdn_url(d / "cover.jpg", "image/jpeg") or hosting.upload(d / "cover.jpg", "image/jpeg")
    params = {"media_type": "REELS", "video_url": url, "cover_url": cover, "caption": meta["caption"], "share_to_feed": "true", "access_token": token}
    note = ""
    if os.environ.get("CHUNCHEON_AI_LABEL", "1") != "0":
        params["is_ai_generated"] = "true"
    try:
        cid = tp.call("POST", f"{API}/{uid}/media", params)["id"]
    except RuntimeError as e:
        # AI 표시는 꼭 켜야 하는 규칙이라, 거절되면 기본은 '올리지 않고 오류로 멈춤'. CHUNCHEON_AI_FALLBACK=1 일 때만 표시 없이 올리고 기록에 남긴다.
        if "is_ai_generated" in params and "is_ai_generated" in str(e) and os.environ.get("CHUNCHEON_AI_FALLBACK") == "1":
            params.pop("is_ai_generated"); note = "AI표시 못 보냄(수동 확인 필요)"
            cid = tp.call("POST", f"{API}/{uid}/media", params)["id"]
        else:
            raise
    wait(cid, token); time.sleep(3)
    pid = tp.call("POST", f"{API}/{uid}/media_publish", {"creation_id": cid, "access_token": token})["id"]
    return pid, note


PROFILE_URL = "https://www.instagram.com/chuncheon_simin/"  # 릴스 주소는 링크 카드가 안 돼서(4279047) 프로필 카드로 단다


def permalink(pid, token):
    try:
        return tp.call("GET", f"{API}/{pid}", {"fields": "permalink", "access_token": token}).get("permalink", "")
    except Exception as e:
        print("  (릴스 주소 조회 실패)", str(e)[:120]); return ""


def thread_post(text, link, ttoken):
    """스레드 본문 → 첫 댓글(릴스 주소). 본문이 올라간 뒤 댓글이 실패해도 본문은 다시 올리지 않는다."""
    cid = tp.call("POST", f"{TAPI}/me/threads", {"media_type": "TEXT", "text": text[:500], "access_token": ttoken})["id"]
    tp.wait(cid, ttoken); time.sleep(3)
    pid = tp.call("POST", f"{TAPI}/me/threads_publish", {"creation_id": cid, "access_token": ttoken})["id"]
    note = ""
    try:
        time.sleep(5)
        params = {"media_type": "TEXT", "text": f"▶ 자세한 영상은 인스타에서 볼 수 있음\n{PROFILE_URL}"[:480], "reply_to_id": pid, "link_attachment": PROFILE_URL, "access_token": ttoken}
        rid = tp.call("POST", f"{TAPI}/me/threads", params)["id"]
        tp.wait(rid, ttoken); time.sleep(3)
        tp.call("POST", f"{TAPI}/me/threads_publish", {"creation_id": rid, "access_token": ttoken})
    except Exception as e:
        note = "댓글 실패:" + str(e)[:100].replace("\n", " ")
    return pid, note


def do_threads(now, rows):
    """릴스가 올라갔는데 스레드가 아직인 칸을 처리(방금 올린 칸 + 지난 실패분 재시도). 스레드 토큰이 없으면 건너뜀."""
    ttoken, itoken = os.environ.get("CHUNCHEON_THREADS_TOKEN", ""), os.environ.get("CHUNCHEON_IG_TOKEN", "")
    if not ttoken:
        return
    for at, d, meta in items():
        text = (meta.get("thread") or "").strip()
        prow = [r for r in rows if r["item"] == d.name and r["status"] == "posted"]
        if not text or not prow:
            continue
        if any(r["item"] == d.name and r["status"] == "thread_posted" for r in rows):
            continue
        if sum(1 for r in rows if r["item"] == d.name and r["status"] == "thread_error") >= MAX_ERRORS:
            continue
        pt = dt.datetime.fromisoformat(f'{prow[-1]["date"]}T{prow[-1]["time"]}').replace(tzinfo=tp.KST)
        if (now - pt) > dt.timedelta(hours=THREAD_MAX_LATE_H):
            continue
        link = PROFILE_URL
        try:
            pid, note = thread_post(text, link, ttoken)
            write_log([f"{now:%F}", f"{now:%H:%M}", d.name, "thread_posted", pid, note])
            rows.append({"item": d.name, "status": "thread_posted"})
            print("스레드 발행 완료", pid, note)
        except Exception as e:
            write_log([f"{now:%F}", f"{now:%H:%M}", d.name, "thread_error", "", str(e)[:150].replace("\n", " ")])
            rows.append({"item": d.name, "status": "thread_error"})
            print("스레드 실패:", str(e)[:200])


def main():
    now = tp.now_kst(); mode = os.environ.get("MODE", "auto").strip()
    rows = read_log()
    if "--check" in sys.argv:
        for at, d, meta in items():
            posted, expired, errs = state(rows, d.name)
            bad = validate(d, meta)
            print(f"{d.name} · 예약 {at:%m/%d %H:%M} · {'발행됨' if posted else '만료' if expired else f'오류{errs}회' if errs else '대기'} · {'문제: ' + ' / '.join(bad) if bad else '검사 통과'}")
        return
    due = pick_due(now, rows)
    if "--due" in sys.argv:
        print(due[1].name if due else ""); return
    if not due:
        if mode == "auto":
            do_threads(now, rows)       # 지난번 스레드 실패분 재시도
        print("아직 올릴 때가 아니에요"); return
    at, d, meta = due
    bad = validate(d, meta)
    print(f"KST {now:%F %H:%M} · {d.name} (예약 {at:%H:%M}) · {meta.get('title', '')}")
    if bad:
        write_log([f"{now:%F}", f"{now:%H:%M}", d.name, "error", "", ("검사 실패: " + " / ".join(bad))[:150]])
        sys.exit("올리기 전 검사 실패: " + " / ".join(bad))
    if mode == "dry":
        print("dry: 검사 통과, 올리지 않음\n", meta["caption"]); return
    token, uid = os.environ.get("CHUNCHEON_IG_TOKEN", ""), os.environ.get("CHUNCHEON_IG_USER_ID", "")
    if not (token and uid):
        sys.exit("CHUNCHEON_IG_TOKEN / CHUNCHEON_IG_USER_ID 가 없어요")
    try:
        pid, note = post(d, meta, token, uid)
        write_log([f"{now:%F}", f"{now:%H:%M}", d.name, "posted", pid, note])
        for f in ("reel.mp4", "cover.jpg"):      # 올린 뒤 큰 파일은 지워 대기함을 가볍게(meta 는 기록용으로 남김)
            (d / f).unlink(missing_ok=True)
        print("릴스 발행 완료", pid, note)
        if mode != "dry":
            do_threads(now, read_log())
    except Exception as e:
        write_log([f"{now:%F}", f"{now:%H:%M}", d.name, "error", "", str(e)[:150].replace("\n", " ")])
        print("실패:", e); sys.exit(1)


if __name__ == "__main__":
    main()
