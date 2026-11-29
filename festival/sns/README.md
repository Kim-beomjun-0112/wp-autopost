# 매일매일e축제 인스타·스레드 카드뉴스 자동 게시

글이 festival.happylife9004.com 에 올라가면, 같은 워크플로 실행 안에서 티켓 모양 카드뉴스 4장을 만들어
**축제 전용 계정**(인스타·스레드)에 올린다. 매일매일e경제 계정으로 하던 예전 카드뉴스와는 별개.

## 파일
| 파일 | 역할 |
|---|---|
| `extract.py` | 글(festival/published/*.html)과 사이트 공개 REST에서 일정·장소·요금·볼거리·사진 유무·D-day를 뽑는다 |
| `cards.py` | 티켓 디자인 4장을 HTML → Playwright 로 1080×1350 JPEG 로 찍는다 (`icons/` 3D 아이콘, `../fonts/Jua-Regular.ttf`) |
| `sns_post.py` | 올릴 글 찾기 → 카드 → 임시 공개 주소 → Threads(캐러셀+첫 댓글 링크) / Instagram(캐러셀) → `log.csv` |
| `log.csv` | 채널별 게시 기록 (date, time, slug, channel, status, post_id, note) |
| `out/` | 만든 카드·문구 (커밋 안 함) |

## 카드 4장
1. **표지** — 한국관광공사 공식 사진(공공누리 제3유형)이 글에 있으면 **원본 그대로**(자르기·색 보정·글씨 얹기 없음) 넣고 바로 아래 출처 표기.
   없거나 Pixabay 참고 사진이면 **정보판 4칸**(장소 / 관람 / 볼거리 / D-DAY). 큰 날짜 + 요일 글귀, 축제명, `지역 · 무료/유료`.
2. **안내** — 요약 상자의 기간·장소·내용·특징 (기간은 날짜에서 다시 만든 짧은 형태)
3. **포인트** — 볼거리 3가지 (본문 프로그램 목록 → 요약 상자 → 소제목 순으로 찾음)
4. **마무리** — 전국 축제 캘린더(fc.qjawnsl112.com) 안내

이모지는 쓰지 않는다. 캐러셀은 첫 장 비율이 전체에 적용되므로 4:5 고정.

## 언제 올라가나
- `festival_publish.yml` 자동 실행에서 글이 올라간 직후(`글 발행` 다음 단계). 실패해도 글 발행 기록은 저장된다.
- 대상: `festival/log.csv` 에서 최근 36시간(`SNS_WINDOW_HOURS`) 안에 공개 발행된 글 중 `festival/sns/log.csv` 에 없는 글.
  처음 켤 때 옛 글이 한꺼번에 올라가지 않게 하는 안전장치다. 이미 끝난 축제는 `skipped`.
- 스레드는 글마다, 인스타도 글마다(하루 최대 `IG_DAILY_MAX`=5). 같은 글이 하루 3번 실패하면 그날은 더 안 건드린다.
- 수동: Actions → 축제 글 발행 → mode `sns-dry`(카드만 만들어 Artifacts 에 올려둠) / `sns`(지금 게시). `slugs` 에 특정 글을 적을 수 있다.

## 카드 그림 공개 주소
메타는 공개 URL에서 그림을 가져간다. 순서: **공개 GitHub 저장소 `Kim-beomjun-0112/festival-cards`**(GH_PAT 필요, `cards/날짜/` 아래, 10일 지나면 자동 정리)
→ 임시 호스팅(litterbox, 가끔 장애) → 사이트 미디어(메타 수집기가 자주 차단당해 예비 중의 예비).

## 시크릿
`FESTIVAL_THREADS_ACCESS_TOKEN`, `FESTIVAL_IG_ACCESS_TOKEN`, `FESTIVAL_IG_USER_ID` (스레드는 `me` 로 올리므로 USER_ID 불필요),
`GH_PAT`(festival-cards 저장소 Contents 쓰기 + wp-autopost 시크릿 쓰기 권한).
없는 채널은 자동으로 건너뛴다. 토큰 연장은 `festival_sns_refresh.yml`(매월 1·15일) — 새 토큰 문자열을 시크릿에 되써야 해서
`GH_PAT`(repo 권한) 가 있으면 자동, 없으면 바뀐 경우 실패로 알려 준다.

## 로컬 연습
```
python festival/sns/sns_post.py --dry --slugs yeosu-night-sea-fireworks-festival
python festival/sns/extract.py <slug>      # 추출 결과만 보기
```
사진 유무는 사이트 공개 REST(`/wp-json/wp/v2/posts?slug=`)로 확인하므로 인터넷이 필요하다.

## 릴스 (3일마다 자동)
- `reel.py` + `.github/workflows/festival_reel.yml`. 같은 영상을 반복하지 않고 **그때 곧 열리는 축제 4곳**으로 새 릴스를 만든다.
- 장면: 오프닝 → 축제달력 화면(실시간, 개막·지역·무료 숫자 포함) → 축제 카드 4장 → 캘린더 안내. 1080×1920(9:16), 앱 UI가 가리는 위 250px·아래 340px 밖에 내용 배치.
- 소리: 직접 만든 배경음악(저작권 없음, 회차마다 박자·음높이 변화). 인스타 올리기에서 소리를 끄면 안 되므로 API로 올린다.
- 간격: 매일 18:27(한국시간)에 확인하고 마지막 게시일 + `REEL_INTERVAL_DAYS`(기본 3)일이 지났을 때만 실행. 기록은 `reel_log.csv`. 최근 2번 쓴 축제는 뒤로 미룬다.
- 영상은 카드와 같은 공개 저장소(festival-cards)에 올려 메타가 가져가고 10일 뒤 정리된다. 필요: `GH_PAT`, `FESTIVAL_IG_*`.
- 수동: Actions → 축제 릴스 자동 게시 → `dry`(영상만, Artifacts) / `check`(인스타 처리 확인, 게시 안 함) / `post-now`(지금 게시).
- 간격을 바꾸려면 워크플로의 `REEL_INTERVAL_DAYS`.
