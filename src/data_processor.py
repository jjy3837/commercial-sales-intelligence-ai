"""분석용 데이터셋 생성.

기준 테이블은 점포 데이터(상권×업종×분기)이고 매출·유동인구·면적을 왼쪽 결합한다.
매칭되지 않은 값은 NaN으로 남긴다.
"""
import sqlite3
from pathlib import Path
import pandas as pd

from .config import AREA, INDUSTRIES, KEY_POP, KEY_STORE, PROCESSED_DIR
from .data_cleaning import clean
from .data_loader import load_raw
from .geo import to_latlon


def build_dataset(raw: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    data, quality = clean(raw)
    store = data["store"][data["store"]["서비스_업종_코드"].isin(INDUSTRIES)]
    sales = data["sales"][data["sales"]["서비스_업종_코드"].isin(INDUSTRIES)]
    pop, area = data["population"], data["area"]

    checks = []

    def merge(left, right, on, label):
        m = left.merge(right, on=on, how="left", validate="many_to_one", indicator=True)
        checks.append({"결합": label, "결합 전 행": len(left), "결합 후 행": len(m),
                       "미매칭 비율(%)": round((m["_merge"] != "both").mean() * 100, 2)})
        return m.drop(columns="_merge")

    drop_names = ["상권_구분_코드_명", "상권_코드_명", "서비스_업종_코드_명"]
    df = merge(store, sales.drop(columns=drop_names, errors="ignore"), KEY_STORE, "점포 ← 매출")
    df = merge(df, pop.drop(columns=drop_names, errors="ignore"), KEY_POP, "점포 ← 유동인구")
    coords = [c for c in ("엑스좌표_값", "와이좌표_값") if c in area.columns]
    df = merge(df, area[[AREA, "영역_면적", "자치구_코드_명", "행정동_코드_명", *coords]], [AREA], "점포 ← 상권 영역")
    if len(coords) == 2:
        df["위도"], df["경도"] = to_latlon(df["엑스좌표_값"], df["와이좌표_값"])

    orphan = sales.merge(store[KEY_STORE], on=KEY_STORE, how="left", indicator=True)
    checks.append({"결합": "매출 중 점포 정보 없음", "결합 전 행": len(sales), "결합 후 행": len(sales),
                   "미매칭 비율(%)": round((orphan["_merge"] == "left_only").mean() * 100, 2)})

    df["업종"] = df["서비스_업종_코드"].map(INDUSTRIES)
    df["면적_km2"] = df["영역_면적"] / 1_000_000  # 원본 단위: ㎡
    df.attrs = {}
    report = pd.concat([quality.assign(구분="정제"), pd.DataFrame(checks).assign(구분="결합")], ignore_index=True)
    return df, report


def build_and_save() -> tuple[pd.DataFrame, pd.DataFrame]:
    df, report = build_dataset(load_raw())
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(PROCESSED_DIR / "analysis.sqlite") as con:
        df.to_sql("analysis", con, if_exists="replace", index=False)
        report.to_sql("quality", con, if_exists="replace", index=False)
    return df, report


def _signature() -> str:
    """원본 파일이나 읽기·결합 코드가 바뀌면 값이 달라진다."""
    from .config import RAW_DIR
    code = [Path(__file__).with_name(n) for n in ("data_loader.py", "data_cleaning.py", "data_processor.py", "geo.py")]
    files = [*sorted(RAW_DIR.glob("*.csv")), *code] if any(RAW_DIR.glob("*.csv")) else []
    return "|".join(f"{p.name}:{p.stat().st_size}:{int(p.stat().st_mtime)}" for p in files)


def load_dataset() -> tuple[pd.DataFrame, pd.DataFrame]:
    """원본 파일 구성이 그대로면 처리본을 재사용하고, 아니면 새로 만든다."""
    db, mark = PROCESSED_DIR / "analysis.sqlite", PROCESSED_DIR / "signature.txt"
    current = _signature()
    if db.exists() and (not current or (mark.exists() and mark.read_text(encoding="utf-8") == current)):
        with sqlite3.connect(db) as con:
            return (pd.read_sql("select * from analysis", con), pd.read_sql("select * from quality", con))
    result = build_and_save()
    mark.write_text(current, encoding="utf-8")
    return result


if __name__ == "__main__":
    frame, rep = build_and_save()
    print(rep.to_string(index=False))
    print(f"분석 데이터 {len(frame):,}행 저장: {PROCESSED_DIR / 'analysis.sqlite'}")
