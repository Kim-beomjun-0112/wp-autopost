# 출근 전 1분 경제 — 매일 쇼츠 자동 제작 런북

목표: 그날 eco 글(매일매일e경제)의 검증된 숫자로 부부 대화 쇼츠 1편(45~60초)을 만들고,
유튜브 채널 **출근 전 1분 경제**(UCWwh-dUX2489MRkgA7hZrBg, @1min_eco_couple)에 **공개**로 올린 뒤,
영상 ID를 `eco/videos/<날짜>.json` 으로 커밋하면 GitHub Actions(eco_video.yml)가 그날 eco 글 맨 위에 영상을 넣는다.

## 0. 준비
- `TZ=Asia/Seoul date +%F` → TODAY. 결과 폴더 OUT=`eco/shorts/out/TODAY`.
- 이미 `eco/videos/TODAY.json` 이 있으면(오늘 영상 이미 올림) 아무것도 하지 말고 끝낸다.
- 오늘 eco 글: `eco/result/TODAY.json`(id, link, title) 과 `eco/published/TODAY.html`. **글이 아직 없으면** 10분 간격으로 `git pull` 하며 최대 90분 기다리고, 그래도 없으면 카톡으로 "오늘 eco 글이 없어 영상 보류"만 보내고 끝낸다.

## 1. 대본 (숫자는 eco 글에 있는 것만)
- eco 글 본문에서 숫자를 가져온다. **글에 없는 숫자는 새로 쓰지 않는다**(필요하면 웹 검색으로 2곳 이상 대조된 것만, 그리고 글과 다르면 글 기준).
- 주제 3개: ① 어제 국장(코스피·외국인/기관·대표 종목) ② 밤사이 미장/빅테크/환율·유가 중 가장 큰 것 ③ 생활 연결(금리·환율·물가 등). 왜 움직였는지 원인을 꼭 한 줄 넣는다.
- 인물·설정(계속 이어지는 이야기):
  - 남편: 비상금으로 몰래 SK하이닉스를 **10/19 종가 1,277,000원**에 샀다. 들뜨고 낙관적, 말이 짧다. 잠옷 → 출근복.
  - 아내: 가계부 담당, 차분·건조한 팩트 폭격, 숫자를 정확히 말한다. 마지막에 생활 펀치라인(예: "그 비상금, 다음 달 관리비야").
  - 하이닉스가 크게 움직인 날은 "산 가격 대비 손익"을 아내가 계산해 준다(`(어제종가/1277000-1)*100`, 소수 첫째 자리).
  - 지난 회차 흐름은 `eco/shorts/STORY.md` 를 읽고 이어 간다(같은 농담 반복 금지).
- 형식: 남편 7~8줄 + 아내 6~7줄을 번갈아(남편 먼저), 총 600자 안팎(음성 크레딧 절약). 마지막 줄은 남편의 짧은 퇴장 대사.
- 금지: 투자 권유·매수매도 권유·방향 예측 단정, 운영자 직업·신상 암시, 실존 인물 성대모사.
  아내는 "그건 아무도 몰라" 식으로 예측을 피한다.

## 2. 목소리 (ElevenLabs 커넥터)
- 모델 eleven_v4, generations_count **1**, 같은 흐름(flow_id ilnLupHOZ50BkdTsRfs4)에 넣는다.
  - 남편 Kim min `aAO68HLhMjsuxpZfDrNm`, 아내 Han Aim `8jHHF8rMqMlg8if2mOUe`.
  - 한 사람 대사를 한 번에, 줄 사이 `[long pause]`, 감정 태그 예: [excited] [panicked] [deadpan] [calm] [defeated].
  - 숫자는 읽기 쉽게: "5.49%", "122만 3천 원", "4,600억". 
- 생성 실패 시 같은 요청을 다시 보내지 말고(이중 과금) creative_get_flow 로 노드가 생겼는지 먼저 확인.
- 받은 mp3 → `python3 eco/shorts/split_voice.py 남편.mp3 OUT/voice/h 8` / `... 아내.mp3 OUT/voice/w 7` (1.12배속, 문장별 wav).
  나눠진 개수가 대사 수와 다르면 noise/길이 조건이 자동으로 바뀌며 재시도된다. 그래도 다르면 대본을 보고 직접 경계를 고른다.
- faster-whisper(small, ko)로 각 wav 를 받아써서 대사와 맞는지 확인(설치: `pip install --break-system-packages faster-whisper`).

