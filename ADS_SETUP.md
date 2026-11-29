# 광고 패턴 만들기 (한 번만)

글 본문에 광고 코드를 직접 넣으면 카페24 보안 플러그인(NinjaFirewall)이 저장을 막아요.
그래서 광고 코드를 워드프레스 **동기화 패턴** 2개로 저장해 두고, 자동 글은 이 패턴을 불러와요.

## ⚠️ happylife9004.com — 현재 패턴 2개는 비워둔 상태 (2026-10-05)

happylife9004.com은 **happylife9004용 계정(`ca-pub-8138876695859224`)** 으로 애드센스가 승인된
도메인인데, 아래 패턴에는 원래 **본인 계정(`ca-pub-9705278233317075`)** 광고 코드가
들어가 있었어요. `ads.txt`에 `8138...`만 등록돼 있어서 `9705...` 광고는 미승인 판매자로
처리될 가능성이 커서, `scripts/fix_ad_patterns.py`로 두 패턴을 **빈 블록**으로 교체했어요
(A안). 본문에는 이미 WPCode 등 다른 경로로 `8138...` 계정 광고 3개가 상단·중단·하단에
들어가고 있어서, 패턴을 비워도 글마다 광고가 3개(계정 하나로 통일)로 유지돼요.

패턴 자체는 삭제하지 마세요 — `scripts/publish.py`가 패턴이 없으면 발행을 멈춰요.
내용만 빈 블록(`<!-- wp:paragraph --><p></p><!-- /wp:paragraph -->`)으로 둡니다.

아래의 "만드는 법"과 예시 코드는 **qjawnsl112.com 계열처럼 본인 계정(9705...)으로
승인된 사이트에 이 파이프라인을 새로 설정할 때**를 위해 남겨둔 참고용입니다.
happylife9004.com에는 적용하지 마세요.

## 만드는 법 (본인 계정으로 승인된 다른 사이트용)
1. 워드프레스 관리자 → **외모 → 편집기 → 패턴** (또는 주소창에 `/wp-admin/edit.php?post_type=wp_block`)
2. **새 패턴 추가** → 이름 입력 → **동기화됨** 켜기
3. 블록 추가(+) → **사용자 정의 HTML** → 아래 코드 붙여넣기 → 저장
4. 두 번째 패턴도 같은 방법으로

### 패턴 1 — 이름: `autopost-ad-display`
```html
<div style="margin:32px 0;text-align:center">
<ins class="adsbygoogle" style="display:block" data-ad-client="ca-pub-9705278233317075" data-ad-slot="5549605452" data-ad-format="auto" data-full-width-responsive="true"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>
</div>
```

### 패턴 2 — 이름: `autopost-ad-multiplex`
```html
<div style="margin:32px 0">
<ins class="adsbygoogle" style="display:block" data-ad-client="ca-pub-9705278233317075" data-ad-slot="5874355734" data-ad-format="autorelaxed"></ins>
<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>
</div>
```

이름은 **한 글자도 다르지 않게** 입력해야 자동으로 찾아요.
나중에 광고 코드를 바꾸고 싶으면 이 패턴만 고치면 모든 자동 글에 한꺼번에 반영돼요.

### 패턴 3 — 이름: `autopost-style` (글 꾸미기: 형광펜·소제목·요약/팁 상자)
```html
<style>.ap-c-marathon{--ap:#E0512B;--ap-soft:#FBEAE5}.ap-c-game-guide{--ap:#6C4DE6;--ap-soft:#EDE9FC}.ap-c-economy{--ap:#1F7A5A;--ap-soft:#E4EFEB}.ap-c-mbti{--ap:#E6558F;--ap-soft:#FCEAF1}.ap-h2{border-left:6px solid var(--ap);background:var(--ap-soft);padding:12px 16px!important;border-radius:0 12px 12px 0;margin-top:48px!important}.ap-h3{color:var(--ap);margin-top:32px!important}.ap-h3:before{content:'▸ '}.ap-hl{background:linear-gradient(transparent 56%,#FFE768 56%);font-weight:700;padding:0 2px}.ap-summary{border:2px solid var(--ap);border-radius:16px;padding:18px 22px 10px;margin:24px 0 32px;background:#fff}.ap-summary .ap-box-t{display:inline-block;background:var(--ap);color:#fff;font-weight:800;font-size:15px;padding:4px 12px;border-radius:999px;margin-bottom:10px}.ap-summary ul{margin:0;padding-left:20px;line-height:1.9}.ap-tip,.ap-warn{border-radius:14px;padding:16px 20px;margin:24px 0;line-height:1.8}.ap-tip{background:#FFF7D6}.ap-warn{background:#FFECEA}.ap-tip b.ap-box-t,.ap-warn b.ap-box-t{display:block;margin-bottom:4px}</style>
```
