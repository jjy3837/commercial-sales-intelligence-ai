"""상권 두 곳 나란히 비교."""
import pandas as pd
import streamlit as st

from components.kpi_cards import num, won
from src import consumer_analysis as cons
from src.config import HOURS


def _top(rows, dim):
    """결제 비중이 가장 큰 구분. 매출 자료가 없으면 '데이터 없음'."""
    table, _ = cons.shares(rows, dim)
    values = table.set_index("구분")["매출 비중(%)"].dropna()
    if values.empty:
        return "데이터 없음"
    best = (values / values.index.map(HOURS)).idxmax() if dim == "시간대" else values.idxmax()
    return f"{best}{'시' if dim == '시간대' else ''} ({values[best]:.0f}%)"


def _column(r, rows):
    return {
        "자치구": str(r["자치구_코드_명"]),
        "상권 유형": str(r["상권_구분_코드_명"]),
        "분기 추정매출": won(r["당월_매출_금액"]),
        "매출 성장률": num(r["매출 성장률(%)"], 1, "%"),
        "점포 수": num(r["전체_점포_수"]),
        "점포 증감": num(r["점포 증감"]),
        "점포 밀도": num(r["점포 밀도"], 1, "개/km²"),
        "점포당 매출": won(r["점포당 매출"]),
        "유동인구": num(r["총_유동인구_수"]),
        "유동인구 증감률": num(r["유동인구 증감률(%)"], 1, "%"),
        "개업률": num(r["개업_율"], 1, "%"),
        "폐점률": num(r["폐업_률"], 1, "%"),
        "결제가 가장 많은 연령대": _top(rows, "연령대"),
        "1시간당 결제가 가장 많은 시간대": _top(rows, "시간대"),
    }


def render(metrics, rows, best=()):
    """metrics: 업종 하나의 상권별 지표, rows: 같은 업종의 분석 기준 분기 원자료.
    best: 처음에 선택해 둘 상권 코드(추천 상위). 없으면 이름순."""
    if len(metrics) < 2:
        st.info("비교할 상권이 두 곳 이상 필요합니다.")
        return
    by_code = metrics.set_index("상권_코드")
    labels = {code: f"{r['상권_코드_명']} ({r['자치구_코드_명']}, {code})" for code, r in by_code.iterrows()}
    codes = sorted(labels, key=labels.get)
    first, second = ([codes.index(c) for c in best if c in labels] + [0, 1])[:2]
    if first == second:
        second = (first + 1) % len(codes)
    left, right = st.columns(2)
    with left:
        a = st.selectbox("상권 A", codes, index=first, format_func=labels.get)
    with right:
        b = st.selectbox("상권 B", codes, index=second, format_func=labels.get)
    table = {}
    for title, code in [("A", a), ("B", b)]:
        r = by_code.loc[code]
        table[f"{title}: {r['상권_코드_명']}"] = _column(r, rows[rows["상권_코드"] == code])
    view = pd.DataFrame(table).rename_axis("항목").reset_index()
    st.dataframe(view, hide_index=True, width="stretch")
    st.caption("우열을 판정하지 않습니다. 현장 조사 전에 두 상권의 차이를 확인하는 용도입니다.")
