"""추천 결과가 단순 순위와 무엇이 다른지, 과거 시점에서 어땠는지 확인한다."""
import pandas as pd

from . import opportunity_analysis as opp, scoring
from .config import AREA


def baseline_overlap(scored: pd.DataFrame) -> pd.DataFrame:
    """각 목록과 같은 개수의 '점포 수 상위' 목록이 겹치는 비율."""
    rows = []
    for label in (scoring.CORE, scoring.FOUND):
        picked = scored[scored["구분"] == label]
        if picked.empty:
            continue
        base = set(scored.nlargest(len(picked), "전체_점포_수")[AREA])
        rows.append({"목록": label, "상권 수": len(picked),
                     "점포 수 상위와 겹침(%)": picked[AREA].isin(base).mean() * 100,
                     "발달상권 비율(%)": (picked["상권_구분_코드"] == "D").mean() * 100})
    return pd.DataFrame(rows)


def past_check(df, industry, types, then_q=20252, then_comp=20251, later_q=20262) -> pd.DataFrame:
    """then_q 시점의 분류가 later_q까지의 매출 변화에서 나머지와 달랐는지(1개 시점)."""
    scored = scoring.score(opp.metrics(df, industry, types, then_q, then_comp))
    later = opp.metrics(df, industry, types, later_q, then_q)[[AREA, "당월_매출_금액", "매출 성장률(%)"]]
    j = scored[[AREA, "구분", "당월_매출_금액"]].merge(later, on=AREA, suffixes=("", "_후")).dropna()
    rows = []
    for label, key in [(scoring.CORE, scoring.CORE), (scoring.FOUND, scoring.FOUND), ("나머지", "")]:
        g = j[j["구분"] == key]
        if len(g):
            rows.append({"구분": label, "상권 수": len(g), "매출 증감 중앙값(%)": g["매출 성장률(%)"].median(),
                         "증가한 상권(%)": (g["매출 성장률(%)"] > 0).mean() * 100})
    return pd.DataFrame(rows)
