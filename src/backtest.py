"""여러 시점 과거 검증.

    python -m src.backtest

시점 t의 분류(1년 전 대비 성장률 사용)가 1년 뒤 매출 변화에서 나머지 상권,
그리고 '점포 수 상위' 단순 순위와 달랐는지 비교한다.
1년 전, t, 1년 뒤 분기가 모두 있어야 하므로 최소 9개 분기가 필요하다.
"""
import pandas as pd

from . import opportunity_analysis as opp, scoring
from .config import AREA, INDUSTRIES, PROCESSED_DIR, Q

TYPES = ["A", "D", "R"]


def timepoints(df: pd.DataFrame) -> list[int]:
    have = {int(q) for q in df.loc[df["당월_매출_금액"].notna(), Q]}
    return sorted(t for t in have if t - 10 in have and t + 10 in have)


def run(df: pd.DataFrame, types: list[str] = TYPES) -> pd.DataFrame:
    rows = []
    for t in timepoints(df):
        for code, name in INDUSTRIES.items():
            scored = scoring.score(opp.metrics(df, code, types, t, t - 10))
            later = opp.metrics(df, code, types, t + 10, t)[[AREA, "매출 성장률(%)"]]
            j = scored[[AREA, "구분", "전체_점포_수"]].merge(later, on=AREA).dropna(subset=["매출 성장률(%)"])
            if j.empty:
                continue
            groups = {"전체": j, "나머지": j[j["구분"] == ""]}
            for label in (scoring.CORE, scoring.FOUND):
                picked = j[j["구분"] == label]
                groups[label] = picked
                groups[f"{label}와 같은 수의 점포 수 상위"] = j.nlargest(len(picked), "전체_점포_수")
            for label, g in groups.items():
                if len(g):
                    rows.append({"시점": t, "업종": name, "구분": label, "상권 수": len(g),
                                 "증감 중앙값(%)": g["매출 성장률(%)"].median(),
                                 "증가 비율(%)": (g["매출 성장률(%)"] > 0).mean() * 100})
    return pd.DataFrame(rows)


def summarize(result: pd.DataFrame) -> pd.DataFrame:
    """업종·목록별 평균과, 같은 시점의 전체보다 증가 비율이 높았던 횟수."""
    whole = result[result["구분"] == "전체"].set_index(["시점", "업종"])["증가 비율(%)"]
    d = result.join(whole.rename("전체 비율"), on=["시점", "업종"])
    d["전체보다 높음"] = d["증가 비율(%)"] > d["전체 비율"]
    return (d[d["구분"] != "전체"].groupby(["업종", "구분"], as_index=False)
            .agg(시점_수=("시점", "nunique"), 증가_비율_평균=("증가 비율(%)", "mean"),
                 전체보다_높았던_횟수=("전체보다 높음", "sum")))


if __name__ == "__main__":
    from .data_processor import load_dataset
    data, _ = load_dataset()
    if not timepoints(data):
        have = sorted(int(q) for q in data.loc[data["당월_매출_금액"].notna(), Q].unique())
        print(f"검증할 시점이 없습니다. 매출 분기가 {len(have)}개({have[0]}~{have[-1]})이고 최소 9개가 필요합니다.")
        print("2024년 이전의 추정매출-상권, 점포-상권 CSV를 data/raw/에 추가한 뒤 다시 실행하세요.")
    else:
        detail = run(data)
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        detail.to_csv(PROCESSED_DIR / "backtest.csv", index=False, encoding="utf-8-sig")
        print(summarize(detail).round(1).to_string(index=False))
