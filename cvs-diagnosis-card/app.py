"""편의점 상권 진단 카드 (초안) - 실행: streamlit run app.py"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import diagnosis as dx

st.set_page_config(page_title="편의점 상권 진단 카드", layout="centered")
DEFAULT_AREA = 3110869   # 신림역 5번


@st.cache_data
def get_data():
    return pd.read_csv(Path(__file__).parent / "data" / "cvs.csv", encoding="utf-8-sig")


def eok(value):
    return f"{value / 1e8:,.1f}억 원"


def share_chart(table, group):
    t = table[table["기준"] == group]
    fig = go.Figure()
    for column, label, color in [("상권", "이 상권", "#1F4E79"), ("서울", "서울 상권 평균", "#B8C2CC")]:
        fig.add_bar(x=t["구분"], y=t[column], name=label, marker_color=color,
                    hovertemplate="%{x} %{y:.1f}%<extra>" + label + "</extra>")
    fig.update_layout(barmode="group", height=280, margin=dict(l=0, r=0, t=30, b=0),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))
    fig.update_xaxes(type="category", fixedrange=True)
    fig.update_yaxes(ticksuffix="%", fixedrange=True)
    st.markdown(f"**{group}별 매출 비중**")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def show_basis(basis):
    """계산 과정은 작은 표로, 자료 이름은 그 아래 한 줄로 보여준다."""
    if "표" in basis:
        t = basis["표"]
        rows = [t.columns, [":--" if i == 0 else "--:" for i in range(len(t.columns))], *t.to_numpy()]
        st.markdown("\n".join("| " + " | ".join(r) + " |" for r in rows).replace("~", "\\~"))
    st.caption(f"자료: {basis['자료']}".replace("~", "\\~"))


def activities(items, note):
    with st.container(border=True):
        st.subheader("이 상권에서 해볼 활동")
        for number, (title, text, basis) in enumerate(items, 1):
            st.markdown(f"**{number}. {title}**  \n{text}".replace("~", "\\~"))
            if basis:
                show_basis(basis)
        st.caption(note)


def growth_section(result):
    with st.container(border=True):
        g = result["성장"]
        st.subheader("매출 변화 (참고용)")
        yoy = "비교할 전년 자료 없음" if g["전년 대비"] is None else f"전년 같은 분기보다 {g['전년 대비']:+.1f}%"
        st.markdown(f"{eok(result['매출'])} · {yoy}")
        if g["주의"]:
            text = " ".join(f"{dx.quarter_label(a)}에서 {dx.quarter_label(b)} 사이에 {r:+.0f}% 변했습니다." for a, b, r in g["급변"])
            text = text or f"전년 같은 분기보다 {g['전년 대비']:+.0f}% 변했습니다."
            st.warning(f"**해석 주의** · {text} 실제 변화인지 추정 방식의 영향인지 이 데이터로는 알 수 없습니다.")
        st.caption("변동이 커서 진단 기준으로 쓰지 않습니다.")
        with st.expander("분기별 수치"):
            h = result["추이"]
            st.dataframe(pd.DataFrame({
                "분기": h[dx.Q].map(dx.quarter_label), "점포 수": h[dx.STORES], "추정매출(억 원)": (h[dx.SALES] / 1e8).round(1),
                "1건당(원)": (h[dx.SALES] / h[dx.COUNT]).round().astype(int),
            }), hide_index=True, width="stretch")


df = get_data()
latest = int(df[dx.Q].max())
areas = df[df[dx.Q] == latest].sort_values("상권_코드_명").set_index(dx.AREA)

st.title("편의점 상권 진단 카드")
st.markdown("편의점 영업관리자가 **담당 상권을 방문하기 전에 무엇부터 확인할지** 알려주는 도구입니다.")
st.caption("상권을 고르면 서울 평균보다 매출이 뚜렷하게 강한 시간대·연령대와 현장에서 확인할 질문이 나옵니다.")
st.caption(f"초안 · {dx.quarter_label(latest)} 기준 · 서울시 상권분석서비스 추정매출")
left, right = st.columns([1, 2])
district = left.selectbox("자치구", ["전체", *sorted(areas["자치구_코드_명"].unique())])
shown = areas if district == "전체" else areas[areas["자치구_코드_명"] == district]
options = shown.index.tolist()
area = right.selectbox("상권 (이름을 입력해 찾기)", options,
                       index=options.index(DEFAULT_AREA) if DEFAULT_AREA in options else 0,
                       format_func=lambda a: areas.loc[a, "상권_코드_명"])
info, result = areas.loc[area], dx.diagnose(df, area, latest)

st.header(info["상권_코드_명"])
st.markdown(f"{info['자치구_코드_명']} · {info['상권_구분_코드_명']} · 편의점 {result['점포 수']}개")

if result["상태"] == "진단 불가":
    st.error("**진단 불가** · 이 상권은 편의점 매출 자료가 제공되지 않습니다. 매출이 없다는 뜻은 아닙니다.")
    note = "활동은 현장 경험 전에 쓴 초안입니다."
    if result["유동 연령"]:
        note = "유동인구는 지나간 사람을 추정한 값이며 편의점에서 산 사람이 아닙니다. " + note
    activities(dx.no_sales_activities(result), note)
    st.stop()
if result["상태"] == "진단 보류":
    st.error(f"**진단 보류** · 분기 결제가 {result['건수']:,}건뿐이라 비중을 해석하지 않습니다.")
    activities(dx.no_sales_activities(result), "활동은 현장 경험 전에 쓴 초안입니다.")
    growth_section(result)
    st.stop()
if result["점포 수"] < dx.SMALL_STORES:
    st.warning(f"편의점이 {dx.SMALL_STORES}개 미만이라 한 점포의 영향이 클 수 있습니다.")

table = result["비중"]
best = dx.strengths(result)
(st.info if best.empty else st.success)(f"**결론** · {dx.headline(result)}")
if result["성장"]["주의"] and not best.empty:
    st.caption("최근 매출이 급변한 적이 있는 상권이라 점포당 매출은 흔들릴 수 있습니다. 아래 '매출 변화'를 함께 보세요.")

if best.empty:
    activities(dx.follow_ups(result), "방문 시간은 데이터로 계산했고, 나머지는 현장 경험 전에 쓴 초안입니다.")

with st.container(border=True):
    st.subheader("근거")
    st.markdown(f"**강점이란?** 서울 평균보다 매출 비중이 {dx.GAP:.0f}%포인트 이상 높고, 점포당 매출도 {dx.RATIO}배를 넘는 시간대나 연령대입니다.")
    st.caption("비중만 높으면 다른 시간대나 연령대의 매출이 적어서 높아 보이는 것일 수 있어 두 가지를 함께 봅니다.")
    st.caption("이 기준은 여러 기준을 과거 자료로 비교해 정했습니다. 2025년 1·2분기의 강점 중 약 88%는 1년 뒤에도 "
               "비중(5%포인트 이상)과 점포당 매출이 모두 서울 평균보다 높았습니다. 아무 항목이나 고르면 약 8%입니다.")
    if best.empty:
        st.markdown("이 상권에는 두 조건을 모두 만족하는 항목이 없습니다.")
    for column, (_, r) in zip(st.columns(2), best.iterrows()):
        column.metric(f"{r['구분']} 점포당 분기 매출", f"{r['점포당'] / 1e4:,.0f}만 원", f"서울의 {r['배수']:.1f}배", delta_color="off", delta_arrow="off")
        column.caption(f"매출 비중 {r['상권']:.1f}% (서울 {r['서울']:.1f}%)  \n{r['확인 분기']}개 분기 중 {r['강점 분기']}번 강점")
    if not best.empty:
        st.caption(f"자료: {dx.SOURCE} 추정매출·점포, {dx.quarter_label(latest)}. 점포당 매출 = 해당 항목 매출 ÷ 편의점 {result['점포 수']}개. "
                   f"서울은 관광특구를 뺀 {result['서울']['상권 수']}개 상권을 합해 같은 방법으로 계산했습니다.")
    others = table[table["강점"] & ~table["구분"].isin(best["구분"])]["구분"].tolist()
    if others:
        st.markdown("**그 밖의 강점**: " + ", ".join(others).replace("~", "\\~"))
    only = table[table["비중만"]]["구분"].tolist()
    if only:
        st.markdown("**강점으로 보지 않은 항목**: " + ", ".join(only).replace("~", "\\~")
                    + " · 비중은 높지만 점포당 매출이 평균보다 뚜렷하게 많지는 않습니다.")
    st.divider()
    words = {"낮음": "서울 상권 평균보다 낮음", "높음": "서울 상권 평균보다 높음", "비슷": "서울 상권 평균과 비슷함"}
    st.metric("결제 1건당 금액", f"{result['1건당']:,.0f}원", f"{result['1건당 차이']:+.1f}%", delta_color="off")
    st.caption(f"서울 {result['서울']['1건당']:,.0f}원 · {words[result['1건당 수준']]} (±{dx.TICKET_GAP:.0f}% 기준)  \n"
               f"근거: 추정매출 {result['매출'] / 1e4:,.0f}만 원 ÷ 결제 {result['건수']:,}건")

asks = dx.questions(result)
if asks:
    with st.container(border=True):
        st.subheader("현장에서 확인할 질문")
        for reason, items in asks:
            st.markdown(f"**{reason}**\n" + "\n".join(f"- {q}" for q in items))
        st.caption("질문은 근무 경험 전에 쓴 초안입니다. 점포별 매출·브랜드·상품 자료가 없어 답은 현장에서 확인해야 합니다.")

with st.container(border=True):
    st.subheader("서울 상권 평균과 비교")
    share_chart(table, "시간대")
    share_chart(table, "연령대")
    st.caption(f"연령대 비중은 연령이 확인된 매출(이 상권 매출의 {result['연령 식별률']:.0f}%) 안에서 계산했습니다.")

growth_section(result)

with st.expander("계산 기준"):
    st.markdown(f"""
