"""편의점 상권 진단. 모든 수치는 여기서 계산하고 화면(app.py)은 표시만 한다."""
import pandas as pd

Q, AREA = "기준_년분기_코드", "상권_코드"
SALES, COUNT, STORES = "당월_매출_금액", "당월_매출_건수", "전체_점포_수"

TIMES = {f"{t}시": f"시간대_{t}_매출_금액" for t in ["00~06", "06~11", "11~14", "14~17", "17~21", "21~24"]}
AGES = {"10대": "연령대_10_매출_금액", "20대": "연령대_20_매출_금액", "30대": "연령대_30_매출_금액",
        "40대": "연령대_40_매출_금액", "50대": "연령대_50_매출_금액", "60대 이상": "연령대_60_이상_매출_금액"}
PEOPLE = {name: column.replace("매출_금액", "유동인구_수") for name, column in AGES.items()}
HOURS = dict(zip(TIMES, [6, 5, 3, 3, 4, 3]))   # 시간 구간의 길이가 달라 1시간당으로 비교할 때 쓴다
GROUPS = {"시간대": TIMES, "연령대": AGES}

GAP = 7.0            # 강점 조건 1: 비중이 서울 상권 평균보다 이만큼(%p) 이상 높고
RATIO = 1.2          # 강점 조건 2: 점포당 금액이 평균의 이 배수를 넘는다. 근거: python validate.py
TICKET_GAP = 10.0    # 1건당 금액이 이만큼(%) 이상 다르면 특징. 1년 변동의 90%가 9.3% 이내
JUMP = 30.0          # 매출이 이만큼(%) 이상 변하면 해석 주의
MIN_COUNT = 1000     # 분기 결제 건수가 이보다 적으면 비중을 해석하지 않음
CROWD_GAP = 5.0      # 매출이 없을 때: 유동인구 비중이 서울보다 이만큼(%p) 이상 높은 연령대를 참고한다
SMALL_STORES = 5     # 기존 앱과 같은 기준

# 점검 질문 초안. 데이터로 확인된 사실이 아니라 현장에서 확인할 질문이다. 근무 경험을 쌓은 뒤 고친다.
QUESTIONS = {
    "00~06시": ["심야에 찾는 상품이 떨어지는 시간이 있는가?", "심야 근무 인원으로 진열과 계산이 함께 가능한가?"],
    "06~11시": ["출근 시간 전에 간편식과 커피 진열이 끝나는가?", "아침 계산 줄이 길어지는 시간이 있는가?"],
    "11~14시": ["점심 전에 도시락·김밥·면류 재고가 충분한가?", "점심시간에 시식 공간과 전자레인지가 붐비는가?"],
    "14~17시": ["오후에 간식·음료 진열이 비어 있지 않은가?", "한가한 시간에 저녁 진열 준비가 되는가?"],
    "17~21시": ["퇴근 시간 전에 저녁 식사류가 보충되는가?", "저녁에 품절되는 상품이 반복되는가?"],
    "21~24시": ["밤 9시 이후 품절되는 상품이 무엇인가?", "안주류·주류·야식 진열이 밤까지 유지되는가?"],
    "10대": ["방학과 학기 중에 발주를 다르게 하는가?", "간식·음료가 눈에 잘 띄는 위치에 있는가?"],
    "20대": ["신상품이 들어오는 날 바로 진열되는가?", "앱 행사나 할인 안내가 잘 보이는가?"],
    "30대": ["30대 손님이 반복해서 찾는 상품이 무엇인가?", "그 상품이 자주 품절되지는 않는가?"],
    "40대": ["가족이 함께 먹을 상품을 찾는 손님이 있는가?", "자주 찾는 상품의 재고가 꾸준한가?"],
    "50대": ["가격표와 행사 안내가 읽기 쉬운가?", "단골이 반복해서 찾는 상품이 무엇인가?"],
    "60대 이상": ["가격표 글씨와 통로가 이용하기 편한가?", "앱 없이도 행사 혜택을 안내하고 있는가?"],
}
TICKET_LOW = ["묶음 상품이나 행사 진열을 점검해볼까?", "한 개만 사 가는 손님이 많은 시간은 언제인가?"]


SOURCE = "서울시 상권분석서비스"


def quarter_label(q: int) -> str:
    return f"{q // 10}년 {q % 10}분기"


def shares(rows: pd.DataFrame, columns: dict) -> dict:
    """구분별 매출 비중(%). 분모는 구분이 확인된 매출의 합(연령은 일부 결제가 미식별)."""
    sums = {name: rows[c].sum() for name, c in columns.items()}
    total = sum(sums.values())
    return {name: value / total * 100 for name, value in sums.items()} if total else {}


def benchmark(df: pd.DataFrame, q: int) -> dict:
    """서울 상권 평균. 매출 합계 기준이며, 다른 상권과 겹치는 관광특구는 제외한다."""
    rows = df[(df[Q] == q) & df[SALES].notna() & (df["상권_구분_코드"] != "U")]
    stores = rows[STORES].sum()
    return {"상권 수": len(rows), "점포당": {n: rows[c].sum() / stores for cols in GROUPS.values() for n, c in cols.items()},
            "1건당": rows[SALES].sum() / rows[COUNT].sum(),
            **{g: shares(rows, cols) for g, cols in GROUPS.items()}}


