"""시장 매력도 점수와 탐색 목록 분류. 현재 조건을 설명하며 미래 성과를 예측하지 않는다.

- 매력도: 매출 규모, 매출 성장률, 유동인구(소비 접점 대리 지표)의 업종 내 백분위 평균. 동일 가중치(임시).
- 진입 환경은 점수화하지 않고 점포 수·밀도·개업률·폐업률·점포 증감을 진단값으로 보여준다.
  임대료·접근성 데이터가 없고 개업·폐업률의 방향이 검증되지 않았기 때문이다.
- 점포가 SMALL_STORES개 미만이거나 지표가 빠진 상권은 분류하지 않는다.
"""
import numpy as np
import pandas as pd

from .config import SMALL_STORES

ATTRACT = {"매출 규모": "당월_매출_금액", "매출 성장률": "매출 성장률(%)", "유동인구": "총_유동인구_수"}
SIGNALS = {"매출 성장률": "매출 성장률(%)", "점포당 매출": "점포당 매출", "유동인구 증감률": "유동인구 증감률(%)"}
CORE, FOUND = "규모·성장 상위", "중소 상권 지표 상승"   # FOUND는 추천에서 제외. 과거 검증용으로만 계산한다
TOP = 0.20          # 규모·성장 상위: 매력도 상위 비율 / 지표 상승: 제외할 규모 상위 비율
SIGNAL_TOP = 0.30   # 지표 상승 판정: 같은 상권 유형 안 상위 비율
DRAWS = 500
STABLE = 90         # 가중치를 바꿔도 상위에 남는 비율(%) 기준


def _reason_core(r):
    return (f"매출 {r['당월_매출_금액'] / 1e8:,.1f}억원(서울 같은 업종 상권 중 상위 {max(100 - r['_p_size'], 1):.0f}%), "
            f"성장률 {r['매출 성장률(%)']:+.1f}%")


def _reason_found(r):
    parts = []
    for name, col in SIGNALS.items():
        if r[f"_s_{name}"]:
            value = f"{r[col] / 1e4:,.0f}만원" if col == "점포당 매출" else f"{r[col]:+.1f}%"
            parts.append(f"{name} {value}")
    text = ", ".join(parts) + f" (서울의 같은 유형 상권 중 상위 {SIGNAL_TOP:.0%})"
    if r["전체_점포_수"] < 10:
        text += " · 점포가 10개 미만이라 증감률이 크게 나올 수 있음"
    return text


def recommend(m: pd.DataFrame) -> pd.DataFrame:
    """화면과 AI에 쓰는 추천 결과. 규모·성장 상위만 남긴다.

    중소 상권 지표 상승은 과거 검증에서 세 업종 모두 1년 뒤 증가 비율이 전체 평균보다 낮았고,
    분기 매출이 급변한 상권이 많아 추천에서 뺐다(README 참고).
    """
    d = score(m)
    found = d["구분"] == FOUND
    d.loc[found, ["구분", "선정 이유"]] = ""
    return d


def score(m: pd.DataFrame) -> pd.DataFrame:
    """opportunity_analysis.metrics() 결과(업종 하나)에 점수와 분류를 붙인다."""
    need = [*ATTRACT.values(), "점포당 매출", "유동인구 증감률(%)"]
    d = m[m["전체_점포_수"] >= SMALL_STORES].replace([np.inf, -np.inf], np.nan).dropna(subset=need).copy()
    for col in ["시장 매력도", "유지율(%)", "신호 수"]:
        d[col] = np.nan
    d["구분"], d["선정 이유"] = "", ""
    if d.empty:
        return d

    ranks = np.column_stack([d[c].rank(pct=True).to_numpy() * 100 for c in ATTRACT.values()])
    d["시장 매력도"] = ranks.mean(axis=1)
    draws = ranks @ np.random.default_rng(42).dirichlet(np.ones(ranks.shape[1]), DRAWS).T
    d["유지율(%)"] = (draws >= np.quantile(draws, 1 - TOP, axis=0)).mean(axis=1) * 100

    # 규모 순위(매출, 점포 수)로는 상위에 들지 않는지
    d["_p_size"] = d["당월_매출_금액"].rank(pct=True) * 100
    p_stores = d["전체_점포_수"].rank(pct=True) * 100
    not_big = (d["_p_size"] <= 100 * (1 - TOP)) & (p_stores <= 100 * (1 - TOP))
    for name, col in SIGNALS.items():
        within = d.groupby("상권_구분_코드")[col].rank(pct=True)
        d[f"_s_{name}"] = within > 1 - SIGNAL_TOP
    d["신호 수"] = d[[f"_s_{n}" for n in SIGNALS]].sum(axis=1)

    core = d["유지율(%)"] >= STABLE
    found = ~core & not_big & (d["신호 수"] >= 2) & (d["매출 성장률(%)"] > 0)
    d.loc[core, "구분"], d.loc[found, "구분"] = CORE, FOUND
    if core.any():
        d.loc[core, "선정 이유"] = d[core].apply(_reason_core, axis=1)
    if found.any():
        d.loc[found, "선정 이유"] = d[found].apply(_reason_found, axis=1)
    return d.sort_values(["구분", "신호 수", "시장 매력도"], ascending=False)
