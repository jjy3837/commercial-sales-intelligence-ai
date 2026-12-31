import streamlit as st

from components import guide
from src.channels import CHANNELS
from src.config import AREA_TYPES, INDUSTRIES, quarter_label

PAGES = [*guide.PAGES, "이용 안내"]


def render(df):
    """메뉴와 공통 필터. 선택값을 dict로 반환한다."""
    with st.sidebar:
        page = st.radio("메뉴", PAGES, index=0)
        st.divider()
        industry = st.selectbox("업종", list(INDUSTRIES), format_func=lambda c: f"{INDUSTRIES[c]} ({CHANNELS[c]['채널']} 채널)")
        types = st.multiselect("상권 유형", list(AREA_TYPES), default=["A", "D", "R"], format_func=AREA_TYPES.get)
        with st.expander("상권 유형이란?"):
            for term, text in guide.AREA_TERMS.items():
                st.markdown(f"- **{term}**: {text}")
        quarters = sorted(df.loc[df["당월_매출_금액"].notna(), "기준_년분기_코드"].unique().tolist(), reverse=True)
        base_q = st.selectbox("분석 기준 분기", quarters, format_func=quarter_label)
        earlier = [q for q in quarters if q < base_q]
        if not earlier:
            st.warning("비교할 이전 분기가 없습니다. 다른 기준 분기를 선택하세요.")
            st.stop()
        yoy = base_q - 10
        comp_q = st.selectbox("비교 기준 분기", earlier, index=earlier.index(yoy) if yoy in earlier else 0,
                              format_func=quarter_label, help="기본값은 전년 동분기(계절 영향 완화)")
        districts = st.multiselect("자치구 (비우면 서울 전체)", sorted(df["자치구_코드_명"].dropna().unique()), default=[])
        pool = df[df["상권_구분_코드"].isin(types)]
        if districts:
            pool = pool[pool["자치구_코드_명"].isin(districts)]
        names = (pool.drop_duplicates("상권_코드")
                 .set_index("상권_코드")["상권_코드_명"].to_dict())
        options = [None] + sorted(names, key=names.get)
        area = st.selectbox("개별 상권", options, format_func=lambda c: "전체" if c is None else f"{names[c]} ({c})")
    return {"page": page, "industry": industry, "types": types, "base_q": base_q, "comp_q": comp_q, "area": area, "districts": districts}
