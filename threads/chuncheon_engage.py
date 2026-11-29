"""춘천시민 댓글 자동 답글 (인스타 @chuncheon_simin + 스레드 @chuncheon_simin).
최근 DAYS(기본 3)일 안에 올린 우리 게시물의 댓글을 읽고, 아직 답하지 않은 댓글에 대댓글을 단다.
- 질문·링크·광고성 댓글은 자동으로 답하지 않고 '수동확인'으로 기록만 한다(잘못된 안내 방지).
- 한 번에 MAX_REPLIES 개까지, 답글 사이 간격을 두고, 같은 문구가 연속되지 않게 돌려 쓴다.
- 기록: q/engage_log.csv (ts,platform,comment_id,user,status,note)  /  MODE=dry 면 달지 않고 보여만 준다.
환경변수: CHUNCHEON_IG_TOKEN, CHUNCHEON_THREADS_TOKEN, QDIR, DAYS, MAX_REPLIES, MODE(auto|dry|probe)
"""
import csv, datetime as dt, os, random, re, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import threads_post as tp

IAPI = "https://graph.instagram.com/v21.0"
TAPI = "https://graph.threads.net/v1.0"
QDIR = Path(os.environ.get("QDIR", HERE.parent / "q"))
LOG = QDIR / "engage_log.csv"
DAYS = float(os.environ.get("DAYS", "3"))
MAX_REPLIES = int(os.environ.get("MAX_REPLIES", "8"))
MODE = os.environ.get("MODE", "auto")
GAP = 25
PERM_SUSPECT = False

THANKS = [
    "댓글 감사해요! 앞으로도 춘천 소식 부지런히 전할게요 😊",
    "봐주셔서 감사해요! 춘천시민이 계속 소식 챙길게요 🙌",
    "응원 감사합니다! 우리 동네 소식 더 알차게 전해드릴게요 😀",
    "따뜻한 댓글 감사해요! 춘천 이야기 계속 올릴게요 🍀",
    "관심 가져주셔서 감사해요! 다음 소식도 기대해 주세요 😊",
    "댓글 남겨주셔서 힘이 나요! 춘천 소식 계속 이어갈게요 🙏",
]
QUESTION = re.compile(r"\?|？|언제|어디|얼마|어떻게|몇|가능|문의|알려\s?주|링크|주소|전화|번호|신청|왜|인가요|나요|까요|요\s*$")
SPAM = re.compile(r"https?://|www\.|\.com|\.kr|오픈채팅|카톡|텔레그램|DM|디엠|팔로워|맞팔|선팔|재택|부업|투자|수익|대출|무료\s?체험|광고|협찬|문의\s?주세요")


def read_log():
    if not LOG.exists():
        return []
    with open(LOG, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_log(row):
    new = not LOG.exists()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["ts", "platform", "comment_id", "user", "status", "note"])
        w.writerow(row)


def classify(text):
    t = (text or "").strip()
    if SPAM.search(t):
        return "manual", "광고·링크 의심"
    if QUESTION.search(t):
        return "manual", "질문·요청 → 직접 답변 필요"
    return "reply", ""


def pick_reply(last):
    pool = [x for x in THANKS if x != last] or THANKS
    return random.choice(pool)


def since_ok(ts, cutoff):
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00").replace("+0000", "+00:00")) >= cutoff
    except Exception:
        return True


def ig_comments(token, cutoff):
    me = tp.call("GET", f"{IAPI}/me", {"fields": "username", "access_token": token}).get("username", "")
    media = tp.call("GET", f"{IAPI}/me/media", {"fields": "id,timestamp,permalink,comments_count", "limit": 40, "access_token": token}).get("data", [])
    out = []
    print(f"  [instagram] 게시물 {len(media)}개 조회, 계정 {me}")
    for m in media:
        if not since_ok(m["timestamp"], cutoff):
            continue
        d = tp.call("GET", f"{IAPI}/{m['id']}/comments", {"fields": "id,text,username,timestamp,replies{id,username}", "limit": 50, "access_token": token})
        print(f"  [instagram] {m.get('permalink','')} 표시댓글수={m.get('comments_count')} 실제조회={len(d.get('data', []))}")
        if (m.get("comments_count") or 0) > 0 and not d.get("data"):
            global PERM_SUSPECT
            PERM_SUSPECT = True
        for c in d.get("data", []):
            mine = any((r.get("username") == me) for r in (c.get("replies") or {}).get("data", []))
            out.append(dict(id=c["id"], user=c.get("username", ""), text=c.get("text", ""), answered=mine or c.get("username") == me, post=m.get("permalink", "")))
    return out


