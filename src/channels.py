"""음료 회사 관점의 채널 정의와 상권 단위 방문 후보.

상품 예시는 분석 결과가 아니라 검증이 필요한 영업 가설이다.
"""
import pandas as pd

from . import opportunity_analysis as opp, scoring
from .config import AREA, IND

CHANNELS = {
    "CS300002": {"채널": "편의점", "상품": "RTD 음료(병·캔·컵)", "방식": "가맹본부 입점 제안과 상권별 진열·판촉",
                 "지표": "입점 후 진열 위치별 판매 수량"},
    "CS100010": {"채널": "카페", "상품": "시럽·베이스·원액 등 원부재료", "방식": "개인 카페 직접 영업 또는 식자재 도매",
                 "지표": "샘플 제공 후 메뉴 채택률과 재주문율"},
    "CS100001": {"채널": "한식당", "상품": "업소용 탄산·주스·차 음료", "방식": "주류·식자재 도매상을 통한 납품",
                 "지표": "테이블당 음료 주문 비율"},
}


def territory(df: pd.DataFrame, types: list[str], base_q: int, comp_q: int) -> pd.DataFrame:
    """상권별로 세 채널의 관련 점포 수와 채널별 점수 결과를 모은다. 분류는 채널별로 따로 한다."""
    parts = []
    for code, info in CHANNELS.items():
        m = opp.metrics(df, code, types, base_q, comp_q)
        m = m[[AREA, "상권_코드_명", "상권_구분_코드_명", "자치구_코드_명", "전체_점포_수"]].merge(
            scoring.score(m)[[AREA, "구분"]], on=AREA, how="left")
        parts.append(m.assign(채널=info["채널"]))
    long = pd.concat(parts, ignore_index=True)
    if long.empty:
        return long
    base = long.drop_duplicates(AREA)[[AREA, "상권_코드_명", "상권_구분_코드_명", "자치구_코드_명"]].set_index(AREA)
    stores = long.pivot_table(index=AREA, columns="채널", values="전체_점포_수", aggfunc="sum")
    out = base.join(stores)
    names = [c["채널"] for c in CHANNELS.values()]
    for name in names:
        if name not in out:
            out[name] = float("nan")
    out["관련 점포 합계"] = out[names].sum(axis=1, min_count=1)
    for column, label in [("규모·성장 채널", scoring.CORE), ("지표 상승 채널", scoring.FOUND)]:
        hit = long[long["구분"] == label].groupby(AREA)["채널"].agg(list)
        out[column] = hit.map(", ".join).reindex(out.index).fillna("")
        out[f"{column} 수"] = hit.map(len).reindex(out.index).fillna(0).astype(int)
    return out.reset_index().sort_values(["규모·성장 채널 수", "지표 상승 채널 수", "관련 점포 합계"], ascending=False)
