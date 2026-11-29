"""RUN42195 인스타그램 자동 발행 — Threads와 똑같은 카드(A/B/C)를 같은 시간대에 올린다.
카드 만들기·발행 시각 판단·임시 호스팅은 threads_post.py 것을 그대로 쓰고, API 호출과 기록(ig_log.csv)만 인스타용이다.

인스타가 Threads와 다른 점
- 본문(caption) 최대 2,200자, 본문 링크는 눌리지 않음 → 링크는 첫 댓글에 글자로 남긴다(link_attachment 없음).
- 컨테이너 상태 필드가 status 가 아니라 status_code.
- 해시태그가 노출에 더 영향 → Threads 문구에서 해시태그 줄만 인스타용으로 바꾼다.

환경변수: RUN_IG_TOKEN, RUN_IG_USER_ID (필수, 실제 발행 시)
  MODE=auto|A|B|C (기본 auto), DRY_RUN=1 (카드만 만들고 올리지 않음), NOW=YYYY-MM-DDTHH:MM (테스트용 KST 시각)
"""
import csv, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import threads_post as tp

API = "https://graph.instagram.com/v21.0"
LOG = HERE / "ig_log.csv"
HASHTAGS = {
    "A": "#마라톤 #마라톤대회 #마라톤일정 #러닝 #런린이 #러닝크루 #하프마라톤 #풀코스 #RUN42195",
    "B": "#마라톤 #러닝 #러닝팁 #런린이 #러닝크루 #마라톤준비 #러닝일상 #RUN42195",
    "C": "#마라톤 #마라톤대회 #러닝 #런린이 #러닝크루 #러닝스타그램 #RUN42195",
}


# ---------- 로그 (threads/log.csv 와 같은 형식, 파일만 다름) ----------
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


# ---------- 문구 ----------
def ig_caption(kind, text):
    """Threads 본문의 마지막 해시태그 줄을 인스타용으로 바꾼다. 나머지는 그대로."""
    lines = text.rstrip().split("\n")
    if lines and lines[-1].lstrip().startswith("#"):
        lines = lines[:-1]
    body = "\n".join(lines).replace("댓글에서 확인하세요", "댓글·프로필 링크에서 확인하세요")
    return (body.rstrip() + "\n.\n" + HASHTAGS[kind])[:2200]


# ---------- Instagram API ----------
def wait(cid, token, tries=30):
    for _ in range(tries):
        st = tp.call("GET", f"{API}/{cid}", {"fields": "status_code", "access_token": token}).get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"컨테이너 {cid} 상태 {st}")
        time.sleep(3)
    raise RuntimeError(f"컨테이너 {cid} 준비 시간 초과")


def create(uid, params, tries=6):
    """이미지 가져오기는 가끔 일시적으로 실패하므로(2207xxx) 몇 번 다시 시도한다."""
    for i in range(tries):
        try:
            return tp.call("POST", f"{API}/{uid}/media", params)["id"]
        except RuntimeError as e:
            if i == tries - 1 or "2207" not in str(e):
                raise
            print(f"  (이미지 가져오기 재시도 {i + 1})")
            time.sleep(10 * (i + 1))


def post_carousel(pngs, caption, comment, token, uid):
    ids = []
    for p in pngs:
        url = tp.host_temp(p)
        time.sleep(6)   # 연달아 가져가면 메타 쪽이 막는 경우가 있어 간격을 둔다
        ids.append(create(uid, {"image_url": url, "is_carousel_item": "true", "access_token": token}))
    for c in ids:
        wait(c, token)
    car = create(uid, {"media_type": "CAROUSEL", "children": ",".join(ids), "caption": caption, "access_token": token})
    wait(car, token)
    time.sleep(3)
    pid = tp.call("POST", f"{API}/{uid}/media_publish", {"creation_id": car, "access_token": token})["id"]
    if comment:
        try:   # 본글은 이미 올라갔으니 댓글 실패는 기록만 한다(중복 발행 방지)
            time.sleep(5)
            tp.call("POST", f"{API}/{pid}/comments", {"message": comment[:2200], "access_token": token})
        except Exception as e:
            print("  (댓글 실패)", str(e)[:200])
            return pid, "comment_failed"
    return pid, ""


def main():
    now = tp.now_kst()
    today = now.date()
    mode = os.environ.get("MODE", "auto").strip()
    dry = os.environ.get("DRY_RUN") == "1"
    rows = read_log()
    kinds = tp.due_kinds(now, rows) if mode == "auto" else [k for k in mode.split(",") if k in "ABC"]
    token, uid = os.environ.get("RUN_IG_TOKEN", ""), os.environ.get("RUN_IG_USER_ID", "")
    if "--whoami" in sys.argv:   # 토큰 확인용(계정 이름만 출력)
        me = tp.call("GET", f"{API}/me", {"fields": "user_id,username,account_type", "access_token": token})
        print(f"토큰 확인 OK · 계정: {me.get('username')} ({me.get('account_type')}) · user_id 일치: {str(me.get('user_id')) == uid}")
        lim = tp.call("GET", f"{API}/{uid}/content_publishing_limit", {"fields": "quota_usage", "access_token": token})
        print("게시 권한 OK · 24시간 사용량:", lim.get("data", [{}])[0].get("quota_usage"))
        return
    if "--due" in sys.argv:
        print(",".join(kinds))
        return
    print(f"KST {now:%F %H:%M} · 실행할 카드: {kinds or '없음'}")
    if kinds and not dry and not (token and uid):
        sys.exit("RUN_IG_TOKEN / RUN_IG_USER_ID 가 없어요")
    failed = False
    for kind in kinds:
        out = HERE / "out" / f"{today:%Y%m%d}_{kind}_ig"
        res = tp.build(kind, today, out)
        if res is None:
            print(f"[{kind}] 올릴 대회가 없어서 건너뜀")
            if not dry:
                write_log([today, f"{now:%H:%M}", kind, "skipped", "", "no races"])
            continue
        htmls, text, reply = res
        caption, comment = ig_caption(kind, text), reply["text"]
        import cards
        pngs = cards.render_sync(htmls, str(out), kind + "_")
        print(f"[{kind}] 카드 {len(pngs)}장 생성 → {out}")
        if dry:
            print(caption, "\n--- 첫 댓글 ---\n", comment)
            continue
        try:
            pid, note = post_carousel(pngs, caption, comment, token, uid)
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
