"""기존 앱의 analysis.sqlite에서 편의점 행만 뽑아 data/cvs.csv를 만든다.

데이터를 갱신했을 때만 실행: python make_data.py "기존 앱 폴더 경로"
기존 앱 폴더는 읽기만 한다.
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from src.diagnosis import AGES, PEOPLE, TIMES

KEEP = ["기준_년분기_코드", "상권_구분_코드", "상권_구분_코드_명", "상권_코드", "상권_코드_명", "자치구_코드_명",
        "전체_점포_수", "당월_매출_금액", "당월_매출_건수", *TIMES.values(), *AGES.values(), *PEOPLE.values()]

db = Path(sys.argv[1]) / "data" / "processed" / "analysis.sqlite"
if not db.exists():
    sys.exit(f"파일이 없습니다: {db}")
con = sqlite3.connect(db)
df = pd.read_sql("select * from analysis where 서비스_업종_코드 = 'CS300002'", con)[KEEP]
con.close()
numbers = KEEP[6:]
df[numbers] = df[numbers].astype("Int64")   # 결측은 빈칸으로 남는다
out = Path(__file__).parent / "data" / "cvs.csv"
df.to_csv(out, index=False, encoding="utf-8-sig")
print(f"{len(df):,}행 저장: {out}")
