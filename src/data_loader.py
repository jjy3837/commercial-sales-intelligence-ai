"""원본 CSV 읽기. 파일명이 아니라 컬럼 구성으로 데이터 종류를 식별한다."""
from pathlib import Path
import pandas as pd

from .config import RAW_DIR

SIGNATURES = {
    "sales": "당월_매출_금액",
    "store": "전체_점포_수",
    "population": "총_유동인구_수",
    "area": "영역_면적",
}


# 광장 연도별 ZIP의 영문 컬럼명(점포-상권)
ENGLISH = {
    "stdr_yyqu_cd": "기준_년분기_코드", "trdar_se_cd": "상권_구분_코드", "trdar_se_cd_nm": "상권_구분_코드_명",
    "trdar_cd": "상권_코드", "trdar_cd_nm": "상권_코드_명", "svc_induty_cd": "서비스_업종_코드",
    "svc_induty_cd_nm": "서비스_업종_코드_명", "stor_co": "점포_수", "similr_induty_stor_co": "유사_업종_점포_수",
    "opbiz_rt": "개업_율", "opbiz_stor_co": "개업_점포_수", "clsbiz_rt": "폐업_률", "clsbiz_stor_co": "폐업_점포_수",
    "frc_stor_co": "프랜차이즈_점포_수",
}
# 2024년 이전 형식 -> 현재 형식. 2025년 4개 분기 대조에서 전 행 일치를 확인했다.
OLD_STORE = {"유사_업종_점포_수": "전체_점포_수", "점포_수": "일반_점포_수"}


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=ENGLISH)
    return df.rename(columns=OLD_STORE) if "유사_업종_점포_수" in df.columns else df


def _encoding_of(path: Path) -> str:
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(path, encoding=enc) as f:
                while f.read(1 << 20):
                    pass
            return enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"인코딩을 판별할 수 없습니다: {path.name}")


def load_raw(raw_dir: Path = RAW_DIR) -> dict[str, pd.DataFrame]:
    """raw_dir의 CSV를 읽는다. 같은 종류가 여러 개(연도별 파일 등)면 이어 붙인다."""
    found: dict[str, list[pd.DataFrame]] = {k: [] for k in SIGNATURES}
    for path in sorted(Path(raw_dir).glob("*.csv")):
        enc = _encoding_of(path)
        columns = normalize(pd.read_csv(path, encoding=enc, nrows=0)).columns
        kind = next((k for k, column in SIGNATURES.items() if column in columns), None)
        if kind is None:
            raise ValueError(f"알 수 없는 형식의 CSV입니다: {path.name}")
        text = ["서비스_업종_코드", "상권_구분_코드", "svc_induty_cd", "trdar_se_cd"]
        found[kind].append(normalize(pd.read_csv(path, encoding=enc, dtype={c: str for c in text})))
    missing = [k for k, v in found.items() if not v]
    if missing:
        raise FileNotFoundError(f"{raw_dir}에 필요한 데이터가 없습니다: {', '.join(missing)}")
    for kind, frames in found.items():
        for other in frames[1:]:
            diff = set(frames[0].columns) ^ set(other.columns)
            if diff:
                raise ValueError(f"{kind} 파일끼리 컬럼이 다릅니다: {', '.join(sorted(diff))}")
    return {k: pd.concat(v, ignore_index=True) for k, v in found.items()}
