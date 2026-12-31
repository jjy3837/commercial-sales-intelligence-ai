"""조건 기반 기회 후보 탐색. 점수·가중치는 만들지 않는다."""
import numpy as np
import pandas as pd

from .competition_analysis import area_table
from .config import AREA, IND, KEY_POP, Q

CONDITIONS = {
    "growth": "매출 성장률 상위",
    "low_density": "점포 밀도 하위",
    "per_store": "점포당 매출 상위",
    "pop_up": "유동인구 증가",
    "fewer_stores_more_sales": "점포 감소 + 매출 증가",
}


def metrics(df: pd.DataFrame, industry: str, types: list[str], base_q: int, comp_q: int) -> pd.DataFrame:
    """업종 하나의 상권별 지표. 비교 분기 값이 없으면 해당 지표는 NaN."""
    d = df[(df[IND] == industry) & df["상권_구분_코드"].isin(types)]
    cur = area_table(d[d[Q] == base_q])
    prev = d.loc[d[Q] == comp_q, [AREA, "당월_매출_금액", "전체_점포_수", "총_유동인구_수"]]
    m = cur.merge(prev, on=AREA, how="left", suffixes=("", "_전기"), validate="one_to_one")
    for new, col in [("매출 성장률(%)", "당월_매출_금액"), ("유동인구 증감률(%)", "총_유동인구_수"),
                     ("점포 수 증감률(%)", "전체_점포_수")]:
        base = m[f"{col}_전기"].where(m[f"{col}_전기"] > 0)
        m[new] = (m[col] - base) / base * 100
    m["점포 증감"] = m["전체_점포_수"] - m["전체_점포_수_전기"]
    return m


def find(m: pd.DataFrame, selected: list[str], top_pct: int = 20, min_stores: int = 5):
    """선택한 조건을 모두 만족하는 상권과, 적용한 기준값 설명을 반환한다.

    백분위 기준값은 최소 점포 수 필터를 통과한 비교 집단 안에서 계산한다.
    """
    pool = m[m["전체_점포_수"] >= min_stores]
    mask = pd.Series(True, index=pool.index)
    rules = [f"비교 집단: 점포 {min_stores}개 이상 상권 {len(pool):,}곳"]
    p = top_pct / 100
    for key in selected:
        if key in ("growth", "per_store", "low_density"):
            col = {"growth": "매출 성장률(%)", "per_store": "점포당 매출", "low_density": "점포 밀도"}[key]
            low = key == "low_density"
            cut = pool[col].quantile(p if low else 1 - p)
            mask &= (pool[col] <= cut) if low else (pool[col] >= cut)
            shown = f"{cut / 1e8:,.2f}억원" if key == "per_store" else f"{cut:,.1f}"
            rules.append(f"{CONDITIONS[key]} {top_pct}%: {col} {'≤' if low else '≥'} {shown}")
        elif key == "pop_up":
            mask &= pool["유동인구 증감률(%)"] > 0
            rules.append("유동인구 증감률 > 0%")
        elif key == "fewer_stores_more_sales":
            mask &= (pool["점포 증감"] < 0) & (pool["매출 성장률(%)"] > 0)
            rules.append("점포 증감 < 0 그리고 매출 성장률 > 0%")
    result = pool[mask] if selected else pool.iloc[0:0]
    return result.sort_values("매출 성장률(%)", ascending=False, na_position="last"), rules


def indicator_correlation(m: pd.DataFrame, min_stores: int = 5) -> pd.DataFrame:
    """가중치 설정 전 검토용 순위상관(Spearman). 인과관계가 아니다."""
    cols = ["당월_매출_금액", "매출 성장률(%)", "총_유동인구_수", "점포 밀도", "점포당 매출", "개업_율", "폐업_률"]
    data = m.loc[m["전체_점포_수"] >= min_stores, cols].replace([np.inf, -np.inf], np.nan)
    return data.rank().corr().rename(index={"당월_매출_금액": "매출"}, columns={"당월_매출_금액": "매출"})
