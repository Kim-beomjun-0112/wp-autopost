#!/usr/bin/env python3
"""씨앗 낱말을 네이버·구글 자동완성으로 넓혀 실제로 검색되는 롱테일 키워드를 모은다.
  python life/tools/keyword_expand.py   → life/keywords_raw.csv (category, seed, keyword, naver, google, score)
자동완성에 뜬다 = 실제로 사람들이 치는 검색어. (정확한 월간 검색량은 아님)"""
import csv, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SEEDS = {
 "admin": """전입신고, 주민등록등본, 주민등록초본, 인감증명서, 가족관계증명서, 여권 재발급, 여권 발급, 여권 사진 규정, 운전면허 갱신, 운전면허 적성검사, 국제운전면허증, 자동차세 연납, 자동차 검사, 자동차 이전등록, 자동차 명의이전, 자동차 번호판 교체, 자동차 등록증 재발급, 주정차 과태료, 과태료 조회, 범칙금 조회, 주차 위반 이의신청, 확정일자, 전월세 신고, 전세보증보험, 건강보험 자격득실확인서, 건강보험료 납부확인서, 소득금액증명원, 납세증명서, 지방세 납부, 재산세 납부, 주민세, 정부24, 민방위 교육, 예비군 훈련, 본인서명사실확인서, 모바일 신분증, 주민등록증 재발급, 출생신고, 혼인신고, 사망신고, 안심상속, 개명 신청, 내용증명, 지급명령, 등기부등본, 건축물대장, 토지대장, 국민연금 납부내역, 실업급여 신청, 이직확인서, 무인민원발급기, 대형폐기물 스티커, 폐가전 무상수거, 분리수거, 음식물쓰레기, 종량제 봉투, 이사 체크리스트, 주소변경, 우편물 주소이전, 인터넷 이전 설치, 도시가스 전입, 하이패스 등록, 층간소음 신고, 불법주차 신고, 안전신문고, 반려동물 등록, 졸업증명서 발급, 경력증명서, 병적증명서, 출입국사실증명, 아포스티유""",
 "saving": """전기요금 계산, 전기요금 누진세, 도시가스 요금, 난방비 절약, 보일러 외출모드, 보일러 온도, 수도요금, 관리비 절약, 알뜰폰 요금제, 통신비 미환급금, 휴대폰 요금 할인, 숨은 보험금, 휴면계좌, 카드포인트 현금화, 내보험 찾아줌, 자동차보험 마일리지, 자동차보험 비교, 실손보험 청구, K패스, 기후동행카드, 하이패스 미납, 고속도로 통행료 할인, 주유 할인 카드, 에너지캐시백, 탄소중립포인트, 인터넷 약정 해지, 인터넷 재약정, OTT 요금제, TV 수신료 해지, 전기요금 복지할인, 가스요금 감면, 통신요금 감면, 대기전력, 전기장판 전기요금, 온수매트 전기요금, 전기히터 전기요금, 건조기 전기요금, 제습기 전기요금, 인덕션 전기요금, 에어컨 난방 전기요금, 냉장고 전기요금, 미환급금 조회, 지방세 환급금, 국세 환급금, 건강보험료 환급금, 국민연금 추납, 반값택배, 편의점 택배 가격, 우체국 택배 요금, 중고폰 판매, 휴대폰 선택약정, 휴대폰 소액결제 차단, 자동차 보험료 할인, 운전자보험, 가스비 절약, 수도세 절약, 장기수선충당금, 관리비 카드 할인, 아파트 관리비 조회, 정수기 렌탈 해지, 헬스장 환불, 구독 해지, 항공권 환불 수수료, 기차표 환불 수수료, 온누리상품권 할인, 지역화폐 할인, 제로페이, 문화비 소득공제, 중고거래 사기 조회""",
 "welfare": """에너지바우처, 근로장려금, 자녀장려금, 기초연금, 부모급여, 아동수당, 첫만남이용권, 육아휴직 급여, 출산휴가 급여, 배우자 출산휴가, 국민내일배움카드, 국민취업지원제도, 청년월세지원, 청년내일저축계좌, 문화누리카드, 평생교육바우처, 스포츠강좌이용권, 긴급복지지원, 기초생활수급자 조건, 차상위계층 조건, 주거급여, 교육급여, 한부모가족 지원, 다자녀 혜택, 장애인 활동지원, 노인장기요양등급, 노인 일자리, 치매 검사, 국가건강검진 대상, 암검진 대상, 독감 예방접종 무료, 대상포진 예방접종, 국민행복카드, 임신 바우처, 산후도우미 지원, 난임 시술 지원, 아이돌봄 서비스, 늘봄학교, 유아학비, 보육료, 양육수당, 소상공인 지원금, 소비쿠폰, 지역사랑상품권, 복지로, 보조금24, 상병수당, 재난적의료비, 희망저축계좌, 디딤씨앗통장, 농식품바우처, 연탄쿠폰, 근로자 휴가지원, 실업급여 조건, 구직촉진수당, 조기재취업수당, 출산지원금, 임산부 교통비, 산모 신생아 건강관리, 영유아 건강검진, 어린이집 입소대기, 처음학교로, 국가장학금, 학자금대출, 근로장학금, 청년 교통비 지원, 어르신 교통카드, 노인 틀니 지원, 임플란트 건강보험, 보청기 지원금, 가족요양, 장애인 연금, 장애인 등록, 중위소득, 건강보험료 경감, 전기요금 할인 대상, 통신비 감면 대상, 긴급돌봄""",
 "season": """독감 예방접종, 김장 시기, 김장 양념, 절임배추 가격, 배추 절이기, 보일러 점검, 보일러 동파, 결로 방지, 곰팡이 제거, 동파 방지, 수도 계량기 동파, 수도관 녹이는 법, 겨울 이불 세탁, 패딩 세탁, 니트 세탁, 코트 보관, 어그 세탁, 목도리 세탁, 전기장판 보관, 가습기 청소, 가습기 추천, 환절기, 단풍 시기, 첫눈, 수능 날짜, 수능 선물, 수능 도시락, 크리스마스, 성탄절 대체공휴일, 설 연휴, 설 기차표 예매, 명절 선물, 세뱃돈, 연말 대청소, 겨울철 차량 관리, 스노우타이어, 자동차 배터리 방전, 성에 제거, 부동액, 겨울 타이어 공기압, 워셔액, 겨울 세차, 눈길 운전, 미세먼지 마스크, 귤 보관, 고구마 보관, 김치냉장고 온도, 노로바이러스, 빙판길, 핫팩, 뽁뽁이 붙이는 법, 문풍지, 창문 단열, 난방 텐트, 실내 습도, 실내 적정온도, 겨울 빨래 건조, 겨울 환기, 블랙프라이데이, 코리아세일페스타, 2027 공휴일, 대체공휴일, 해돋이 명소, 겨울방학, 입학 준비물, 졸업식 꽃다발, 연말 선물, 송년회 장소, 새해 인사말, 연말 인사말, 연하장 문구, 감기 독감 차이, 코로나 예방접종, 한파 대비, 한파주의보 기준, 폭설 대비""",
}