- **서울 상권 평균**: 편의점 매출 자료가 있는 {result['서울']['상권 수']}개 상권의 매출 합계로 계산합니다. 다른 상권과 겹치는 관광특구는 뺐습니다. 서울 전체 편의점 평균이 아닙니다.
- **강점**: 매출 비중이 평균보다 {dx.GAP:.0f}%p 이상 높고, 점포당 매출도 평균의 {dx.RATIO}배를 넘는 항목입니다.
- **왜 둘 다 보나**: 비중만 높은 항목은 다른 시간대나 연령대의 매출이 적어서 높아 보일 수 있습니다.
- **과거 확인**: 이 기준의 강점은 1년 뒤에도 약 88%가 평균보다 높았습니다(2025년 1·2분기와 1년 뒤 비교). 영업 성과를 보장한다는 뜻은 아닙니다.
- **점포당 매출**: 상권 매출을 점포 수로 나눈 평균이며, 개별 점포의 실적이 아닙니다.
- **해석 주의**: 매출이 직전 분기나 전년 같은 분기보다 {dx.JUMP:.0f}% 이상 변한 적이 있을 때 붙입니다.
- **진단 보류**: 분기 결제가 {dx.MIN_COUNT:,}건 미만일 때입니다.
- 비중이 안정적인 데에는 서울시 추정 방식의 영향이 있을 수 있습니다.""")
