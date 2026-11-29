# 만물상 워드프레스(happylife9004.com) 경제 글 → 매일매일e경제 연결 요청

이 문서는 "만물상 워드프레스 자동 발행(wp-autopost 루트)" 채팅에 그대로 붙여넣어 쓰는 요청서입니다.

## 하고 싶은 것
happylife9004.com 의 **경제(economy) 카테고리 글** 끝에 "오늘의 경제 뉴스 보기" 링크를 넣어, 새로 만든 사이트 **매일매일e경제(https://eco.happylife9004.com)** 로 독자를 보내고 싶다.

## 배경
- 매일매일e경제: 평일 아침 06:30쯤 그날의 경제 뉴스를 카드 10장 + 글로 올리는 사이트. 카테고리 주소는 https://eco.happylife9004.com/category/today-economy/ (최신 글 목록).
- 글을 eco 로 옮기지는 않는다(주소가 바뀌면 검색 노출을 잃고, 복사하면 중복 콘텐츠가 된다). **링크로만 연결**한다.
- 반대 방향(eco 글 → 만물상 경제 용어 글 링크)은 eco 쪽 자동화에 이미 적용했다. eco 는 루트 `log.csv` 의 economy·publish 줄을 읽어 링크를 건다. 그러니 **log.csv 의 형식(열 순서, category 값 `economy`, link 열)은 바꾸지 말아 달라.**

## 지켜야 할 것
1. 경제 카테고리의 기존 버튼(기본 `default_cta_url` = 경제 캘린더 ec.qjawnsl112.com, 버튼 3개 구조)은 **그대로 둔다.** eco 링크는 버튼을 바꾸는 게 아니라 **글 맨 끝에 한 줄 추가**하는 방식으로 한다.
2. 추가할 문구(예시, 다듬어도 됨):
   `오늘의 경제 뉴스는 매일매일e경제에서 카드뉴스로 정리해요. → 오늘의 경제 뉴스 보기`
   링크 주소: `https://eco.happylife9004.com/category/today-economy/`
3. 적용 범위: **economy 카테고리 글만.** 다른 카테고리(여행·생활정보·마라톤 등)에는 넣지 않는다.
4. 넣는 방법은 그 채팅에서 가장 안전한 쪽으로 정한다. 후보:
   - (권장) 발행 스크립트(`scripts/publish.py`)가 economy 글을 올릴 때 본문 끝에 자동으로 한 줄 붙이기 → 앞으로의 글에 자동 적용, 글 작성 규칙은 그대로.
   - 이미 공개된 economy 글(현재 3편: FOMC 뜻, PMI 뜻, NFP 뜻)에도 같은 줄을 한 번 추가.
   - `WRITING_GUIDE.md` 에 "economy 글 본문에 eco 링크를 직접 쓰지 않는다(스크립트가 붙임)"는 한 줄 추가해 중복 방지.
5. 광고·애드센스 코드는 건드리지 않는다(두 사이트 모두 happylife9004용 계정 광고).
6. 운영자 직업이나 신상을 암시하는 표현 금지.
7. 실제 사이트에 반영하기 전에 바뀔 내용을 먼저 보여 주고 허락을 받는다. 반영 후 economy 글 1편을 열어 링크가 보이는지, 다른 카테고리 글에는 안 들어갔는지 확인한다.

## 확인용 정보
- 저장소: GitHub `Kim-beomjun-0112/wp-autopost` (루트 = 만물상 자동 발행, `eco/` = 매일매일e경제. **eco/ 폴더는 수정하지 말 것**)
- economy 글 목록: 루트 `log.csv` 에서 category=economy, status=publish
- eco 사이트 글 주소 규칙: `https://eco.happylife9004.com/economy-YYYYMMDD-키워드/`
