import re
KW="10월 금통위 기준금리 전망"
T='style="width:100%; border-collapse:collapse; margin:15px 0; text-align:center;"'
C='style="border:1px solid #ddd; padding:10px;"'
H='style="color: #2c3e50; border-left: 5px solid #ff9244; padding-left: 10px; margin-top: 35px; margin-bottom: 15px; font-weight: bold; font-size: 20px;"'
B='style="display:inline-block; padding:12px 18px; background:#ff9244; color:#ffffff; text-decoration:none; border-radius:8px; font-weight:bold; font-size:15px;"'
def tbl(head,rows):
    s=f'<table {T}>\n<thead>\n<tr style="background:#f4f6f8;">'+''.join(f'<th {C}>{h}</th>' for h in head)+'</tr>\n</thead>\n<tbody>\n'
    for r in rows: s+='<tr>'+''.join(f'<td {C}>{c}</td>' for c in r)+'</tr>\n'
    return s+'</tbody>\n</table>\n'
def q(a,b,last=False): return f'<p style="margin:0 0 4px;"><strong>{a}</strong></p>\n<p style="margin:0 0 {0 if last else 15}px;">{b}</p>\n'
hl=lambda s:f'<strong class="hl">{s}</strong>'
html=f'''<p>한국은행 기준금리가 연 3.00%까지 올라온 지금, 대출이 있는 분들의 관심은 10월 22일 금융통화위원회에 쏠려 있습니다. 이번 {KW}를 한 번에 정리해 보겠습니다.</p>
<p>결론부터 말하면 {hl("시장에서는 10월 동결 전망이 우세하고, 추가 인상은 11월 이후로 보는 시각")}이 많습니다. 다만 이는 전망일 뿐 확정된 사실이 아니라서, 결과가 어느 쪽이든 내 이자가 얼마나 달라지는지 미리 계산해 두는 편이 안전해요.</p>
<p>이 글에서는 8월 금통위가 남긴 신호, 시나리오별 이자 변화 계산표, 10~11월 주요 일정, 지금 할 일을 정리했습니다. {KW}가 궁금한 분이라면 끝까지 확인해 보세요.</p>

<!-- 광고 위치 (본문 상단) -->

<div style="background:#fff8f2; border:2px solid #ff9244; border-radius:12px; padding:20px; margin:25px 0;">
<p style="margin:0 0 10px; font-size:18px; font-weight:bold; color:#2c3e50;">📍 3초 핵심 요약</p>
<ul style="margin:0; padding-left:20px; line-height:1.9;">
<li><strong>현재 기준금리:</strong> 연 <strong>3.00%</strong> (7월·8월 연속 0.25%p 인상)</li>
<li><strong>10월 금통위:</strong> <strong>10월 22일</strong>, 동결 전망이 우세하지만 확정은 아님</li>
<li><strong>0.25%p 인상 시:</strong> 대출 1억 원당 월 이자 약 <strong>2.1만 원</strong> 증가</li>
<li><strong>{KW} 핵심:</strong> 결과 발표 전에 내 금리 재산정일부터 확인!</li>
</ul>
</div>

<h3 {H}>{KW}, 8월 금통위가 남긴 신호</h3>
<p>한국은행 금융통화위원회는 8월 27일 기준금리를 연 2.75%에서 3.00%로 0.25%p 올렸습니다. 7월 인상에 이어 두 달 연속 올린 것이라, 올해 들어 누적 인상 폭은 0.5%p입니다.</p>
<p>이때 {hl("위원 1명은 동결 의견")}을 냈습니다. 만장일치가 아니었다는 점이 {KW}에서 자주 언급되는 이유예요. 한 번 더 올릴지 숨을 고를지에 대해 위원회 안에서도 생각이 갈렸다는 뜻으로 읽히기 때문입니다.</p>
<p>한국은행은 같은 날 성장률 전망을 올해 3.3%로 크게 높였습니다. 소비자물가 전망은 올해 2.7%로 유지했고, 물가가 상당 기간 목표 수준을 웃돌 것으로 봤어요. 여기에 수도권 집값과 가계대출 증가도 인상 배경으로 거론됐습니다.</p>
<p>일부 해외 금융사는 이런 흐름을 근거로 {hl("10월에는 인상을 멈추고 지켜볼 것")}이라는 전망을 내놨습니다. 누적 0.5%p 인상이 물가와 성장, 금융 안정에 어떤 영향을 주는지 확인할 시간이 필요하다는 논리예요. 다만 11월이나 내년 초에 추가 인상이 가능하다는 의견도 함께 나옵니다.</p>
<p>정리하면 {KW}의 큰 그림은 '10월은 쉬어갈 가능성, 이후는 물가와 집값 흐름에 달림'입니다. 어디까지나 외부 기관의 전망이고 한국은행이 미리 약속한 것은 아니에요.</p>

<!-- 광고 위치 (본문 중간) -->

<h3 {H}>{KW}별 시나리오, 내 이자는 얼마나 달라질까</h3>
<p>전망이 맞든 틀리든 중요한 건 내 대출 부담입니다. 변동금리 대출의 이자 증가분은 {hl("대출 잔액 × 금리 상승폭 ÷ 12")}로 어림할 수 있어요. 아래 표는 이자만 낸다고 가정한 월 증가액입니다.</p>
{tbl(["시나리오","1억 원","3억 원","5억 원"],[
 ["10월 동결 (3.00% 유지)","0원","0원","0원"],
 ["10월 0.25%p 인상 (3.25%)","<strong>약 2.1만 원</strong>","<strong>약 6.3만 원</strong>","<strong>약 10.4만 원</strong>"],
 ["10월 동결 후 11월 인상","10월분 0원, 11월 이후 약 2.1만 원","11월 이후 약 6.3만 원","11월 이후 약 10.4만 원"]])}
<p>표는 어림값입니다. 원리금균등이나 원금균등으로 갚고 있다면 원금이 줄어든 만큼 실제 증가액은 조금 적을 수 있어요. 또 대출금리는 은행 조달금리에 가산금리가 더해져 정해지니, 기준금리가 오른 폭과 똑같이 움직이지 않을 수도 있습니다.</p>
<p>그리고 한 가지 더 알아둘 점이 있습니다. 변동금리 대출은 보통 3개월·6개월·12개월 같은 주기로 금리가 바뀌기 때문에, 기준금리가 오른 날 바로 이자가 오르지 않아요. {hl("내 대출의 금리 재산정일")}이 언제인지가 체감 시점을 정합니다.</p>
<p>이미 올해 오른 0.5%p는 앞으로 재산정일이 돌아올 때 순차적으로 반영됩니다. 그래서 10월 결과가 동결이어도 지금까지 오른 분이 아직 안 보였다면 곧 보일 수 있어요.</p>

<h3 {H}>10~11월 일정, 이 날짜만 기억하세요</h3>
<p>{KW}를 볼 때는 한국은행 일정뿐 아니라 미국 연준(FOMC) 일정도 함께 보는 것이 좋습니다. 환율과 시장금리를 거쳐 우리 금리 판단에도 영향을 주기 때문이에요.</p>
{tbl(["날짜","일정","체크 포인트"],[
 ["<strong>10월 22일</strong>","한국은행 금융통화위원회","기준금리 결정, 위원 소수의견 여부"],
 ["10월 27~28일","미국 FOMC","결과는 한국시간 29일 새벽에 확인"],
 ["<strong>11월 26일</strong>","한국은행 금융통화위원회","추가 인상 여부, 연내 마지막 회의 시기"]])}
<p>일정은 한국은행과 연준 공식 발표를 기준으로 하되, 변경될 수 있으니 한국은행 홈페이지나 경제 캘린더에서 한 번 더 확인하세요. 아래 버튼의 경제 캘린더에서도 발표 일정을 모아서 볼 수 있어요.</p>
<p>11월 26일 회의는 올해 마지막에 가까운 결정이라 시장의 관심이 더 큽니다. 9월·10월 물가 지표와 수도권 집값, 가계대출 증가세가 인상 여부를 가르는 핵심 변수로 꼽혀요. 이 자료들은 통계청과 한국은행 발표로 확인할 수 있습니다.</p>
<p>FOMC에서 미국 금리가 어떻게 되느냐에 따라 원달러 환율이 흔들릴 수 있고, 환율이 급하게 움직이면 한국은행의 판단에도 변수가 됩니다. 그래서 10월 22일 금통위 결과를 볼 때는 한 주 뒤 FOMC까지 이어서 보는 것이 좋아요.</p>

<h3 {H}>{KW} 확인 후 지금 할 일 3가지</h3>
<ol>
<li><strong>금리 유형과 재산정일 확인:</strong> 은행 앱의 대출 상세 화면에서 변동·혼합·고정 중 어떤 유형인지, 다음 금리 변경일이 언제인지 {hl("먼저 확인")}하세요.</li>
<li><strong>중도상환수수료와 갈아타기 비용 계산:</strong> 대출 실행 후 3년 안이라면 수수료가 붙는 상품이 많습니다. 갈아타서 줄어드는 이자와 수수료를 {hl("직접 비교")}해 보세요.</li>
<li><strong>비상자금과 상환 여력 점검:</strong> 금리가 한 번 더 오를 가능성을 가정해 월 상환액이 얼마까지 올라도 버틸 수 있는지 계산해 두세요.</li>
</ol>
<p>갈아타기를 생각한다면 스트레스 DSR 때문에 새 대출 한도가 줄어들 수 있다는 점도 계산에 넣어야 합니다. 같은 은행 안에서 증액 없이 갈아타는 자행대환은 DSR을 새로 심사하지 않는다는 금융당국 안내가 있으니 거래 은행에 먼저 문의해 보세요.</p>
<p>금리 이야기가 어렵게 느껴진다면 한 가지만 기억하세요. 금통위 결과를 맞추려 애쓰기보다 {hl("동결이든 인상이든 내 월 상환액이 얼마까지 오를 수 있는지")}를 숫자로 알아두는 것이 훨씬 도움이 됩니다.</p>
<p>이런 점검은 한 번 해두면 다음 금통위 때도 그대로 쓸 수 있어요. 재산정일과 월 상환액만 메모해 두고 결과가 나올 때마다 위 계산표에 대입해 보시면 됩니다.</p>

<!-- 광고 위치 (본문 하단) -->

<div style="margin:30px 0; padding:20px; background:#fff8f2; border:1px solid #ffd9bd; border-radius:12px;">
<p style="margin:0 0 12px; font-weight:bold; color:#2c3e50;">🔎 함께 보면 좋은 사이트</p>
<div style="display:flex; flex-wrap:wrap; gap:10px;">
<a href="https://ec.qjawnsl112.com" target="_blank" rel="noopener" {B}>경제 캘린더 · 금통위·FOMC 일정 →</a>
<a href="https://zipprice.happylife9004.com" target="_blank" rel="noopener" {B}>전국 집값 · 지역별 실거래가 →</a>
<a href="https://total.qjawnsl112.com/rich/" target="_blank" rel="noopener" {B}>돈이 보이는 사이트 모음 →</a>
</div>
</div>

<p>▶ [함께 보면 좋은 글] <a href="https://fin.happylife9004.com/base-rate-loan-interest/">기준금리 3% 대출 이자 얼마나 늘었나? 1억·3억·5억 계산표</a></p>
<p>▶ [함께 보면 좋은 글] <a href="https://fin.happylife9004.com/yearend-card-ratio/">연말정산 카드 사용 비율, 10~12월 이렇게 채우세요</a></p>

<div style="background:#f9fafb; border:1px solid #e3e6ea; border-radius:12px; padding:20px; margin:30px 0;">
<p style="margin:0 0 15px; font-size:18px; font-weight:bold; color:#2c3e50;">❓ 자주 묻는 질문 (Q&amp;A)</p>

{q(f"Q1. {KW}에서 가장 많은 의견은 무엇인가요?","A1. 10월은 동결, 이후 11월에 추가 인상 여부를 본다는 시각이 많습니다. 다만 전망은 물가·환율·집값 흐름에 따라 바뀔 수 있어요.")}
{q("Q2. 금통위 결과가 나오면 바로 내 이자가 오르나요?","A2. 대부분 아닙니다. 변동금리는 상품별 재산정 주기에 맞춰 반영되기 때문에 다음 금리 변경일에 바뀌는 경우가 많아요.")}
{q("Q3. 고정금리로 갈아타는 게 낫나요?","A3. 사람마다 다릅니다. 중도상환수수료, 새 대출 한도, 남은 만기를 함께 계산한 뒤 결정하세요.")}
{q("Q4. 금통위 일정은 어디서 확인하나요?","A4. 한국은행 홈페이지의 통화정책 일정에서 확인할 수 있고, 경제 캘린더 사이트에서도 모아서 볼 수 있어요.")}
{q("Q5. 미국 FOMC도 꼭 봐야 하나요?","A5. 한미 금리 차와 환율에 영향을 주기 때문에 참고하면 좋습니다. 금통위 일주일 뒤인 10월 27~28일에 열려요.",True)}</div>

<div style="background:#f4f6f8; border-radius:8px; padding:15px; margin:25px 0; font-size:14px; line-height:1.7;">
<strong>출처 및 안내</strong><br>
· 8월 금통위 결정·전망: <a href="https://www.mt.co.kr/economy/2026/08/28/2026082719513754818" target="_blank" rel="noopener">머니투데이(2026.8.28)</a><br>
· 10월 동결 전망(해외 금융사): <a href="https://www.fnnews.com/news/202608271509462371" target="_blank" rel="noopener">파이낸셜뉴스(2026.8.27)</a><br>
· 10월 일정 참고: <a href="https://firebat.co.kr/stock-blog/20261001-monthly" target="_blank" rel="noopener">10월 증시 주요 일정</a><br>
· 금융통화위원회 공식 일정과 결과는 <a href="https://www.bok.or.kr/portal/main/main.do" target="_blank" rel="noopener">한국은행</a>에서 확인하세요.<br>
· 이 글은 전망과 계산 예시를 담은 정보 제공 글이며 투자·대출 권유가 아닙니다. 금리 결정은 바뀔 수 있습니다.
</div>

<p>정리하면 {KW}는 '10월 동결 우세, 11월 이후는 불확실'입니다. 결과 발표 전에 내 대출의 금리 유형과 재산정일부터 확인해 두세요.</p>
<p>궁금한 점은 댓글로 남겨주시면 답변드릴게요!</p>
'''
txt=re.sub(r'<[^>]+>','',html); txt=re.sub(r'<!--.*?-->','',txt)
ns=len(re.sub(r'\s','',txt)); k=txt.count(KW)
print('nonspace',ns,'kw',k,'density %.2f'%(k*len(KW.replace(' ',''))/ns*100))
front='''---
title: 10월 금통위 기준금리 전망, 동결일까 인상일까? (10월 22일 이자 계산표)
slug: october-mpc-base-rate-outlook
keyword: 10월 금통위 기준금리 전망
description: 10월 금통위 기준금리 전망과 시나리오별 이자 변화(1억·3억·5억), 10~11월 주요 일정, 지금 할 일 3가지를 정리했습니다.
---
'''
open('004-october-mpc-base-rate-outlook.html','w',encoding='utf-8').write(front+html)
print(len('10월 금통위 기준금리 전망, 동결일까 인상일까? (10월 22일 이자 계산표)'), len('10월 금통위 기준금리 전망과 시나리오별 이자 변화(1억·3억·5억), 10~11월 주요 일정, 지금 할 일 3가지를 정리했습니다.'))
