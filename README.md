# Commercial Sales Intelligence AI

음료 영업 담당자가 서울에서 먼저 방문할 상권을 고르도록 돕는 도구입니다.
음료 판매량을 예측하지 않으며, 최종 판단은 현장 확인이 필요합니다.

- 데이터: 서울 열린데이터광장, 서울시 상권분석서비스(추정매출·점포·길단위인구·영역)를 가공
- 실행: `pip install -r requirements.txt` 후 `streamlit run app.py`

## AI에게 질문

Streamlit 앱의 Settings → Secrets에 `GEMINI_API_KEY = "키"`를 입력하면 작동합니다.
