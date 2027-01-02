"""소비 특성. 매출 비중과 유동인구 비중은 서로 다른 지표다."""
import pandas as pd

from .config import AREA

GENDER = ["남성", "여성"]
AGE = ["10", "20", "30", "40", "50", "60_이상"]
DAY = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
TIME = ["00~06", "06~11", "11~14", "14~17", "17~21", "21~24"]

SPECS = {
    "성별": (GENDER, "{}_매출_금액", "{}_유동인구_수"),
    "연령대": (AGE, "연령대_{}_매출_금액", "연령대_{}_유동인구_수"),
    "요일": (DAY, "{}_매출_금액", "{}_유동인구_수"),
    "시간대": (TIME, "시간대_{}_매출_금액", "시간대_{}_유동인구_수"),
}


def _labels(items):
    ages = {"10": "10대", "20": "20대", "30": "30대", "40": "40대", "50": "50대", "60_이상": "60대 이상"}
    return [ages.get(i, i) for i in items]


STANDOUT_GAP = 7.0    # 서울 평균보다 비중이 이만큼(%p) 이상 높고
STANDOUT_RATIO = 1.2  # 점포당 금액이 이 배수를 넘는 연령대만 상권의 특징으로 본다(근거: README)


def standout_ages(cur: pd.DataFrame, city: pd.DataFrame) -> pd.DataFrame:
    """서울의 같은 업종 평균보다 매출 비중과 점포당 금액이 **둘 다** 높은 연령대. 차이가 큰 순서.

    비중만 보면 다른 연령대 매출이 적어서 높아 보이는 경우가 섞인다.
    city에 관광특구가 있으면 다른 상권과 겹치므로 뺀다.
    """
    here, seoul = cur.dropna(subset=["당월_매출_금액"]), city.dropna(subset=["당월_매출_금액"])
    seoul = seoul[seoul["상권_구분_코드"] != "U"]
    stores, all_stores = here["전체_점포_수"].sum(), seoul["전체_점포_수"].sum()
    columns = ["구분", "비중", "서울 비중", "차이", "점포당 배수"]
    if not stores or not all_stores:
        return pd.DataFrame(columns=columns)
    fields = [SPECS["연령대"][1].format(i) for i in AGE]
    mine, base = here[fields].sum(), seoul[fields].sum()
    if not mine.sum() or not base.sum():
        return pd.DataFrame(columns=columns)
    out = pd.DataFrame({"구분": _labels(AGE), "비중": (mine / mine.sum() * 100).to_numpy(),
                        "서울 비중": (base / base.sum() * 100).to_numpy(),
                        "점포당 배수": ((mine / stores) / (base / all_stores)).to_numpy()})
    out["차이"] = out["비중"] - out["서울 비중"]
    hit = (out["차이"] >= STANDOUT_GAP) & (out["점포당 배수"] > STANDOUT_RATIO)
    return out.loc[hit, columns].sort_values("차이", ascending=False).reset_index(drop=True)


def shares(d: pd.DataFrame, dimension: str) -> tuple[pd.DataFrame, float]:
    """(구분별 매출 비중·유동인구 비중, 매출 식별률%)을 반환한다.

    성별·연령 매출은 법인카드 등 미식별분이 있어 합계가 총매출보다 작다.
    비중은 식별된 금액 안에서 계산하고 식별률을 함께 보여준다.
    """
    items, sales_fmt, pop_fmt = SPECS[dimension]
    sold = d.dropna(subset=["당월_매출_금액"])
    sales = pd.Series([sold[sales_fmt.format(i)].sum() for i in items], dtype=float)
    # 유동인구는 상권 단위이므로 업종 수만큼 중복 합산하지 않는다.
    people = sold.drop_duplicates(AREA)
    pop_cols = [pop_fmt.format(i.replace("~", "_")) for i in items]
    pop = pd.Series([people[c].sum(min_count=1) for c in pop_cols], dtype=float)
    total = sold["당월_매출_금액"].sum()
    coverage = sales.sum() / total * 100 if total else float("nan")
    out = pd.DataFrame({"구분": _labels(items)})
    out["매출 비중(%)"] = sales / sales.sum() * 100 if sales.sum() else float("nan")
    out["유동인구 비중(%)"] = pop / pop.sum() * 100 if pop.sum() else float("nan")
    return out, coverage
