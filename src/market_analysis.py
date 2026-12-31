"""시장 규모·성장률. 매출은 분기 추정매출(명목)이다."""
import numpy as np
import pandas as pd

from .config import AREA, IND, Q


def pct_change(current, previous):
    if previous is None or pd.isna(previous) or previous == 0 or pd.isna(current):
        return np.nan
    return (current - previous) / previous * 100


def comparable(df: pd.DataFrame, base_q: int, comp_q: int, value: str) -> pd.DataFrame:
    """두 분기 모두 value가 있는 (상권, 업종)만 남겨 상권×업종 단위로 나란히 놓는다."""
    cols = [AREA, IND, value]
    cur = df.loc[df[Q] == base_q, cols].dropna()
    prev = df.loc[df[Q] == comp_q, cols].dropna()
    return cur.merge(prev, on=[AREA, IND], suffixes=("_당기", "_전기"), validate="one_to_one")


def growth(df, base_q, comp_q, value="당월_매출_금액") -> tuple[float, int]:
    """동일 상권 집합 기준 증감률(%)과 비교에 쓰인 (상권×업종) 수."""
    pair = comparable(df, base_q, comp_q, value)
    return pct_change(pair[f"{value}_당기"].sum(), pair[f"{value}_전기"].sum()), len(pair)


def growth_by(df, base_q, comp_q, group: str, value="당월_매출_금액") -> pd.DataFrame:
    rows = []
    for name, g in df.groupby(group):
        rate, n = growth(g, base_q, comp_q, value)
        rows.append({group: name, "매출": g.loc[g[Q] == base_q, value].sum(min_count=1),
                     "성장률(%)": rate, "비교 상권×업종 수": n})
    return pd.DataFrame(rows)


def trend(df, group: str = "업종", same_set: bool = True) -> pd.DataFrame:
    """분기별 매출 추이. same_set이면 모든 분기에 매출이 있는 상권×업종만 쓴다."""
    d = df.dropna(subset=["당월_매출_금액"])
    if same_set and len(d):
        count = d.groupby([AREA, IND])[Q].transform("nunique")
        d = d[count == df[Q].nunique()]
    return d.groupby([Q, group], as_index=False)["당월_매출_금액"].sum()
