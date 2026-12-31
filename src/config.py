"""공통 상수. 업종을 늘릴 때는 INDUSTRIES에 코드만 추가한다."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

INDUSTRIES = {"CS100001": "한식음식점", "CS100010": "커피-음료", "CS300002": "편의점"}
AREA_TYPES = {"A": "골목상권", "D": "발달상권", "R": "전통시장", "U": "관광특구"}

Q, TYPE, AREA, IND = "기준_년분기_코드", "상권_구분_코드", "상권_코드", "서비스_업종_코드"
KEY_STORE = [Q, TYPE, AREA, IND]
KEY_POP = [Q, TYPE, AREA]

SMALL_SAMPLE_AREAS = 30   # 상권 수가 이보다 적은 집계는 주의 표시
HOURS = {"00~06": 6, "06~11": 5, "11~14": 3, "14~17": 3, "17~21": 4, "21~24": 3}  # 시간대 구간 길이
SMALL_STORES = 5          # 점포 수가 이보다 적은 상권은 비율 지표가 불안정


def quarter_label(q: int) -> str:
    return f"{q // 10}년 {q % 10}분기"
