#!/usr/bin/env python3
"""
예약 실행 중복 방지 (예약이 가끔 빠지는 GitHub 특성을 보완)

하루를 3시간 칸(0·3·6·9·12·15·18·21시)으로 나누고, 그 칸 안에서 이미 글이 발행됐으면 건너뛴다.
예약 실행이 매시 두 번 걸려 있어도, 칸마다 첫 실행만 발행하고 나머지는 여기서 멈춘다.
수동 실행(Run workflow)이나 run-now.txt 는 이 검사를 받지 않는다.

결과는 GITHUB_OUTPUT 의 skip=true/false, slot_first=1/0 으로 알린다.
칸을 건너뛰어 오늘 몫보다 적게 올렸다면, 이후 실행에서 (직전 발행 90분 후부터) 한 편씩 따라잡는다.
환경변수 FAKE_NOW="YYYY-MM-DD HH:MM" 로 시각을 바꿔 시험할 수 있다 (한국시간).
"""
import csv
import datetime as dt
import os
import sys
from pathlib import Path

KST = dt.timezone(dt.timedelta(hours=9))
LOG = Path(__file__).resolve().parent.parent / "log.csv"


CATCHUP_GAP_MIN = 90   # 따라잡기 발행은 직전 발행에서 이 시간(분) 이상 지났을 때만


def _pubs(rows):
    out = []
    for r in rows:
        try:
            t = dt.datetime.strptime(r["time_kst"], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        except (KeyError, ValueError):
            continue
        if r.get("status") == "publish":
            out.append(t)
    return out


def decide(now: dt.datetime, event: str, rows) -> tuple:
    """(건너뛸지, 이유, 칸 첫 발행인지). 칸 첫 발행일 때만 인스타 게시를 허용한다."""
    if event != "schedule":
        return False, f"수동/직접 실행({event}) → 검사 없이 진행", True
    pubs = _pubs(rows)
    start = now.replace(hour=now.hour - now.hour % 3, minute=0, second=0, microsecond=0)
    in_slot = [t for t in pubs if t >= start]
    if not in_slot:
        return False, f"{start:%H시} 칸에 발행 기록 없음 → 발행 진행", True
    # 이 칸은 이미 발행됨. 그래도 오늘 몫(칸 시작 수)보다 적게 올렸다면 따라잡는다 (예약이 빠졌던 경우).
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    done = sum(1 for t in pubs if t >= day0)
    expected = now.hour // 3 + 1
    last = max(pubs)
    gap = (now - last).total_seconds() / 60
    if done < expected and gap >= CATCHUP_GAP_MIN:
        return False, f"오늘 몫 {expected}편 중 {done}편 → 따라잡기 발행 (직전 발행 {int(gap)}분 전)", False
    if done < expected:
        return True, f"오늘 몫 {expected}편 중 {done}편이지만 직전 발행이 {int(gap)}분 전 → 잠시 후 따라잡기", False
    return True, f"{start:%H시} 칸에 이미 발행됨({last:%Y-%m-%d %H:%M}) → 건너뜀", False


def main():
    fake = os.environ.get("FAKE_NOW")
    now = dt.datetime.strptime(fake, "%Y-%m-%d %H:%M").replace(tzinfo=KST) if fake else dt.datetime.now(KST)
    event = os.environ.get("GITHUB_EVENT_NAME", "schedule" if fake else "")
    rows = list(csv.DictReader(LOG.open(encoding="utf-8"))) if LOG.exists() else []
    skip, why, first = decide(now, event, rows)
    print(("⏭️ " if skip else "▶️ ") + why)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"skip={'true' if skip else 'false'}\n")
            f.write(f"slot_first={'1' if first else '0'}\n")


if __name__ == "__main__":
    main()
