"""data/raw/가 비어 있으면 다운로드 폴더의 CSV 4종을 복사한다. 원본은 그대로 둔다."""
import shutil
from pathlib import Path

from .config import RAW_DIR

NAMES = [f"서울시 상권분석서비스({kind}-상권).csv" for kind in ("추정매출", "점포", "길단위인구", "영역")]


def main(source: Path = Path.home() / "Downloads") -> None:
    if any(RAW_DIR.glob("*.csv")):
        return
    missing = [n for n in NAMES if not (source / n).exists()]
    if missing:
        print(f"{source}에서 찾지 못한 파일: {', '.join(missing)}\ndata/raw/에 직접 넣어 주세요.")
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        shutil.copy2(source / name, RAW_DIR / name)
    print("데이터 4종을 data/raw/에 복사했습니다.")


if __name__ == "__main__":
    main()