## 3. 장면 고르기
- `eco/shorts/scenes.json` 의 장면·좋은 구간(good)·얼굴 좌표를 보고 2~3개 장면을 고른다. avoid 구간은 쓰지 않는다.
- 시간대·옷이 맞게: 오프닝 bed(잠옷) → 중간 tv / bathroom / kitchen / phone(집옷) → 엔딩 door / elevator / subway(출근복). car 는 유가 뉴스일 때 앞 3초만.
- 전날과 같은 조합은 피한다(STORY.md 에 쓴 장면 확인).

## 4. 에피소드 파일 → 렌더
- `eco/shorts/episodes/TODAY.json` 작성(형식은 make_episode.py 맨 위 설명과 episodes/2026-10-23.json 참고).
  date 는 "MM.DD", audio_dir 은 OUT/voice 절대경로, 각 줄 audio 는 h_0, w_0 … (split 결과 파일 이름).
  팝업은 대사의 핵심 숫자 1개(up 빨강=상승, down 파랑=하락, neu 회색). 말풍선 한 줄 15자 안팎, 최대 3줄.
- `python3 eco/shorts/make_episode.py eco/shorts/episodes/TODAY.json` (약 8분). storyboard.jpg 를 Read 로 열어
  말풍선·팝업 겹침, 얼굴이 잘렸는지 확인하고 문제 있으면 cam/t 를 고쳐 다시 렌더(최대 1회).

## 5. 유튜브 업로드 (집 PC 크롬, Claude in Chrome)
- 크롬 도구가 없거나 연결이 안 되면: 업로드를 건너뛰고 upload.mp4 를 SendUserFile 로 보내고 카톡으로 "PC 꺼져 있어 업로드 못 함, 파일 보냈어요"를 알린 뒤 끝낸다(6번은 하지 않는다).
- upload.mp4 를 스크래치패드 폴더로 복사한 경로로 올린다(크롬 업로드는 10MB 이하·세션 폴더 파일만 가능).
- 순서: tabs_context_mcp(createIfEmpty) → `https://studio.youtube.com/channel/UCWwh-dUX2489MRkgA7hZrBg/videos/upload?d=ud`
  → find "file input for video upload" → file_upload → 6초 대기.
  - "일일 업로드 한도" 문구가 보이면 업로드를 멈추고 사용자에게 알린다.
  - 제목 칸 클릭 → ctrl+a → 제목 입력: `<훅 한 줄> | MM.DD 출근 전 1분 경제` (60자 이내, 숫자 하나 넣기)
  - 설명: 요약 2줄 + 빈 줄 + `※ 등장인물·음성은 AI로 만든 가상 인물이며, 투자 권유가 아닙니다.` + `📌 전체 브리핑: <eco 글 링크>` + 빈 줄 + 해시태그 6~7개(#경제쇼츠 포함).
    해시태그 자동완성 팝업이 뜨면 다이얼로그의 빈 곳을 클릭해 닫는다(Escape 금지: 창이 닫힐 수 있음).
  - 아래로 스크롤 → "아니요, 아동용이 아닙니다"(이미 기본값이면 그대로) → "자세히 보기" 펼침 →
    "아니요, 동영상에 유료 프로모션이 포함되어 있지 않습니다." → **"예, AI가 사용되었습니다."**
  - "다음" 3번 → "공개" 라디오 → "게시". 게시 후 JS 로 `a[href*="shorts/"]` 주소를 읽어 VIDEO_ID(11자) 확보 → 닫기.
- 이 채널은 영상 셀카 인증을 마친 상태(2026-10-23)라 하루 업로드 한도는 넉넉하다.

## 6. eco 글에 연결
- `eco/videos/TODAY.json` = `{"date": "TODAY", "video_id": "VIDEO_ID", "title": "<유튜브 제목>"}` 작성.
- `eco/shorts/STORY.md` 맨 아래에 한 줄 추가: `TODAY | 장면 a→b→c | 핵심 숫자 | 펀치라인 | https://youtube.com/shorts/VIDEO_ID`
- 커밋(에피소드 json, videos json, STORY.md 만. out/ 은 커밋하지 않는다) → `git pull --rebase origin main && git push origin main`.
- 1~2분 뒤 `git pull` 해서 videos json 에 "applied" 가 생겼는지, `curl -s <eco 글 링크>` 에 `embed/VIDEO_ID` 가 1번 있는지 확인.

## 7. 알림·마무리
- 카톡(mcp__PlayMCP__KakaotalkChat-MemoChat) 한 번, 200자 이내:
  `[출근 전 1분 경제 M/D] 영상 공개 완료` / 제목 / 쇼츠 링크 / eco 글 링크(영상 붙음 여부).
- 실패하면 어느 단계에서 왜 멈췄는지 한 줄로 알린다. 거짓 성공 보고 금지. 중간에 멈추게 되면 멈추기 전에 반드시 알린다.
- 크롬에서 연 탭은 닫는다.
