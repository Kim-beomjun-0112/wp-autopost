# RUN42195 Threads·인스타 카드 자동 발행 — 인수인계

새 채팅에 이 문서를 붙여 넣고 시작하세요. (작성: 2026-10-27, 저장소 `Kim-beomjun-0112/wp-autopost`의 `threads/` 폴더)

## 한 줄 요약
Threads 계정 `run_42195dotcom`에 사진 카드 3장짜리 캐러셀을 매일 자동으로 올리는 장치예요. 코드·사진·워크플로는 모두 저장소에 올라가 있고, 토큰(`RUN_THREADS_TOKEN`)도 GitHub 시크릿에 등록돼 있어요. 시험 실행(dry)은 성공했고, **실제 첫 게시는 2026-10-28 08:30(KST) 이후 A 카드**예요(아직 한 번도 실제 게시 안 해봄).

## 카드 종류와 발행 규칙
| 카드 | 내용 | 발행 시각(KST) | 댓글 링크 |
|---|---|---|---|
| A 일정 | 7일 안에 열리는 대회 목록(최대 5곳 표시). 대회가 없으면 그날 건너뜀 | 매일 08:30 이후(20:00 전까지) | 대회별 워프 글(없으면 run-42195.com 대회 상세) |
| B 팁 | 대회 준비 팁 30종 로테이션(기준일 2026-10-28이 1번) | 매일 20:30 이후 | 주제에 맞는 워프 글(없으면 워프 메인) |
| C 브랜드 | "여러분은 그냥 뛰기만 하세요" 소개 | 토요일 12:00 이후, 주 1회 | https://run-42195.com/ |

- 사용자가 미리보기 없이 자동 발행해도 된다고 허락함.
- 프로필 링크는 run-42195.com 유지, 댓글은 마라톤 워프(marathon.happylife9004.com)로 보내는 방식으로 결정.

## 파일
- `threads/cards.py` — 카드 3장 렌더링(HTML→Playwright, 1080×1350). 사진 풀(주제별)에서 날짜 기반으로 돌려 씀.
- `threads/tips.py` — B 카드 30종(제목·목록·댓글 연결용 `kw` 키워드).
- `threads/threads_post.py` — 발행 본체. 대회 일정은 `marathon/queue`·`marathon/published`의 front-matter(`date_start`, `place`, `keyword`)와 `marathon/log.csv`(글 링크)에서 읽음. `--due`(지금 올릴 카드 확인), `--whoami`(토큰 확인) 옵션.
- `threads/photos/p001~p084.jpg` — Google Flow로 만든 러닝 사진 84장(워터마크 부분 잘라냄). 원본은 사용자 PC `다운로드\run42195-photos`.
- `threads/log.csv` — 발행 기록(date,time,kind,status,post_id,note). 이 기록으로 누락분을 보충함.
- `threads/instagram_post.py` — 인스타 발행 본체. 카드·시각 판단·임시 호스팅은 threads_post.py 것을 그대로 쓰고, API 호출(graph.instagram.com)과 기록(`threads/ig_log.csv`)만 다름. 본문 해시태그 줄만 인스타용으로 바꾸고 링크는 첫 댓글에 글자로 남김(인스타는 본문·댓글 링크가 눌리지 않으므로 프로필 링크가 중요).
- `.github/workflows/instagram_post.yml` — Threads 워크플로와 같은 구조, 10분 늦게(한국 08:15~21:55, 15·35·55분) 돌림. 수동 실행 mode 도 같음(dry 는 토큰·게시 권한 확인 포함, 결과 그림은 artifact `cards-instagram`). 시크릿 `RUN_IG_TOKEN`·`RUN_IG_USER_ID` 가 없으면 아무것도 안 하고 대기.
- `.github/workflows/sns_token_refresh.yml` — 매월 1·15일 인스타·Threads 토큰 60일 연장. 연장 후 토큰 문자열이 바뀌면 시크릿 `GH_PAT`(repo 권한 PAT)가 있을 때만 자동으로 덮어쓰고, 없으면 실패로 표시해 알려 줌.
- `.github/workflows/threads_post.yml` — 20분마다(한국 08:05~21:45) 확인. 수동 실행: Actions → "Threads 카드 발행" → mode = `auto` / `A`·`B`·`C`·`A,B` (즉시 발행) / `dry`(카드만 만들고 게시 안 함, 토큰 확인 포함, 결과 그림은 artifact `cards`).

