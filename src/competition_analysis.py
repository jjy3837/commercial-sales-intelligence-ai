"""점포 수·밀도·점포당 매출·개폐업.

- 점포 밀도 = 업종 점포 수 / 해당 업종 레코드가 있는 상권 면적 합(km²)
- 점포당 매출 = 매출이 있는 행의 매출 합 / 같은 행의 점포 수 합
"""
import numpy as np
import pandas as pd

from .config import AREA, Q


def _ratio(a, b, scale=1.0):
    return a / b * scale if b and pd.notna(a) else np.nan


def summarize(d: pd.DataFrame) -> dict:
    """한 분기 데이터 요약. 점포 밀도는 업종이 하나일 때만 의미가 있다."""
    stores = d["전체_점포_수"].sum(min_count=1)
    matched = d[d["당월_매출_금액"].notna() & (d["전체_점포_수"] > 0)]
    with_area = d.dropna(subset=["면적_km2"])
    area = with_area.drop_duplicates(AREA)["면적_km2"].sum()
    return {
        "상권 수": d[AREA].nunique(),
        "매출": d["당월_매출_금액"].sum(min_count=1),
        "점포 수": stores,
        "점포 밀도(개/km²)": _ratio(with_area["전체_점포_수"].sum(), area),
        "점포당 매출": _ratio(matched["당월_매출_금액"].sum(), matched["전체_점포_수"].sum()),
        "매출 매칭 점포 비율(%)": _ratio(matched["전체_점포_수"].sum(), stores, 100),
        "개업률(%)": _ratio(d["개업_점포_수"].sum(), stores, 100),
        "폐업률(%)": _ratio(d["폐업_점포_수"].sum(), stores, 100),
    }


def quarterly(d: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([{Q: q, **summarize(g)} for q, g in d.groupby(Q)])


def area_table(d: pd.DataFrame) -> pd.DataFrame:
    """상권×업종 단위 경쟁 지표(한 분기)."""
    t = d.copy()
    t["점포 밀도"] = t["전체_점포_수"] / t["면적_km2"]
    t["점포당 매출"] = t["당월_매출_금액"] / t["전체_점포_수"].where(t["전체_점포_수"] > 0)
    return t
