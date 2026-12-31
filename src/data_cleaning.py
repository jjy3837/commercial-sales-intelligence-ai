"""정제: 완전 중복 제거, 키 중복·음수 검사. 결측값은 채우지 않는다."""
import pandas as pd

from .config import AREA, KEY_POP, KEY_STORE

KEYS = {"sales": KEY_STORE, "store": KEY_STORE, "population": KEY_POP, "area": [AREA]}


def clean(raw: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    out, report = {}, []
    for name, df in raw.items():
        d = df.drop_duplicates()
        key_dups = int(d.duplicated(KEYS[name]).sum())
        if key_dups:
            raise ValueError(f"{name}: 결합 키가 중복된 행 {key_dups}건. 원본을 확인하세요.")
        report.append({
            "데이터": name, "원본 행": len(df), "완전 중복 제거": len(df) - len(d),
            "결측 셀": int(d.isna().sum().sum()),
            "음수 셀": int((d.select_dtypes("number") < 0).sum().sum()),
        })
        out[name] = d
    return out, pd.DataFrame(report)
