"""강점 기준이 1년 뒤에도 유지되는지 확인한다. 실행: python validate.py"""
from pathlib import Path

import pandas as pd

from src import diagnosis as dx

df = pd.read_csv(Path(__file__).parent / "data" / "cvs.csv", encoding="utf-8-sig")


def snapshot(q):
    rows = df[(df[dx.Q] == q) & (df[dx.COUNT] >= dx.MIN_COUNT)]
    seoul = dx.benchmark(df, q)
    return pd.concat([dx.compare(r, seoul).assign(상권=a) for a, r in rows.groupby(dx.AREA)]).set_index(["상권", "구분"])


def check(q):
    now, later = snapshot(q), snapshot(q + 10)
    both = now.index.intersection(later.index)
    now, later = now.loc[both], later.loc[both]
    kept = (later["차이"] >= 5) & (later["배수"] > 1)          # 1년 뒤에도 비중·금액이 모두 평균보다 높은가
    only = (now["차이"] >= 5) & (now["배수"] <= 1)             # 비중만 높았던 항목
    return {"시점": f"{dx.quarter_label(q)} → {dx.quarter_label(q + 10)}", "강점 수": int(now["강점"].sum()),
            "강점 유지(%)": kept[now["강점"]].mean() * 100, "비중만 높았던 항목(%)": kept[only].mean() * 100,
            "아무 항목(%)": kept.mean() * 100}


if __name__ == "__main__":
    print(pd.DataFrame([check(20251), check(20252)]).round(1).to_string(index=False))