def _change(new, old):
    return (new / old - 1) * 100 if pd.notna(new) and pd.notna(old) and old else None


def growth(history: pd.DataFrame, q: int) -> dict:
    """전년 같은 분기 대비 변화와, 직전 분기보다 크게 변한 시점. 점수에는 쓰지 않는다."""
    sales = history.set_index(Q)[SALES].sort_index()
    sales = sales[sales.index <= q]
    yoy = _change(sales.get(q), sales.get(q - 10))
    jumps = []
    for before, after in zip(sales.index, sales.index[1:]):
        rate = _change(sales[after], sales[before])
        if rate is not None and abs(rate) >= JUMP:
            jumps.append((int(before), int(after), rate))
    return {"전년 대비": yoy, "급변": jumps, "주의": bool(jumps) or (yoy is not None and abs(yoy) >= JUMP)}


def diagnose(df: pd.DataFrame, area: int, q: int) -> dict:
    history = df[df[AREA] == area].sort_values(Q)
    row = history[history[Q] == q]
    if row.empty or pd.isna(row.iloc[0][SALES]):
        return {"상태": "진단 불가", "점포 수": 0 if row.empty else int(row.iloc[0][STORES]), "유동 연령": crowd(df, area, q), "분기": q}
    now, seoul = row.iloc[0], benchmark(df, q)
    result = {"분기": q, "점포 수": int(now[STORES]), "매출": now[SALES], "건수": int(now[COUNT]), "서울": seoul,
              "성장": growth(history, q), "추이": history[history[SALES].notna() & (history[Q] <= q)]}
    if now[COUNT] < MIN_COUNT:
        return {"상태": "진단 보류", **result, "유동 연령": None}

    table = compare(row, seoul)
    past = [compare(r, benchmark(df, int(r[Q].iloc[0]))).set_index("구분")["강점"] for _, r in result["추이"].groupby(Q)]
    table["강점 분기"] = [sum(bool(p[name]) for p in past) for name in table["구분"]]
    table["확인 분기"] = len(past)
    ticket = now[SALES] / now[COUNT]
    gap = _change(ticket, seoul["1건당"])
    level = "낮음" if gap <= -TICKET_GAP else "높음" if gap >= TICKET_GAP else "비슷"
    return {"상태": "진단", **result, "비중": table, "1건당": ticket, "1건당 차이": gap, "1건당 수준": level,
            "연령 식별률": now[list(AGES.values())].sum() / now[SALES] * 100}


def crowd(df: pd.DataFrame, area: int, q: int) -> dict | None:
    """유동인구 비중이 서울 상권 평균보다 뚜렷하게 높은 연령대 하나. 산 사람이 아니라 지나간 사람이다.

    10대는 뺀다. 매출 자료가 있는 상권에서 확인하니 유동인구가 많아도 매출 비중이 평균보다 높은 곳이 절반뿐이었다.
    """
    rows = df[df[Q] == q]
    here, city = rows[rows[AREA] == area], rows[(rows["상권_구분_코드"] != "U") & rows[PEOPLE["20대"]].notna()]
    mine, seoul = shares(here, PEOPLE), shares(city, PEOPLE)
    gaps = {n: mine[n] - seoul[n] for n in mine if n != "10대" and mine[n] - seoul[n] >= CROWD_GAP}
    if not gaps:
        return None
    name = max(gaps, key=gaps.get)
    return {"구분": name, "상권": mine[name], "서울": seoul[name], "인원": here[PEOPLE[name]].sum(),
            "전체 인원": here[list(PEOPLE.values())].sum().sum(), "상권 수": len(city),
            "서울 인원": city[PEOPLE[name]].sum(), "서울 전체 인원": city[list(PEOPLE.values())].sum().sum()}


def _people(n: float) -> str:
    return f"{n / 1e4:,.1f}만 명" if n >= 1e4 else f"{n:,.0f}명"


def no_sales_activities(result: dict) -> list[tuple[str, str, dict]]:
    """매출 자료가 없거나 너무 적은 상권에서 해볼 활동. (제목, 내용, 근거)"""
    out, people, when = [], result["유동 연령"], quarter_label(result["분기"])
    if people:
        out.append((f"{people['구분']} 손님 기준으로 매장 보기",
                    f"지나가는 사람 중 {people['구분']} 비중이 {people['상권']:.0f}%로 서울 상권 평균({people['서울']:.0f}%)보다 높습니다. "
                    + " ".join(QUESTIONS[people["구분"]]),
                    {"표": pd.DataFrame({
                        "유동인구": [people["구분"], "전체", f"{people['구분']} 비중"],
                        "이 상권": [_people(people["인원"]), _people(people["전체 인원"]), f"{people['상권']:.1f}%"],
                        "서울 상권": [_people(people["서울 인원"]), _people(people["서울 전체 인원"]), f"{people['서울']:.1f}%"]}),
                     "자료": f"{SOURCE} 길단위인구(추정, 분기 합계), {when}. 서울은 관광특구를 뺀 {people['상권 수']:,}개 상권 합계"}))
    out.append(("걸으며 점포 세어 보기", f"자료에는 편의점이 {result['점포 수']}개로 나옵니다. 지금도 맞는지, 가까운 경쟁 점포가 어디인지 확인합니다.",
                {"자료": f"{SOURCE} 점포, {when}"}))
    out.append(("담당 점포의 실제 매출로 보기", "상권 자료로는 판단할 수 없으니 점포의 시간대별 매출을 직접 확인해, 가장 바쁜 시간과 한가한 시간을 찾습니다.", {}))
    return out


