"""춘천시민 릴스를 대기함(q/queue)에 넣는다. 아침 제작 작업이 영상을 만든 뒤 호출한다.
사용: python threads/chuncheon_enqueue.py --video 01_xxx.mp4 --cover 01_cover.jpg --caption caption.txt --at 2026-11-11T08:00 --title "제목" [--qdir q]
- 영상은 3~4MB 대(crf 26 안팎)로 다시 인코딩해 저장소가 불어나지 않게 한다(ffmpeg 필요, 없으면 그대로 복사).
- 캡션 파일은 인스타용 최종 캡션(본문+해시태그)이며 'AI 연출' 문구는 넣지 않는다.
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True); ap.add_argument("--cover", required=True); ap.add_argument("--caption", required=True)
ap.add_argument("--at", required=True, help="한국시간 YYYY-MM-DDTHH:MM"); ap.add_argument("--title", default="")
ap.add_argument("--thread", default="", help="스레드 본문 텍스트 파일(선택). 링크 없이, 릴스 주소는 첫 댓글로 자동")
ap.add_argument("--qdir", default=str(Path(__file__).resolve().parent.parent / "q"))
a = ap.parse_args()
slug = re.sub(r"[^0-9A-Za-z가-힣]+", "-", a.title or Path(a.video).stem).strip("-")[:24] or "reel"
d = Path(a.qdir) / "queue" / f"{a.at.replace(':', '').replace('T', '_')}_{slug}"
d.mkdir(parents=True, exist_ok=True)
try:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-c:v", "libx264", "-crf", "26", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(d / "reel.mp4")], check=True)
except (FileNotFoundError, subprocess.CalledProcessError):
    shutil.copyfile(a.video, d / "reel.mp4")
shutil.copyfile(a.cover, d / "cover.jpg")
cap = Path(a.caption).read_text(encoding="utf-8").strip()
meta = {"publish_at": a.at, "caption": cap, "title": a.title}
if a.thread:
    meta["thread"] = Path(a.thread).read_text(encoding="utf-8").strip()
(d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
print("대기함에 넣음:", d, f'({(d / "reel.mp4").stat().st_size // 1024} KB)')