def get(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(r, timeout=15) as resp:
        return resp.read()

def naver(q):
    u = "https://ac.search.naver.com/nx/ac?" + urllib.parse.urlencode(
        {"q": q, "st": 100, "r_format": "json", "r_enc": "UTF-8", "q_enc": "UTF-8", "frm": "nv"})
    d = json.loads(get(u).decode("utf-8"))
    return [x[0] for g in d.get("items", []) for x in g]

def google(q):
    u = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(
        {"client": "firefox", "hl": "ko", "gl": "kr", "oe": "utf-8", "q": q})
    return json.loads(get(u).decode("utf-8"))[1]

INTENT = "방법 신청 조회 기간 계산 대상 금액 서류 발급 할인 환급 차이 조건 무료 기한 재발급 온라인 인터넷 모바일 2026 2027 가격 요금 시기 날짜 비교 준비물 과태료 수수료 해지 확인 기준".split()

def main():
    rows, seen = [], set()
    for cat, block in SEEDS.items():
        for seed in split_seeds(block):
            got = {}
            for src, fn in (("naver", naver), ("google", google)):
                try:
                    for k in fn(seed):
                        got.setdefault(k.strip(), set()).add(src)
                except Exception as e:
                    print(f"  ({src} 실패: {seed}: {e})", file=sys.stderr)
                time.sleep(0.25)
            for k, srcs in got.items():
                if k in seen or len(k) < 4:
                    continue
                seen.add(k)
                score = len(srcs) * 2 + sum(1 for w in INTENT if w in k) + (1 if len(k.split()) >= 3 else 0)
                rows.append([cat, seed, k, int("naver" in srcs), int("google" in srcs), score])
            print(f"{cat} · {seed}: {len(got)}", file=sys.stderr)
    out = HERE / "keywords_raw.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["category", "seed", "keyword", "naver", "google", "score"]); w.writerows(rows)
    print(f"저장: {out} · {len(rows)}개")

def split_seeds(block):
    return [x.strip() for x in block.replace(chr(10), ",").split(",") if x.strip()]

if __name__ == "__main__":
    main()