def compare(row: pd.DataFrame, seoul: dict) -> pd.DataFrame:
    """한 상권·한 분기의 시간대·연령대별 비중과 점포당 금액을 서울 상권 평균과 비교한다."""
    out, stores = [], row[STORES].sum()
    for group, cols in GROUPS.items():
        mine = shares(row, cols)
        for name, column in cols.items():
            amount = row[column].sum() / stores if stores else float("nan")
            share = mine.get(name, float("nan"))
            out.append({"기준": group, "구분": name, "상권": share, "서울": seoul[group][name],
                        "차이": share - seoul[group][name], "점포당": amount, "서울 점포당": seoul["점포당"][name],
                        "배수": amount / seoul["점포당"][name]})
    t = pd.DataFrame(out)
    high = t["차이"] >= GAP
    return t.assign(강점=high & (t["배수"] > RATIO), 비중만=high & (t["배수"] <= RATIO))


def strengths(result: dict) -> pd.DataFrame:
    """시간대와 연령대에서 가장 뚜렷한 강점 하나씩, 최대 두 개."""
    t = result["비중"]
    t = t[t["강점"]].sort_values("차이", ascending=False)
    return t.drop_duplicates("기준").reset_index(drop=True)


def headline(result: dict) -> str:
    names = strengths(result)["구분"].tolist()
    if not names:
        return "서울 평균보다 뚜렷하게 강한 시간대나 연령대가 없습니다. 대신 아래 활동으로 점포별 차이를 확인해 보세요."
    if len(names) == 1:
        return f"{names[0]} 매출부터 확인하세요. 비중과 점포당 매출이 모두 서울 평균보다 뚜렷하게 높습니다."
    return (f"{names[0]} 매출과 {names[1]} 매출을 각각 확인하세요. 둘 다 비중과 점포당 매출이 서울 평균보다 뚜렷하게 높습니다. "
            "단, 어떤 연령이 어느 시간에 사는지는 이 데이터로 알 수 없습니다.")


def busiest_time(result: dict) -> str:
    """1시간당 매출이 가장 많은 시간대. 서울 평균과 다르다는 뜻은 아니다."""
    t = result["비중"]
    share = t[t["기준"] == "시간대"].set_index("구분")["상권"]
    return (share / pd.Series(HOURS)).idxmax()


def follow_ups(result: dict) -> list[tuple[str, str, dict]]:
    """뚜렷한 강점이 없을 때 해볼 활동 세 가지. (제목, 내용, 근거) 첫 번째는 매출 급변 여부에 따라 달라진다."""
    when, peak = quarter_label(result["분기"]), busiest_time(result)
    share = result["비중"].set_index("구분").loc[peak, "상권"]
    if result["성장"]["주의"]:
        first = ("매출이 급변한 이유 물어보기", "주변에 새로 생기거나 문을 닫은 점포, 공사, 시설 변화가 있었는지 점주에게 확인합니다.",
                 {"자료": f"{SOURCE} 추정매출. 매출이 {JUMP:.0f}% 이상 변한 시점은 아래 '매출 변화' 참고"})
    else:
        first = ("점주에게 물어보기", "요즘 자주 품절되는 상품과 최근 달라진 손님층을 확인합니다.", {})
    return [first,
            (f"{peak}에 방문하기", "이 상권에서 1시간당 매출이 가장 많은 시간대입니다. 누가 오는지, 비어 있는 진열대가 있는지 살펴봅니다.",
             {"자료": f"{SOURCE} 추정매출, {when}. 매출 비중 {share:.1f}% ÷ {HOURS[peak]}시간 = 1시간당 {share / HOURS[peak]:.1f}%로 여섯 구간 중 가장 높음"}),
            ("점포끼리 비교하기", "상권 평균은 평범해도 점포마다 다를 수 있습니다. 담당 점포의 시간대별 매출 비중을 아래 그래프와 비교합니다.", {})]


def questions(result: dict) -> list[tuple[str, list[str]]]:
    """가장 뚜렷한 강점(최대 두 개)과, 1건당 금액이 낮을 때만 질문을 붙인다."""
    out = [(f"{name} 매출이 강함", QUESTIONS[name]) for name in strengths(result)["구분"]]
    if result["1건당 수준"] == "낮음":
        out.append(("결제 1건당 금액이 낮음", TICKET_LOW))
    return out