## 동작 방식(알아둘 것)
- Threads는 공개 이미지 주소가 필요한데 저장소가 비공개라서 `litterbox.catbox.moe`(1시간 임시 호스팅)에 올려서 씀. 실패하면 재시도 후 오류 기록(같은 카드는 하루 3회까지만 재시도).
- 본글 게시 후 댓글이 실패하면 중복 게시를 막으려고 `posted`로 기록하고 note에 `reply_failed`를 남김.
- GitHub 도구 설치 단계에서 `playwright install --with-deps`는 멈춰서 쓰면 안 됨(현재는 `install chromium` + `install-deps`로 해결).
- Actions 로그 읽기 등은 `gh api`(REST)로 해야 함(GraphQL 막힘).

## 인스타 설정 순서 (아직 안 함)
1. 올릴 인스타 계정을 **프로페셔널(크리에이터/비즈니스) 계정**으로 전환.
2. Meta 개발자 페이지 → 기존 앱 "카드뉴스 자동화-IG"(예전 카드뉴스 때 만든 것, 없으면 새 앱 + Instagram 제품 추가) → Instagram → "Instagram 로그인으로 API 설정" → 해당 인스타 계정 추가(계정 연결) → **토큰 생성**. 권한은 `instagram_business_basic`, `instagram_business_content_publish`, `instagram_business_manage_comments` 세 개가 있어야 함(댓글 권한이 없으면 본글만 올라가고 `comment_failed` 로 기록됨).
3. 같은 화면의 **Instagram 계정 ID**(숫자)와 토큰을 GitHub 저장소 Settings → Secrets → `RUN_IG_USER_ID`, `RUN_IG_TOKEN` 에 저장(토큰은 채팅에 붙이지 않기).
4. Actions → "인스타 카드 발행" → mode = `dry` 실행 → 토큰 확인·게시 권한 OK 가 뜨면 자동 발행 시작(그 뒤로는 손댈 것 없음).
5. 첫 자동 발행 뒤 인스타 앱에서 캐러셀 3장·첫 댓글이 정상인지 확인.

## 토큰
- Threads: Meta 앱 "스레드 자동발행"(앱 ID 1608955054204015)에서 발급한 장기 토큰, 60일 만료. 인스타: 위 설정 순서대로 발급, 역시 60일 만료.
- 둘 다 `sns_token_refresh.yml` 이 2주마다 연장함. 연장 워크플로가 실패로 표시되면 새 토큰을 받아 시크릿(`RUN_THREADS_TOKEN` / `RUN_IG_TOKEN`)에 덮어쓰기.
- 토큰은 채팅에 붙여넣지 않기(시크릿에만).

## 남은 일 / 확인할 것
1. **첫 실제 게시 결과 확인**(10/28 아침 이후): `threads/log.csv`와 Actions 실행 결과 확인. 이미지 임시 호스팅·댓글 링크 카드가 정상인지 Threads에서 직접 확인.
2. 사진 풀이 주제와 안 맞는 경우 보강(예: "비 오는 날" 팁인데 비 사진 부족). 사진 약 100장 목표 중 84장(Flow에서 일부 생성 실패했던 16장 재생성 가능).
3. 일정 카드: 일주일에 대회가 20곳이라 4~5곳만 카드에 표시됨 → 대표 대회 고르는 기준(예: 규모·주말 우선) 개선 여지.
4. ~~토큰 만료 전 갱신 알림~~ → `sns_token_refresh.yml` 로 자동 연장(실패하면 Actions 에 빨간 표시). 선택: `GH_PAT` 시크릿을 넣어 두면 토큰이 바뀌어도 자동 반영.
6. 인스타: 시크릿 등록 + dry 실행(위 "인스타 설정 순서").
5. 반응이 낮으면 시간대·문구(해시태그, 첫 줄) 조정.
