"""기존 릴스 중 기간 임박 건을 시간 맞춰 스레드로 발행 (본문 + 첫 댓글에 릴스 개별 링크).
threads_extra/queue.json (when=KST ISO, match=릴스 캡션 일부) / done.json (상태)."""
import os, sys, json, time, re, datetime, urllib.request, urllib.parse
PROFILE = "https://www.instagram.com/chuncheon_simin/"
TAPI = "https://graph.threads.net/v1.0"
IAPI = "https://graph.instagram.com/v21.0"
MAX_LATE_H = 12
D = os.path.join(os.path.dirname(__file__), "..", "threads_extra")
Q, DN = os.path.join(D, "queue.json"), os.path.join(D, "done.json")

def call(m, url, p=None):
    d = urllib.parse.urlencode(p).encode() if p else None
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, data=d, method=m), timeout=60))
    except urllib.error.HTTPError as e:
        print("ERR", e.read().decode()[:300]); raise

def validate(it):
    t = it["text"]; bad = []
    if len(t) > 500: bad.append("500자 초과")
    if re.search(r"https?://|www\.", t): bad.append("링크 포함")
    if len(re.findall(r"#\S+", t)) > 3: bad.append("해시태그 3개 초과")
    if "AI로 제작" in t: bad.append("AI 문구")
    return bad

def find_link(match, itoken):
    url = f"{IAPI}/me/media?fields=caption,permalink&limit=50&access_token={itoken}"
    for _ in range(3):
        d = call("GET", url)
        for m in d.get("data", []):
            if match in (m.get("caption") or ""):
                return m["permalink"]
        url = d.get("paging", {}).get("next")
        if not url: break
    return None

def pub(text, token, reply_to=None, link=None):
    p = {"media_type": "TEXT", "text": text[:500], "access_token": token}
    if reply_to: p["reply_to_id"] = reply_to
    if link: p["link_attachment"] = link
    c = call("POST", f"{TAPI}/me/threads", p)["id"]; time.sleep(5)
    return call("POST", f"{TAPI}/me/threads_publish", {"creation_id": c, "access_token": token})["id"]

def main():
    q = json.load(open(Q, encoding="utf-8")); done = json.load(open(DN, encoding="utf-8"))
    for it in q:
        b = validate(it)
        if b: print("검증 실패", it["id"], b); sys.exit(1)
    if "--validate" in sys.argv: print("검증 OK", len(q)); return
    tt = os.environ.get("CHUNCHEON_THREADS_TOKEN")
    if not tt: print("토큰 없음"); return
    now = datetime.datetime.now(datetime.timezone.utc)
    for it in q:
        if it.get("hold"): continue
        st = done.get(it["id"], {})
        if st.get("reply"): continue
        when = datetime.datetime.fromisoformat(it["when"])
        if now < when: continue
        if (now - when).total_seconds() > MAX_LATE_H * 3600 and not st.get("body"):
            done[it["id"]] = {"skipped": "너무 늦음"}; print("건너뜀", it["id"]); continue
        link = PROFILE
        try:
            if not st.get("body"):
                st["body"] = pub(it["text"], tt); done[it["id"]] = st; print("본문 OK", it["id"], st["body"])
                json.dump(done, open(DN, "w", encoding="utf-8"), ensure_ascii=False, indent=1); time.sleep(3)
            rt = "▶ 자세한 영상은 인스타에서 볼 수 있음\n" + link
            try:
                st["reply"] = pub(rt, tt, reply_to=st["body"], link=link)
            except Exception as e:
                print("카드 첨부 실패, 링크 텍스트만으로 재시도:", e)
                st["reply"] = pub(rt, tt, reply_to=st["body"])
            st["link"] = link; done[it["id"]] = st; print("댓글 OK", it["id"], link)
        except Exception as e:
            print("실패", it["id"], e)
        json.dump(done, open(DN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        break  # 한 회차에 1건만

if __name__ == "__main__":
    main()
