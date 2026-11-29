import cards, sys
from PIL import Image
OUT='/tmp/claude-0/-home-claude/9023f0f8-278e-5d5e-86f7-58734e2830ed/scratchpad/cn2'
races=[{'d':'11/1(토)','name':'JTBC 서울마라톤','place':'서울 · 풀·10km'},{'d':'11/1(토)','name':'김천전국마라톤','place':'경북 김천 · 하프·10km'},{'d':'11/2(일)','name':'DMZ 평화마라톤','place':'경기 파주 · 하프'}]
tips=[{'tag':'대회 전날 밤','title':['대회 전날','이것만','챙기세요'],'hl':1,'list_title':'전날 체크리스트','theme':'gear',
 'items':[('01','배번호·기록칩','수령 확인'),('02','러닝화·양말','미리 신어보기'),('03','젤·물·보급','계획 세우기'),('04','출발지 교통','주차까지 확인'),('05','일찍 자기','새 장비는 금물')],
 'end_small':'준비는 우리가 할게요','end_big':['그냥','뛰세요^_^']},
 {'tag':'비 오는 날 레이스','title':['비 와도','기록 지키는','3가지'],'hl':1,'list_title':'우중 레이스 팁','theme':'city',
 'items':[('01','모자 챙기기','챙 있는 모자로 시야 확보'),('02','바셀린 바르기','쓸림 부위 미리 보호'),('03','여벌 양말','도착 후 갈아신기')],
 'end_small':'날씨는 못 바꿔도','end_big':['준비는','바꿀 수 있어요']}]
sets=[('A',cards.card_A(races,1,'11월 1일 주말')),('B1',cards.card_B(tips[0],2)),('B2',cards.card_B(tips[1],3)),('C',cards.card_C(4))]
for name,h in sets:
    ps=cards.render_sync(h,OUT,name+'_')
    ims=[Image.open(p).resize((540,675)) for p in ps]
    sh=Image.new('RGB',(540*3+40,675),'#222')
    for i,im in enumerate(ims): sh.paste(im,(i*560,0))
    sh.save(f'{OUT}/sheet_{name}.jpg',quality=85)
print('ok')
