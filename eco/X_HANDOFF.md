# X(트위터) 자동 게시 — 새 채팅 인수인계 문서

## 한 줄 요약
"매일매일e경제" 평일 06:00 자동화(뉴스→캔바 카드 5장→eco 사이트 글 발행→카톡 알림)는 완성·리허설 통과. 다음 단계로 **같은 카드·글을 X에 자동 게시**하는 방법을 정하고 싶다.

## 사용자(한국어, 반말 편하게, 짧고 쉽게)
- 여러 수익형 사이트 운영자. 결과 위주로 짧게 보고받길 원함. 개발 용어 최소화.
- 코드/배포는 충분히 검증 후 실행, **실제 라이브 배포 전에는 허락**. 불필요한 반복 시도·크레딧 낭비 싫어함.
- 비밀번호·API 키는 채팅에 쓰지 않음. 사용자가 GitHub Secrets에 직접 넣는다.
- 운영자 직업·신상 노출 금지.
- 팩트 오류 민감(여러 사람과 공유). 숫자는 2곳 이상 교차검증, 실패 시 "오늘은 보류".

## 현재 자동화 구조
- 저장소: GitHub `Kim-beomjun-0112/wp-autopost`(private), eco 전용 폴더 `eco/`
  - `eco/WRITING_RULES.md` 전체 일일 절차(필독), `eco/TEMPLATE.html` 글 틀, `eco/canva_template.json` 캔바 요소 지도
  - `eco/publish_eco.py` + `.github/workflows/eco_publish.yml` (workflow_dispatch, mode=check/publish), 시크릿 `ECO_WP_URL/ECO_WP_USER/ECO_WP_APP_PASSWORD`
  - 발행 결과: `eco/result/YYYY-MM-DD.json`(id, link, title), 카드 PNG는 `eco/queue/날짜/card-1..5.png`(발행 후 큐 삭제, WP 미디어에 업로드됨), 글 원본은 `eco/published/`
- 매일 실행: 클라우드 예약 작업 `trig_01LHy8JvCbqnGDA5p7DiLHzm` (평일 05:50 KST 시작, 새 세션, Canva 연결·PlayMCP 카톡 사용)
- 사이트: https://eco.happylife9004.com (워드프레스, 카테고리 "오늘의 경제"), 글 주소 규칙 `/economy-YYYYMMDD-키워드/`
- 카드: 캔바를 쓰지 않고 eco/cards/render.py 로 직접 그림(10장, 1080×1350, cards.json 입력)
- 카톡: PlayMCP `KakaotalkChat-MemoChat`(나에게 보내기, 텍스트 200자 이내, 이미지 불가)
- 첫 리허설 글(10/5): https://eco.happylife9004.com/economy-20261005-us-jobs-g7-oil-ai-hacking/ (Rank Math 81점)

## X 단계에서 정해야 할 것 (새 채팅에서 먼저 조사·확인)
1. X API 무료/기본 요금제로 **글+이미지(카드 최대 4장/게시물)** 자동 게시가 가능한지, 월 게시 한도, 비용 (최신 공식 문서 기준으로 확인).
2. 인증 방식(앱 키·액세스 토큰)과 GitHub Secrets 이름 제안 (`X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET` 등). 값은 사용자가 직접 입력.
3. 게시 위치: 발행 워크플로 뒤에 붙일지, 별도 워크플로(`eco_x_post.yml`)로 나눌지. 기존 `wp-autopost`의 인스타/스레드 코드(IG_*, Threads)가 있으면 재사용 검토.
4. 게시 문구 형식: 핵심 3줄 + 글 링크 + 해시태그, 카드 이미지 첨부(1번 표지 + 핵심 카드 3장 등). 글자수 한도 고려.
5. 실패 시 동작: X 게시 실패해도 글 발행·카톡은 영향 없게, 실패는 카톡으로 알림.
6. 먼저 `check`(로그인 확인만) → 테스트 게시 1회 → 예약 작업 프롬프트/규칙 파일(`eco/WRITING_RULES.md`)에 X 단계 추가 순서로 진행.

## 이후 단계(보류 중)
인스타그램·스레드 게시, 카드 장수 가변(3~7장), 토요일 주간 정리, 일요일 다음 주 미리보기(ec.qjawnsl112.com 링크), 소개/면책/정정 페이지, 1개월 뒤 사용량 점검.

## 주의
- 캔바 교육계정은 수익 콘텐츠에 쓰지 않음(무료 계정·무료 요소만).
- eco 사이트 광고는 happylife9004용 애드센스 계정. 광고 클릭 금지.
