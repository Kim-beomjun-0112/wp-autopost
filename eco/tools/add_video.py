#!/usr/bin/env python3
"""그날 eco 글 맨 위에 '출근 전 1분 경제' 쇼츠 영상을 넣는다. 여러 번 실행해도 안전(같은 표시 블록을 교체).

입력: eco/videos/YYYY-MM-DD.json  {"date": "YYYY-MM-DD", "video_id": "...", "title": "..."}
  python eco/tools/add_video.py            # eco/videos 의 모든 파일 중 아직 반영 안 된 것
  python eco/tools/add_video.py --dry-run  # 무엇을 바꿀지만 출력
반영 결과는 같은 json 의 "applied" 에 기록한다.
"""
import html, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HERE = Path(__file__).resolve().parents[1]
VIDEOS, RESULT = HERE / "videos", HERE / "result"
START, END = "<!-- eco-shorts:start -->", "<!-- eco-shorts:end -->"
END_TAG = '<span class="eco-shorts-end"></span>'
BLOCK_RE = re.compile(r'<div class="eco-shorts"[^>]*>.*?' + re.escape(END_TAG) + r"</div>\n*", re.S)
MID_RE = re.compile(r'<div class="eco-shorts"[^>]*>' + re.escape(START) + r".*?" + re.escape(END) + r"</div>\n*", re.S)
OLD_RE = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n*", re.S)  # 첫 버전(표시가 문단 밖에 있던 형식)
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def block(vid, title):
    """한 줄짜리 블록(줄바꿈·HTML 주석 없음): 워드프레스 자동 문단(wpautop)과 '첫 문단 뒤 광고'가 영상 위로 끼지 않게."""
    t = html.escape(title or "출근 전 1분 경제")
    return (
        '<div class="eco-shorts" style="max-width:340px;margin:0 auto 28px;">'
        '<div style="position:relative;padding-top:177.78%;border-radius:16px;overflow:hidden;background:#000;">'
        f'<iframe src="https://www.youtube.com/embed/{vid}" title="{t}" loading="lazy" '
        'referrerpolicy="strict-origin-when-cross-origin" '
        'style="position:absolute;top:0;left:0;width:100%;height:100%;border:0;" '
        'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
        'allowfullscreen></iframe></div>'
        '<div style="text-align:center;font-size:15px;margin:10px 0 0;">🎬 오늘 경제, 1분 영상으로 보기 · '
        f'<a href="https://youtube.com/shorts/{vid}" target="_blank" rel="noopener">유튜브에서 보기</a></div>'
        f'{END_TAG}</div>\n\n'
    )


def strip_manual(raw, vid):
    """사람이 직접 붙여 넣은 같은 영상(임베드 블록·문단·주소 한 줄)을 지운다. 양식 블록만 남기기 위해."""
    n = 0
    v = re.escape(vid)
    pats = [
        re.compile(r"<!-- wp:embed\b[^>]*-->.*?<!-- /wp:embed -->\n*", re.S),
        re.compile(r"<figure\b[^>]*>(?:(?!</figure>).)*?</figure>\n*", re.S),
        re.compile(r"<p\b[^>]*>(?:(?!</p>).){0,600}?</p>\n*", re.S),
        re.compile(r"^[^\n<]*https?://\S*youtu\S*" + v + r"\S*[^\n]*\n*", re.M),
    ]
    for p in pats:
        def rep(m):
            nonlocal n
            if vid in m.group(0):
                n += 1
                return ""
            return m.group(0)
        raw = p.sub(rep, raw)
    return raw, n


def main():
    dry = "--dry-run" in sys.argv
    files = sorted(VIDEOS.glob("*.json")) if VIDEOS.exists() else []
    todo = []
    for f in files:
        v = json.loads(f.read_text(encoding="utf-8"))
        if v.get("applied") == v.get("video_id"):
            continue
        if not ID_RE.match(v.get("video_id", "")):
            raise SystemExit(f"❌ {f.name}: video_id 형식이 이상합니다 ({v.get('video_id')})")
        res = RESULT / f"{v['date']}.json"
        if not res.exists():
            print(f"⏭️ {v['date']}: 아직 eco 글이 없어 건너뜀")
            continue
        todo.append((f, v, json.loads(res.read_text(encoding="utf-8"))))
    if not todo:
        print("반영할 영상 없음")
        return
    if dry:
        for f, v, r in todo:
            print(f"[dry-run] 글 {r['id']} ({r['link']}) 맨 위에 영상 {v['video_id']} 삽입")
        return
    from publish_eco import WP
    wp = WP()
    for f, v, r in todo:
        post = wp.req("GET", f"/wp/v2/posts/{r['id']}?context=edit")
        raw = OLD_RE.sub("", MID_RE.sub("", BLOCK_RE.sub("", post["content"]["raw"])))
        raw, n_user = strip_manual(raw, v["video_id"])
        if n_user:
            print(f"  손으로 넣은 같은 영상 {n_user}곳을 지우고 양식으로 바꿈")
        new = block(v["video_id"], v.get("title")) + raw.lstrip()
        wp.req("POST", f"/wp/v2/posts/{r['id']}", {"content": new})
        check = wp.req("GET", f"/wp/v2/posts/{r['id']}?context=edit")["content"]["raw"]
        if f"embed/{v['video_id']}" not in check:
            raise SystemExit(f"❌ 글 {r['id']}: 저장 후 영상 코드가 보이지 않습니다(iframe 이 걸러졌을 수 있음)")
        v["applied"] = v["video_id"]
        f.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"✅ 글 {r['id']} 맨 위에 영상 {v['video_id']} 넣음 · {r['link']}")


if __name__ == "__main__":
    main()
