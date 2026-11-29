"""축제 캘린더(fc.qjawnsl112.com)에서 '아직 글이 없는 확정 축제'를 날짜 가까운 순으로 뽑는다.

사용: python3 festival/tools/candidates.py [개수=25]
- 캘린더에 status=confirmed 로 들어 있고, 오늘 이후에 끝나는 축제만.
- festival/published, festival/queue 의 글(keyword·title)에 이미 이름이 나오면 제외.
- 대학 축제, 한 달 넘게 이어지는 상설 행사는 제외.
"""
import datetime as dt
import glob
import json
import re
import ssl
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://fc.qjawnsl112.com/"


def load():
    try:
        html = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode()
    except Exception:
        html = subprocess.run(["curl", "-s", "-L", URL], capture_output=True, text=True, timeout=90).stdout
    m = re.search(r'<script id="fest-data" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))["fests"]


def norm(s):
    return re.sub(r"[\s·,.:()\[\]\-_/]|제?\d+회|20\d\d", "", s)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    have = ""
    for p in glob.glob(str(ROOT / "festival/published/*.html")) + glob.glob(str(ROOT / "festival/queue/*.html")):
        head = open(p, encoding="utf-8").read(1800)
        have += norm(" ".join(l for l in head.splitlines() if l.startswith(("title:", "keyword:", "slug:"))))
    out = []
    for e in load():
        if e.get("status") != "confirmed" or "대학" in e["name"]:
            continue
        s, en = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
        if en < today + dt.timedelta(days=3) or (en - s).days > 30 or s > today + dt.timedelta(days=75):
            continue
        key = norm(e["name"])
        if len(key) >= 3 and key in have:
            continue
        out.append((max(s, today), s, e))
    out.sort(key=lambda t: (t[0], t[2]["name"]))
    print(f"오늘 {today} · 글 없는 확정 축제 {len(out)}곳 (가까운 순)")
    for _, s, e in out[:n]:
        print(f'{e["start"]}~{e["end"]} | {e["region"]} {e["city"]} | {e["name"]} | {e["category"]} | {e.get("fee","")} | id={e["id"]}')


main()
