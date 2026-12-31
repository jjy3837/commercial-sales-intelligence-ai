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
