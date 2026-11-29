"""run-42195.com 대회 데이터(assets/js/data.js)에서 '아직 글이 없는 대회'를 날짜 가까운 순으로 뽑는다.

사용: python3 marathon/tools/candidates.py [개수=25] [앞으로 며칠=75]
- 오늘+3일 이후에 열리는 대회만(글이 공개될 때까지 며칠 걸리므로).
- marathon/published, marathon/queue 의 글에 race_id 가 이미 있으면 제외.
출력: 날짜 | 지역 | 대회명 | 종목 | 참가비 | 신청기간 | 신청주소 | id=r000
글 머리말에는 race_id 를 꼭 적는다(중복 방지 + run-42195.com 대회 페이지 버튼 주소에 쓴다).
"""
import datetime as dt
import glob
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://run-42195.com/assets/js/data.js"
REGION = {"seoul": "서울", "incheon": "인천", "gyeonggi": "경기", "gangwon": "강원", "chungcheong": "충청",
          "jeolla": "전라", "gyeongsang": "경상", "busan": "부산", "jeju": "제주"}


def load():
    try:
        js = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode()
    except Exception:  # noqa: BLE001
        js = subprocess.run(["curl", "-s", "-L", URL], capture_output=True, text=True, timeout=90).stdout
    body = js[js.index("const RACES"):]
    races = []
    for blk in re.split(r"\n  \{\n", body)[1:]:
        g = lambda k: (re.search(rf'^\s*{k}:\s*"([^"]*)"', blk, re.M) or [None, ""])[1]
        n = re.search(r"^\s*price:\s*(\d+|null)", blk, re.M)
        ap = re.search(r'applyPeriod:\s*\{\s*start:\s*"([^"]*)",\s*end:\s*"([^"]*)"', blk)
        cs = re.search(r"courses:\s*\[(.*?)\]", blk)
        if g("id"):
            races.append({"id": g("id"), "title": g("title"), "region": g("region"), "date": g("date"),
                          "location": g("location"), "price": n.group(1) if n else "null",
                          "courses": re.findall(r'"([^"]+)"', cs.group(1)) if cs else [],
                          "applyUrl": g("applyUrl"), "apply": f"{ap.group(1)}~{ap.group(2)}" if ap else "",
                          "description": g("description")})
    return races


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 75
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    have = ""
    for p in glob.glob(str(ROOT / "marathon/published/*.html")) + glob.glob(str(ROOT / "marathon/queue/*.html")):
        have += " ".join(l for l in open(p, encoding="utf-8").read(1500).splitlines() if l.startswith("race_id:"))
    out = []
    for r in load():
        try:
            d = dt.date.fromisoformat(r["date"])
        except ValueError:
            continue
        if d < today + dt.timedelta(days=3) or d > today + dt.timedelta(days=days) or f"race_id: {r['id']}" in have:
            continue
        out.append((d, r))
    out.sort(key=lambda t: (t[0], t[1]["title"]))
    print(f"오늘 {today} · 글 없는 대회 {len(out)}곳 (가까운 순)")
    for d, r in out[:n]:
        price = "미공개" if r["price"] == "null" else f'{int(r["price"]):,}원'
        print(f'{r["date"]} | {REGION.get(r["region"], r["region"])} | {r["title"]} | {"/".join(r["courses"])} | {price} | '
              f'신청 {r["apply"] or "?"} | {r["applyUrl"]} | id={r["id"]}')


main()
