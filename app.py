"""Commercial Sales Intelligence AI - 실행: streamlit run app.py"""
import os

import streamlit as st

from components import charts, compare, guide, insight_cards, sidebar, tables
from components.kpi_cards import cards, delta, num, won
from src import (ai_strategy, assistant, channels, competition_analysis as comp, consumer_analysis as cons, insights,
                 market_analysis as market, opportunity_analysis as opp, scoring, validation)
from src.config import (AREA_TYPES, INDUSTRIES, ROOT, SMALL_SAMPLE_AREAS, SMALL_STORES,
                        quarter_label)
from src.data_processor import load_dataset

MAX_ASKS = 10   # 접속 한 번당 질문 수 (키 사용량 보호)

st.set_page_config(page_title="Commercial Sales Intelligence AI", layout="wide")
st.markdown(f"<style>{(ROOT / 'assets' / 'styles.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner="데이터를 준비하는 중입니다 (최초 1회)")
def get_data():
    return load_dataset()


def gemini_key():
    """Streamlit Secrets 또는 환경변수의 키. 코드에는 키를 두지 않는다."""
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:  # secrets 파일이 없거나 항목이 없는 경우
        return os.environ.get("GEMINI_API_KEY")


def ask_panel(where):
    """질문 입력과 답변. 메뉴 화면(where="page")과 떠 있는 단추의 창(where="popup")이 함께 쓴다."""
    st.caption("왼쪽에서 고른 조건의 계산 결과만 AI(Google Gemini)에 전달합니다. "
               "질문과 답변은 Google 제품 개선에 쓰일 수 있으니 개인정보나 회사 기밀은 입력하지 마세요.")
    context = assistant.build_context(df, industry, f["types"], f["districts"], f["area"], base_q, comp_q)
    question = st.text_area("질문", max_chars=assistant.MAX_QUESTION, key=f"question_{where}",
                            placeholder="예: 신규 거래처를 만들려면 어느 상권부터 방문해야 해?")
    key = gemini_key()
    if not key:
        st.info("AI 키가 아직 설정되지 않아 질문 기능을 사용할 수 없습니다.")
    used = st.session_state.get("asked", 0)
    if st.button("질문하기", key=f"send_{where}") and key:
        if not question.strip():
            st.warning("질문을 입력해 주세요.")
        elif used >= MAX_ASKS:
            st.warning(f"한 번 접속에서는 {MAX_ASKS}번까지 질문할 수 있습니다.")
        else:
            try:
                with st.spinner("답변을 만드는 중"):
                    answer = assistant.ask(question, context, key)
                st.session_state["answer"] = (question, answer, context)
                st.session_state["asked"] = used + 1
            except Exception as error:  # 네트워크·키·한도 오류를 화면에 표시
                st.error(f"답변을 만들지 못했습니다: {error}")
    if "answer" in st.session_state:
        asked, answer, used_context = st.session_state["answer"]
        st.subheader("답변")
        st.caption(f"질문: {asked}")
        st.markdown(answer)
        st.caption("AI가 만든 답변이라 틀릴 수 있습니다. 아래 근거 데이터와 현장에서 확인해 주세요.")
        odd = ai_strategy.unverified_numbers(answer, used_context)
        if odd:
            st.warning("근거 데이터에서 확인되지 않는 수치가 있습니다: " + ", ".join(odd))
        with st.expander("답변의 근거 데이터"):
            st.json(used_context)


@st.dialog("AI에게 질문", width="large")
def ask_dialog():
    ask_panel("popup")


try:
    df, quality = get_data()
except (FileNotFoundError, ValueError) as error:
    st.error(str(error))
    st.info("data/raw 폴더에 서울시 상권분석서비스 CSV 4종을 넣은 뒤 새로고침하세요.")
    st.stop()

f = sidebar.render(df)
page, industry, base_q, comp_q = f["page"], f["industry"], f["base_q"], f["comp_q"]
st.title("Commercial Sales Intelligence AI")
if page != "AI에게 질문" and f["types"]:
    with st.container(key="ai_fab"):   # 화면 오른쪽 아래에 고정(assets/styles.css)
        if st.button("💬 AI에게 질문", type="primary"):
            ask_dialog()
if page == "이용 안내":
    guide.render()
    st.stop()
if not f["types"]:
    st.warning("상권 유형을 하나 이상 선택하세요.")
    st.stop()

typed = df[df["상권_구분_코드"].isin(f["types"])]
if f["districts"]:
    typed = typed[typed["자치구_코드_명"].isin(f["districts"])]
if f["area"] is not None:
    typed = typed[typed["상권_코드"] == f["area"]]
sel = typed[typed["서비스_업종_코드"] == industry]
cur, prev = sel[sel["기준_년분기_코드"] == base_q], sel[sel["기준_년분기_코드"] == comp_q]

guide.header(page)
st.info("음료 제품 판매 데이터가 없습니다. 추정매출은 점포 전체 매출이며, 이 분석은 음료 수요 예측이 아니라 "
        f"잠재 영업시장 환경 분석입니다. 선택 채널: {channels.CHANNELS[industry]['채널']}")
st.caption(f"{INDUSTRIES[industry]} · {quarter_label(base_q)} (비교: {quarter_label(comp_q)}) · "
           "매출은 추정치이며 성장률은 명목 기준")
if cur.empty:
    st.info("선택한 조건에 해당하는 데이터가 없습니다.")
    st.stop()
if "U" in f["types"] and len(f["types"]) > 1 and f["area"] is None:
    st.warning("관광특구는 다른 유형의 상권과 공간이 겹칠 수 있어 합계가 중복될 수 있습니다.")
if f["area"] is None and cur["상권_코드"].nunique() < SMALL_SAMPLE_AREAS:
    st.warning(f"상권 수가 {cur['상권_코드'].nunique()}곳으로 적어 해석에 주의가 필요합니다.")

now = comp.summarize(cur)
if f["area"] is not None and now["점포 수"] < SMALL_STORES:
    st.warning(f"점포 {SMALL_STORES}개 미만 상권입니다. 비율 지표의 변동이 큽니다.")


def change(column):
    return market.growth(sel, base_q, comp_q, column)[0]


def per_store_note():
    st.caption(f"점포당 매출은 매출 데이터가 있는 점포만으로 계산했습니다 "
               f"(해당 점포 비율 {num(now['매출 매칭 점포 비율(%)'], 1, '%')}).")


def eok(data, column="당월_매출_금액"):
    """차트·표 표시용 억원 환산."""
    d = data.copy()
    d["매출(억원)"] = d[column] / 1e8
    return d


def narrow(data):
    """순위 비교 기준은 서울 전체로 두고, 보여주는 상권만 자치구·개별 상권으로 좁힌다."""
    if f["districts"]:
        data = data[data["자치구_코드_명"].isin(f["districts"])]
    return data if f["area"] is None else data[data["상권_코드"] == f["area"]]


def takeaways(lines):
    if lines:
        st.subheader("주요 현황")
        for line in lines:
            st.markdown(f"- {line}")


def action_cards(*keys):
    city = df[(df["서비스_업종_코드"] == industry) & df["상권_구분_코드"].isin(f["types"])]
    insight_cards.render(insights.sales_insights(sel, base_q, comp_q, city), keys)


def opportunity_metrics():
    m = opp.metrics(df, industry, f["types"], base_q, comp_q)
    return narrow(m), m


if page == "요약":
    cards([("분기 추정매출", won(now["매출"]), None),
           ("매출 성장률(동일 상권)", num(change("당월_매출_금액"), 1, "%"), None),
           ("점포 수", num(now["점포 수"]), delta(change("전체_점포_수"))),
           ("점포당 분기 매출", won(now["점포당 매출"]), None)])
    per_store_note()
    action_cards("region", "new", "close", "time", "target")
    st.subheader("우선 방문 검토 상권")
    st.markdown("**목적**: 음료 납품 거래처를 확보하거나 늘리기 위해 먼저 현장 조사할 상권을 정합니다.\n\n"
                "- **선정 기준**: 추천 목록 중 시장 매력도(매출 규모·성장률·유동인구)가 높은 순 10곳\n"
                "- **현장 확인 사항**: 납품 가능성, 현재 거래처, 진열 공간")
    st.caption("현재 조건 기준이며 향후 성과를 예측하지 않습니다. 전체 목록은 영업 후보 상권 메뉴에 있습니다.")
    scored = narrow(scoring.recommend(opportunity_metrics()[1]))
    top = scored[scored["구분"] != ""].sort_values("시장 매력도", ascending=False).head(10)
    tables.market_table(top, "dashboard_top")
    if f["area"] is not None:
        facts = ai_strategy.build_facts(df, f["area"], industry, base_q, comp_q)
        if facts:
            st.subheader("이 상권 요약")
            for line in ai_strategy.observed_summary(facts):
                st.markdown(f"- {line}")
    with st.expander("추이와 시간대 차트"):
        left, right = st.columns(2)
        with left:
            charts.line(eok(market.trend(sel)), "기준_년분기_코드", "매출(억원)", "분기 매출 추이(억원, 전 분기 존재 상권)")
        with right:
            charts.line(comp.quarterly(sel), "기준_년분기_코드", "점포 수", "점포 수 추이")
        table, _ = cons.shares(cur, "시간대")
        charts.bar(table.melt("구분", var_name="지표", value_name="%"), "구분", "%", "시간대별 매출·유동인구 비중", "지표")
    with st.expander("데이터 품질 검증 결과"):
        st.caption("원본 파일의 중복·결측 검사와 파일 결합 결과입니다. '미매칭 비율'은 짝이 되는 자료가 없는 행의 비율이며, "
                   "빈 값은 0으로 채우지 않았습니다. '점포 ← 매출' 미매칭은 점포 자료는 있지만 추정매출이 없는 경우입니다.")
        names = {"sales": "추정매출", "store": "점포", "population": "유동인구", "area": "상권 영역"}
        st.dataframe(quality.assign(데이터=quality["데이터"].map(names)), hide_index=True)

elif page == "시장 분석":
    action_cards("region")
    takeaways(insights.market_lines(sel, base_q, comp_q))
    cards([("분기 추정매출", won(now["매출"]), None),
           ("매출 성장률(동일 상권)", num(change("당월_매출_금액"), 1, "%"), None)])
    charts.line(eok(market.trend(typed)), "기준_년분기_코드", "매출(억원)", "업종별 분기 매출 추이(억원)", "업종")
    for title, data, group in [("업종별", typed, "업종"), ("상권 유형별", sel, "상권_구분_코드_명")]:
        st.subheader(f"{title} 매출 규모와 성장률")
        result = market.growth_by(data, base_q, comp_q, group)
        result = eok(result, "매출").drop(columns="매출").rename(columns={"상권_구분_코드_명": "상권 유형"})
        label = "상권 유형" if group == "상권_구분_코드_명" else group
        charts.bar(result, label, "매출(억원)", f"{title} 매출(억원)")
        st.dataframe(result.round(1), hide_index=True, width="stretch")
    st.subheader("개별 상권 시장 규모")
    one, _ = opportunity_metrics()
    tables.area_metrics(one.sort_values("당월_매출_금액", ascending=False), "market_areas")

elif page == "경쟁 환경":
    action_cards("new", "close")
    takeaways(insights.competition_lines(sel, base_q, comp_q))
    cards([("점포 수", num(now["점포 수"]), delta(change("전체_점포_수"))),
           ("점포 밀도", num(now["점포 밀도(개/km²)"], 1, "개/km²"), None),
           ("점포당 분기 매출", won(now["점포당 매출"]), None),
           ("개업률 / 폐점률", f"{num(now['개업률(%)'], 1)} / {num(now['폐업률(%)'], 1)}%", None)])
    per_store_note()
    q = comp.quarterly(sel)
    charts.line(q.rename(columns={"폐업률(%)": "폐점률(%)"}).melt("기준_년분기_코드", ["개업률(%)", "폐점률(%)"], "지표", "%"),
                "기준_년분기_코드", "%", "개업·폐점 추이", "지표")
    one, _ = opportunity_metrics()
    points = one[(one["전체_점포_수"] > 0) & (one["당월_매출_금액"] > 0)]
    charts.scatter(eok(points).rename(columns={"전체_점포_수": "점포 수"}), "점포 수", "매출(억원)", "점포 수와 매출의 관계 (로그 축, 인과관계 아님)", "상권_코드_명")
    st.subheader("상권별 경쟁 환경 비교")
    tables.area_metrics(one.sort_values("점포 밀도", ascending=False), "competition_areas")

elif page == "소비자 분석":
    if cur["당월_매출_금액"].notna().sum() == 0:
        st.info("선택한 조건의 매출 데이터가 없습니다.")
        st.stop()
    action_cards("time", "target")
    takeaways(insights.consumer_lines(cur))
    st.caption("매출 비중(결제 금액)과 유동인구 비중(통행 인구)은 서로 다른 지표입니다.")
    for dim in cons.SPECS:
        table, coverage = cons.shares(cur, dim)
        charts.bar(table.melt("구분", var_name="지표", value_name="%"), "구분", "%", f"{dim}별 비중", "지표")
        if coverage < 99.5:
            st.caption(f"매출 중 {dim} 식별분 {coverage:.1f}% 기준 (법인 매출 등 미식별 제외)")

elif page == "영업 후보 상권":
    st.caption("조건에 맞는 방문 후보 상권을 선별합니다. 향후 성과를 예측하지 않습니다.")
    one, all_m = opportunity_metrics()
    scored = scoring.recommend(all_m)
    shown = narrow(scored)
    listed, compared, search, bundle, environment, limits = st.tabs(
        ["추천 목록", "두 상권 비교", "조건 검색", "채널 묶음", "점포 환경", "한계"])
    with listed:
        st.subheader(scoring.CORE)
        st.caption(f"매출 규모·성장률·유동인구를 합친 매력도가 상위 {scoring.TOP:.0%}인 상권")
        tables.market_table(shown[shown["구분"] == scoring.CORE], "core")
    with compared:
        best = shown[shown["구분"] != ""].sort_values("시장 매력도", ascending=False)["상권_코드"].head(2).tolist()
        compare.render(all_m, df[(df["서비스_업종_코드"] == industry) & (df["기준_년분기_코드"] == base_q)], best)
    with search:
        chosen = st.multiselect("탐색 조건 (모두 만족)", list(opp.CONDITIONS), default=["growth"],
                                format_func=opp.CONDITIONS.get)
        top_pct = st.slider("상위/하위 기준(%)", 5, 50, 20, 5)
        min_stores = st.slider("최소 점포 수", 1, 30, SMALL_STORES)
        found, rules = opp.find(all_m, chosen, top_pct, min_stores)
        found = narrow(found)
        for rule in rules:
            st.markdown(f"- {rule}")
        st.metric("조건에 맞는 상권 수", f"{len(found):,}")
        if found.empty:
            st.info("조건을 선택하지 않았거나 조건을 만족하는 상권이 없습니다.")
        else:
            tables.area_metrics(found, "candidates")
    with bundle:
        st.caption("편의점·카페·한식당을 한 상권에서 함께 봅니다. 점수는 합산하지 않습니다.")
        tables.territory_table(narrow(channels.territory(df, f["types"], base_q, comp_q)), "territory")
    with environment:
        st.caption("점수가 아닌 진단값입니다. 점포 수·밀도는 점주 간 경쟁이며 음료 공급사 간 경쟁이 아닙니다.")
        tables.diagnosis_table(shown, "diagnosis")
    with limits:
        st.markdown("14개 시점 과거 검증에서 추천 목록은 성장 예측 기준을 통과하지 못했습니다. "
                    "방문 후보를 선별하는 용도로만 활용하세요.")
        st.markdown("규모는 작지만 지표가 상승한 상권을 고르던 '중소 상권' 목록은 추천에서 뺐습니다. 과거 검증에서 세 업종 모두 "
                    "1년 뒤 매출이 늘어난 비율이 전체 평균보다 낮았고, 분기 매출이 급변한 상권이 많았기 때문입니다.")
        st.markdown("**단순 점포 수 순위와의 겹침**")
        st.dataframe(validation.baseline_overlap(scored).round(1), hide_index=True)
        st.markdown("**지표 간 상관관계**")
        st.dataframe(opp.indicator_correlation(all_m, SMALL_STORES).round(2))

elif page == "AI에게 질문":
    ask_panel("page")

elif page == "상권 지도":
    scored = narrow(scoring.recommend(opportunity_metrics()[1]))
    points = scored[scored["구분"] != ""]
    if "위도" in points.columns:
        points = points.dropna(subset=["위도", "경도"])
    if "위도" not in points.columns or points.empty:
        st.info("선택한 조건에는 추천 기준을 만족하는 상권이 없습니다. "
                "'시장 분석' 화면의 '개별 상권 시장 규모' 표에서 매출이 큰 상권부터 살펴보세요.")
    else:
        st.caption(f"추천 상권 {len(points):,}곳의 중심 위치입니다. 점에 마우스를 올리면 선정 근거가 표시됩니다.")
        charts.area_map(points)
        st.subheader("지도에 표시된 상권 (자치구 순)")
        st.caption("이동 순서와 거리는 계산하지 않습니다. 지도에서 가까운 상권끼리 묶어 방문 일정을 정하세요.")
        tables.market_table(points.sort_values(["자치구_코드_명", "상권_코드_명"]), "map")

else:  # 전략 보고서
    if f["area"] is None:
        st.info("왼쪽 맨 아래 '개별 상권' 칸에서 상권 한 곳을 선택하세요. 이름을 입력해 찾을 수 있습니다.")
        st.stop()
    facts = ai_strategy.build_facts(df, f["area"], industry, base_q, comp_q)
    if facts is None:
        st.info("해당 상권의 데이터가 없습니다.")
        st.stop()
    basic = ai_strategy.rule_based_report(facts)
    st.markdown(basic)
    st.download_button("기본 보고서 내려받기", basic, "sales_report.md", key="basic")

    st.subheader("AI 문장 보고서 (선택)")
    st.caption("유료 Anthropic API 키가 있어야 작동합니다. 키가 없어도 위의 기본 보고서는 사용할 수 있습니다.")
    key = st.text_input("Anthropic API 키 (비우면 환경변수 사용, 저장하지 않음)", type="password")
    report_key = f"report_{f['area']}_{industry}_{base_q}_{comp_q}"
    if st.button("AI 전략 보고서 생성"):
        try:
            with st.spinner("생성 중"):
                st.session_state[report_key] = ai_strategy.generate_report(facts, key or None)
        except Exception as error:  # 네트워크·인증 오류를 화면에 표시
            st.error(f"보고서를 만들지 못했습니다: {error}")
    report = st.session_state.get(report_key)
    if report:
        st.markdown(report)
        odd = ai_strategy.unverified_numbers(report, facts)
        if odd:
            st.warning("입력 데이터에서 확인되지 않는 수치가 있습니다. 검토하세요: " + ", ".join(odd))
        st.download_button("AI 보고서 내려받기", report, "ai_report.md", key="ai")
    with st.expander("AI에 전달하는 데이터"):
        st.code(ai_strategy.build_prompt(facts), language="json")
