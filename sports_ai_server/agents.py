"""Deterministic review agents. These do NOT predict outcomes or run LLMs."""
import datetime
from statistics import median

MAX_ODDS_AGE_MIN = 120
MAX_CAPTURE_AGE_MIN = 180

def parse_time(value):
    try:
        return datetime.datetime.fromisoformat(value.replace("Z","+00:00"))
    except (AttributeError,ValueError,TypeError):
        return None

def freshness(event, captured_at=None, now_utc=None):
    now_utc=now_utc or datetime.datetime.now(datetime.timezone.utc)
    start=parse_time(event.get("commence_time"))
    timestamps=[]
    for book in event.get("bookmakers",[]):
        t=parse_time(book.get("last_update"))
        if t: timestamps.append(t)
    latest=max(timestamps) if timestamps else None
    captured=parse_time(captured_at)
    age=lambda t: (now_utc-t).total_seconds()/60 if t else None
    reasons=[]
    if not start or start<=now_utc: reasons.append("이미 시작되었거나 시작 시간을 검증할 수 없습니다.")
    if not latest or age(latest)>MAX_ODDS_AGE_MIN or age(latest)<-5: reasons.append("스포츠북 배당 최신성이 검증되지 않았습니다.")
    if not captured or age(captured)>MAX_CAPTURE_AGE_MIN or age(captured)<-5: reasons.append("API 수집 기록이 오래되었거나 없습니다.")
    if len(event.get("bookmakers",[]))<2: reasons.append("비교 가능한 스포츠북이 2곳 미만입니다.")
    return {"ok":not reasons,"reasons":reasons,"odds_age_minutes":round(age(latest)) if latest else None,"capture_age_minutes":round(age(captured)) if captured else None}


SPORT_AGENTS = {
    "basketball_nba":("NBA 분석 에이전트","팀 최근 성적·부상·휴식일 미연결"),
    "americanfootball_nfl":("NFL 분석 에이전트","쿼터백·부상·날씨·라인업 미연결"),
    "baseball_mlb":("MLB 분석 에이전트","선발 투수·불펜·라인업 미연결"),
    "icehockey_nhl":("NHL 분석 에이전트","선발 골리·부상·백투백 미연결"),
    "mma_mixed_martial_arts":("UFC 분석 에이전트","선수 전적·스타일 상성·계체 데이터 미연결"),
    "soccer_epl":("EPL 분석 에이전트","선발 명단·부상·최근 xG 미연결"),
    "soccer_usa_mls":("MLS 분석 에이전트","선발 명단·부상·최근 xG 미연결"),
    "soccer_spain_la_liga":("La Liga 분석 에이전트","선발 명단·부상·최근 xG 미연결")
}
def review(event,sport,captured_at=None,changed=False,removed=False):
    agent,missing=SPORT_AGENTS.get(sport,("종목 분석 에이전트","경기력 데이터 미연결"))
    books=[]
    for b in event.get("bookmakers",[]):
        m=next((m for m in b.get("markets",[]) if m.get("key")=="h2h"),None)
        if m and len(m.get("outcomes",[]))>=2:
            books.append((b,m))
    count=len(books)
    outcomes={}
    for b,m in books:
        for o in m["outcomes"]:
            try:
                price=float(o["price"])
                if price>1:outcomes.setdefault(o["name"],[]).append(price)
            except (KeyError,ValueError,TypeError):continue
    comparisons={name:len(prices) for name,prices in outcomes.items()}
    timestamps=[]
    for b,m in books:
        try:
            t=datetime.datetime.fromisoformat(b["last_update"].replace("Z","+00:00"))
            timestamps.append(t)
        except (KeyError,ValueError,TypeError):pass
    age=None
    if timestamps:
        age=round((datetime.datetime.now(datetime.timezone.utc)-max(timestamps)).total_seconds()/60)
    quality=freshness(event,captured_at)
    if changed: quality["reasons"].append("선수·팀·경기 시간이 변경되어 재확인이 필요합니다.")
    if removed: quality["reasons"].append("공급업체의 최신 대진에서 경기가 누락되었습니다. 취소·변경 여부 확인 필요.")
    quality["ok"]=not quality["reasons"]
    items=[
      {"agent":"경기 일정 검사","state":"확인","detail":"예정 경기 표시 여부를 검사합니다. 이미 시작된 경기는 제외합니다."},
      {"agent":agent,"state":"데이터 부족","detail":missing+" — 독립 예상 승률을 계산하지 않습니다."},
      {"agent":"배당 비교 에이전트","state":"확인" if count>=2 else "데이터 부족","detail":f"배당 제공 스포츠북 {count}곳, 선택지 {len(outcomes)}개 비교."},
      {"agent":"데이터 품질 에이전트","state":"확인" if count>=3 and (age is None or age<=120) else "주의","detail":f"최근 업데이트 추정 {age}분 전." if age is not None else "스포츠북 업데이트 시각 미확인."},
      {"agent":"대진 변경·취소 검사","state":"보류" if (changed or removed) else "확인","detail":"대진 또는 일정 변경 감지. 재확인 필요." if changed or removed else "수집된 최신 경기 목록에 존재합니다."},
      {"agent":"배당 최신성 검사","state":"확인" if quality["ok"] else "보류","detail":" / ".join(quality["reasons"]) if quality["reasons"] else "경기 시작 전이며 수집 시각과 배당 갱신 시각이 허용 범위 내에 있습니다."},
      {"agent":"리스크 검토 에이전트","state":"보류","detail":"경기력·부상·선발 데이터와 독립 모델 검증이 없어 실제 추천은 보류합니다."}
    ]
    return {"agents":items,"sportsbooks":count,"bookmaker_age_minutes":age,
       "freshness":quality,"status":"검토 보류","reason":"데이터 검사 통과 여부와 관계없이 독립 경기력·부상 데이터가 없어 실전 추천을 생성하지 않습니다."}