def th_comments(token, cutoff):
    me = tp.call("GET", f"{TAPI}/me", {"fields": "username", "access_token": token}).get("username", "")
    since = int(cutoff.timestamp())
    posts = tp.call("GET", f"{TAPI}/me/threads", {"fields": "id,timestamp,permalink", "since": since, "limit": 50, "access_token": token}).get("data", [])
    out = []
    for p in posts:
        d = tp.call("GET", f"{TAPI}/{p['id']}/conversation", {"fields": "id,text,username,timestamp,replied_to{id}", "access_token": token}).get("data", [])
        mine_to = {((x.get("replied_to") or {}).get("id")) for x in d if x.get("username") == me}
        for c in d:
            if c.get("username") == me:
                continue
            parent = (c.get("replied_to") or {}).get("id")
            if parent != p["id"]:      # 우리 글 바로 아래 댓글만(대화 속 대화는 건드리지 않음)
                continue
            out.append(dict(id=c["id"], user=c.get("username", ""), text=c.get("text", ""), answered=c["id"] in mine_to, post=p.get("permalink", "")))
    return out


def reply_ig(token, cid, text):
    return tp.call("POST", f"{IAPI}/{cid}/replies", {"message": text, "access_token": token}).get("id", "")


def reply_th(token, cid, text):
    c = tp.call("POST", f"{TAPI}/me/threads", {"media_type": "TEXT", "text": text, "reply_to_id": cid, "access_token": token})["id"]
    tp.wait(c, token); time.sleep(3)
    return tp.call("POST", f"{TAPI}/me/threads_publish", {"creation_id": c, "access_token": token}).get("id", "")


def main():
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=DAYS)
    itok, ttok = os.environ.get("CHUNCHEON_IG_TOKEN", ""), os.environ.get("CHUNCHEON_THREADS_TOKEN", "")
    seen = {(r["platform"], r["comment_id"]) for r in read_log()}
    sent, last, now = 0, "", tp.now_kst()
    for plat, tok, fetch, send in (("instagram", itok, ig_comments, reply_ig), ("threads", ttok, th_comments, reply_th)):
        if not tok:
            print(f"[{plat}] 토큰 없음 → 건너뜀"); continue
        try:
            cs = fetch(tok, cutoff)
        except Exception as e:
            print(f"[{plat}] 댓글 읽기 실패: {e}"); write_log([f"{now:%F %H:%M}", plat, "", "", "read_error", str(e)[:150]]); continue
        todo = [c for c in cs if not c["answered"] and (plat, c["id"]) not in seen]
        print(f"[{plat}] 최근 {DAYS:g}일 댓글 {len(cs)}개 · 답 안 한 것 {len(todo)}개")
        if MODE == "probe":
            continue
        for c in todo:
            kind, why = classify(c["text"])
            if kind == "manual":
                print(f"  수동확인 @{c['user']}: {c['text'][:40]!r} ({why})")
                write_log([f"{now:%F %H:%M}", plat, c["id"], c["user"], "manual", f"{why} | {c['text'][:60]}"]); continue
            if sent >= MAX_REPLIES:
                print("  이번 회차 한도 도달, 나머지는 다음에"); break
            msg = pick_reply(last)
            if MODE == "dry":
                print(f"  dry: @{c['user']} {c['text'][:40]!r} → {msg}"); continue
            try:
                rid = send(tok, c["id"], msg); last = msg; sent += 1
                write_log([f"{now:%F %H:%M}", plat, c["id"], c["user"], "replied", rid])
                print(f"  답글 완료 @{c['user']}")
            except Exception as e:
                write_log([f"{now:%F %H:%M}", plat, c["id"], c["user"], "error", str(e)[:150]])
                print("  답글 실패:", str(e)[:160])
            time.sleep(GAP)
    if PERM_SUSPECT:
        print("※ 인스타: 댓글이 있다고 나오는데 내용을 못 읽음 → 토큰에 instagram_business_manage_comments 권한이 없을 가능성")
        write_log([f"{now:%F %H:%M}", "instagram", "", "", "perm_suspect", "댓글 수는 있는데 조회 결과 비어 있음(권한 의심)"])
    print(f"끝 · 답글 {sent}개")


if __name__ == "__main__":
    main()
