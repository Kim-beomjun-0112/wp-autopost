# 춘천시민 인스타 릴스 자동 발행

- 발행기: `threads/chuncheon_ig.py` / 워크플로: `.github/workflows/chuncheon_reel.yml` (30분마다, 올릴 차례일 때만 동작)
- 대기함은 **브랜치 `chuncheon-queue`** 에 있다(영상 파일이 main 기록을 불리지 않게 분리). 구조:
  - `queue/<YYYY-MM-DD_HHMM_제목>/reel.mp4, cover.jpg, meta.json`
  - `ig_log.csv` (발행 기록: posted / error / expired)
- 영상 넣기: `python threads/chuncheon_enqueue.py --video ... --cover ... --caption ... --at 2026-11-11T08:00 --title "제목" --qdir q`
  (q = chuncheon-queue 브랜치를 체크아웃한 폴더. 넣은 뒤 그 폴더에서 commit + push)
- 필요한 시크릿: `CHUNCHEON_IG_TOKEN`, `CHUNCHEON_IG_USER_ID` (토큰은 `sns_token_refresh.yml` 이 격주로 연장)
- 규칙: 영상은 세로 9:16 / 커버 필수 / 캡션에 AI 연출 문구 없음 / AI 표시(is_ai_generated)는 API 로 켬 / 앞 영상과 200분 이상 간격 / 약속 시각보다 10시간 넘게 늦으면 '만료'
- 수동 점검: Actions → 춘천시민 인스타 릴스 발행 → Run workflow → mode = check(대기함 점검) 또는 dry(검사만)

## 스레드 연동 (@춘천시민 스레드)
- 대기함 `meta.json` 에 `"thread"`(스레드 본문)가 있으면, 릴스 발행 직후 스레드에 본문을 올리고 **첫 댓글에 그 릴스 주소**(인스타 permalink)를 단다.
- 넣을 때: `chuncheon_enqueue.py ... --thread /tmp/thNN.txt` (본문은 링크 없이, 음슴체, 첫 줄 후킹, 해시태그 3개 이하, 500자 이하 — 위반하면 발행 전 검사에서 멈춤)
- 필요한 시크릿: `CHUNCHEON_THREADS_TOKEN` (없으면 스레드만 건너뛰고 릴스는 정상 발행). `sns_token_refresh.yml` 이 같이 연장한다.
- 스레드가 실패하면 릴스 발행 후 8시간 안에 30분마다 재시도(최대 3회). 본문이 올라간 뒤 댓글만 실패하면 본문은 다시 올리지 않는다(기록에 '댓글 실패').
- 기록: `ig_log.csv` 에 `thread_posted` / `thread_error`
