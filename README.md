# wp-autopost

happylife9004.com 워드프레스에 글을 자동으로 올리는 저장소예요.

## 어떻게 돌아가나요
1. `queue/` 폴더에 글이 순번대로 대기해요 (001, 002, …).
2. 매일 **오전 7시 · 오후 6시**(한국시간)에 GitHub Actions가 가장 앞 순번 글 1편을
   - 대표 이미지 자동 생성
   - 연결 사이트 화면 자동 캡처
   - 광고(상단·중단·하단) + 이동 버튼 삽입
   후 워드프레스에 올려요.
3. 올린 글은 `published/` 로 옮겨지고 `log.csv` 에 기록돼요.

## 자주 바꾸는 설정 (`config.json`)
- `"post_status": "draft"` → 임시글로 올림. 바로 공개하려면 `"publish"` 로 바꾸기
- `"posts_per_run"` → 한 번에 올릴 글 수
- 카테고리별 색상·버튼 기본 문구·연결 주소

## 지금 바로 1편 올리기
- GitHub → **Actions** 탭 → **글 자동 발행** → **Run workflow**

## 글 쓰는 규칙
`WRITING_GUIDE.md` 참고.

## 필요한 비밀값 (Settings → Secrets and variables → Actions)
| 이름 | 값 |
|---|---|
| `WP_URL` | `https://happylife9004.com` |
| `WP_USER` | 워드프레스 로그인 아이디 |
| `WP_APP_PASSWORD` | 워드프레스 응용 프로그램 비밀번호 |
