import streamlit as st

COLUMNS = ["상권_코드_명", "상권_구분_코드_명", "자치구_코드_명", "당월_매출_금액", "매출 성장률(%)",
           "전체_점포_수", "점포 증감", "점포 밀도", "점포당 매출", "총_유동인구_수", "유동인구 증감률(%)"]
NAMES = {"상권_코드_명": "상권", "상권_구분_코드_명": "유형", "자치구_코드_명": "자치구",
         "당월_매출_금액": "분기 매출(억원)", "전체_점포_수": "점포 수", "점포 밀도": "점포 밀도(개/km²)",
         "점포당 매출": "점포당 분기 매출(만원)", "총_유동인구_수": "유동인구", "선정 이유": "선정 근거"}


def _commas(view):
    """숫자 열에 천 단위 쉼표를 넣는다."""
    return {c: st.column_config.NumberColumn(format="localized") for c in view.select_dtypes("number").columns}


def area_metrics(m, key):
    view = m[[c for c in COLUMNS if c in m.columns]].copy()
    view["당월_매출_금액"] = view["당월_매출_금액"] / 1e8
    view["점포당 매출"] = view["점포당 매출"] / 1e4
    view = view.rename(columns=NAMES).round(1)
    st.dataframe(view, hide_index=True, width="stretch", column_config=_commas(view))
    st.download_button("CSV 내려받기", view.to_csv(index=False).encode("utf-8-sig"),
                       f"{key}.csv", "text/csv", key=key)


def _show(view, key):
    st.dataframe(view, hide_index=True, width="stretch", column_config=_commas(view))
    st.download_button("CSV 내려받기", view.to_csv(index=False).encode("utf-8-sig"),
                       f"{key}.csv", "text/csv", key=key)


def market_table(data, key):
    if data.empty:
        st.info("선택한 조건에는 추천 기준을 만족하는 상권이 없습니다. "
                "'시장 분석' 화면의 '개별 상권 시장 규모' 표에서 매출이 큰 상권부터 살펴보세요.")
        return
    columns = ["상권_코드_명", "자치구_코드_명", "구분", "전체_점포_수", "선정 이유"]
    view = data[columns].rename(columns=NAMES)
    view["점포 수"] = view["점포 수"].astype("Int64")
    _show(view, key)


def diagnosis_table(data, key):
    columns = ["상권_코드_명", "구분", "전체_점포_수", "점포 증감", "점포 밀도", "개업_율", "폐업_률"]
    _show(data[columns].rename(columns={**NAMES, "개업_율": "개업률(%)", "폐업_률": "폐점률(%)"}).round(1), key)


def territory_table(data, key):
    view = data[["상권_코드_명", "상권_구분_코드_명", "자치구_코드_명", "편의점", "카페", "한식당", "관련 점포 합계",
                 "규모·성장 채널"]].rename(columns=NAMES)
    view = view.astype({c: "Int64" for c in ["편의점", "카페", "한식당", "관련 점포 합계"]})
    st.dataframe(view, hide_index=True, width="stretch", column_config=_commas(view))
    st.download_button("CSV 내려받기", view.to_csv(index=False).encode("utf-8-sig"),
                       f"{key}.csv", "text/csv", key=key)
