"""AI 전략 보고서. 수치는 모두 Python에서 계산해 LLM에 전달한다."""
import json
import os
import re
import urllib.request

import pandas as pd

from .channels import CHANNELS
from .competition_analysis import summarize
from .config import HOURS, INDUSTRIES, Q, SMALL_STORES, quarter_label
from .consumer_analysis import SPECS, shares, standout_ages

DEFAULT_MODEL = "claude-sonnet-5-6"

SYSTEM = """너는 음료 회사의 영업전략·신규사업 담당자를 돕는 상권 분석가다.
독자는 점포 운영자가 아니라, 이 상권의 점포에 납품하거나 제휴하려는 기업이다.
아래 JSON에 있는 수치만 사용한다. 없는 수치(임대료, 접근성, 납품 단가, 시장 점유율, 수익률 등)를 만들거나 추정하지 않는다.
추정매출은 점포 전체의 소비자 매출이며 음료 매출도 납품 시장 규모도 아니다.
보고서는 영업 담당자가 첫 방문 전에 읽는 한 장짜리 '방문 준비서'다. 한국어로 짧게, 다음 구역으로 쓴다.
## 이 상권을 볼 이유 (데이터에서 확인된 사실 3개 이내)
## 먼저 만날 대상
## 첫 방문에서 제안할 것 (가설임을 밝힌다)
## 점주에게 물을 질문 (3개)
## 방문 시간
## 다음 단계 판단 기준
## 이 자료로 알 수 없는 것
데이터의 숫자를 나열하지 말고, 각 항목이 영업 행동에 어떻게 이어지는지 쓴다.
매출 성장률은 명목 성장률이다. 값이 null인 지표는 '데이터 없음'이라고 쓴다.
영업 대상과 방식(본사 제휴·직접 영업), JSON의 "채널 가설"에 있는 상품군, 판촉 시점, 시장 변화를 다룬다.
미래 매출·성장을 예측하거나 유망하다고 단정하지 않는다.
개업률·폐업률만으로 유리·불리를 판단하지 않는다. 연령·성별·시간대 매출은 점포 전체 기준이며 음료 구매 특성이 아니다."""


def _round(x, n=1):
    return None if x is None or pd.isna(x) else round(float(x), n)


def benchmarks(df, industry: str, area_type: str, quarter: int) -> dict:
    """같은 분기·업종·상권 유형 안의 중앙값(점포 SMALL_STORES개 이상 상권)."""
    d = df[(df[Q] == quarter) & (df["서비스_업종_코드"] == industry) & (df["상권_구분_코드"] == area_type)
           & (df["전체_점포_수"] >= SMALL_STORES)]
    per_store = d["당월_매출_금액"] / d["전체_점포_수"]
    return {"비교 상권 수": int(len(d)), "점포당 분기 매출 중앙값(원)": _round(per_store.median(), 0),
            "점포 밀도 중앙값(개/km2)": _round((d["전체_점포_수"] / d["면적_km2"]).median())}


def build_facts(df, area_code: int, industry: str, base_q: int, comp_q: int) -> dict | None:
    d = df[(df["상권_코드"] == area_code) & (df["서비스_업종_코드"] == industry)]
    cur, prev = d[d[Q] == base_q], d[d[Q] == comp_q]
    if cur.empty:
        return None
    row = cur.iloc[0]
    now, before = summarize(cur), summarize(prev) if len(prev) else {}

    def change(key):
        a, b = now.get(key), before.get(key)
        return _round((a - b) / b * 100) if b and pd.notna(a) and pd.notna(b) else None

    facts = {
        "상권": row["상권_코드_명"], "상권 유형": row["상권_구분_코드_명"], "업종": INDUSTRIES[industry],
        "분석 분기": quarter_label(base_q), "비교 분기": quarter_label(comp_q),
        "분기 추정매출(원)": _round(now["매출"], 0), "명목 매출 성장률(%)": change("매출"),
        "점포 수": _round(now["점포 수"], 0), "점포 수 증감률(%)": change("점포 수"),
        "점포 밀도(개/km2)": _round(now["점포 밀도(개/km²)"]), "점포당 분기 매출(원)": _round(now["점포당 매출"], 0),
        "프랜차이즈 점포 수": int(row["프랜차이즈_점포_수"]), "폐업률(%)": _round(row["폐업_률"]),
        "개업 점포 수": int(row["개업_점포_수"]), "폐업 점포 수": int(row["폐업_점포_수"]),
        "길단위 유동인구": _round(row.get("총_유동인구_수"), 0),
        "채널 가설": CHANNELS[industry],
        "주의": [],
    }
    facts["비교 기준"] = benchmarks(df, industry, row["상권_구분_코드"], base_q)
    if pd.notna(now["매출"]):
        for dim in SPECS:
            table, coverage = shares(cur, dim)
            facts[f"{dim} 비중"] = {
                "매출 식별률(%)": _round(coverage),
                "항목": [{"구분": r["구분"], "매출(%)": _round(r["매출 비중(%)"]),
                        "유동인구(%)": _round(r["유동인구 비중(%)"])} for _, r in table.iterrows()],
            }
        city = df[(df[Q] == base_q) & (df["서비스_업종_코드"] == industry)]
        facts["서울 평균보다 뚜렷하게 높은 연령대"] = [
            {"구분": r["구분"], "매출(%)": _round(r["비중"]), "서울 평균(%)": _round(r["서울 비중"])}
            for _, r in standout_ages(cur, city).iterrows()]
    else:
        facts["주의"].append("이 상권·업종의 추정매출 데이터가 없음")
    if now["점포 수"] < SMALL_STORES:
        facts["주의"].append(f"점포 {SMALL_STORES}개 미만이라 비율 지표의 변동이 큼")
    facts["분석하지 않은 항목"] = ["임대료·운영비", "교통 접근성", "상주·직장인구", "기업 고유 경쟁력"]
    return facts


def observed_summary(f: dict) -> list[str]:
    """LLM 없이도 보여줄 수 있는 사실 요약."""
    def won(v):
        return "데이터 없음" if v is None else f"{v / 1e8:,.2f}억원"

    def pct(v):
        return "비교 불가" if v is None else f"{v:+.1f}%"

    lines = [
        f"분기 추정매출 {won(f['분기 추정매출(원)'])} (명목 성장률 {pct(f['명목 매출 성장률(%)'])})",
        f"점포 {f['점포 수']:,.0f}개 (증감 {pct(f['점포 수 증감률(%)'])}), 신규 개업 {f['개업 점포 수']}곳 / 폐점 {f['폐업 점포 수']}곳",
        "점포당 분기 매출 " + ("데이터 없음" if f['점포당 분기 매출(원)'] is None else f"{f['점포당 분기 매출(원)'] / 1e4:,.0f}만원"),
    ]
    for dim in SPECS:
        block = f.get(f"{dim} 비중")
        if block:
            items = [i for i in block["항목"] if i["매출(%)"] is not None]
            if items and dim == "시간대":
                top = max(items, key=lambda i: i["매출(%)"] / HOURS[i["구분"]])
                lines.append(f"1시간당 매출이 가장 많은 시간대: {top['구분']}시 (전체 매출의 {top['매출(%)']}%)")
            elif items:
                top = max(items, key=lambda i: i["매출(%)"])
                name = dim if dim == "성별" else f"{dim}별"
                lines.append(f"{name} 매출 비중이 가장 큰 구간: {top['구분']} {top['매출(%)']}%")
    return lines + f["주의"]


def rule_based_report(f: dict) -> str:
    """API 키 없이 쓰는 규칙 기반 보고서. LLM이 아니며, 입력 수치의 비교만 한다."""
    observed = [f"- {line}" for line in observed_summary(f)]
    meaning, ideas = [], []
    growth, stores = f["명목 매출 성장률(%)"], f["점포 수 증감률(%)"]
    if growth is None or stores is None:
        meaning.append("- 비교 분기 데이터가 부족해 매출·점포 추세는 판단하지 않습니다.")
    else:
        sales_word = "증가했고" if growth > 0 else "감소했고" if growth < 0 else "같고"
        store_word = "증가했습니다" if stores > 0 else "감소했습니다" if stores < 0 else "같습니다"
        meaning.append(f"- 명목 매출은 {sales_word}({growth:+.1f}%) 점포 수는 {store_word}({stores:+.1f}%). "
                       "두 지표의 인과관계는 이 데이터로 알 수 없습니다.")
    base = f["비교 기준"]
    group = f"서울의 {f['상권 유형']} {base['비교 상권 수']}곳(같은 업종) 중간값"
    mine, median = f["점포당 분기 매출(원)"], base["점포당 분기 매출 중앙값(원)"]
    if mine is not None and median:
        meaning.append(f"- 점포당 분기 매출 {mine / 1e4:,.0f}만원: {group} {median / 1e4:,.0f}만원의 {mine / median:.1f}배")
    mine, median = f["점포 밀도(개/km2)"], base["점포 밀도 중앙값(개/km2)"]
    if mine is not None and median:
        meaning.append(f"- 점포 밀도(1km²당 점포 수) {mine:,.0f}개: {group} {median:,.0f}개의 {mine / median:.1f}배")

    total, franchise = f["점포 수"], f["프랜차이즈 점포 수"]
    if total and f["분기 추정매출(원)"] is not None:
        share = franchise / total * 100
        way = "가맹본부 제휴를 먼저 검토" if share >= 50 else "개별 점포 직접 영업이나 도매 유통 경로를 먼저 검토"
        channel = f["채널 가설"]
        ideas.append(f"- 제안해 볼 상품({channel['채널']}): {channel['상품']} / 거래 방법: {channel['방식']}. "
                     f"확인할 것: {channel['지표']}.")
        ideas.append(f"- 영업 방식: 프랜차이즈 {franchise}개 / 전체 {total:,.0f}개({share:.0f}%)이므로 {way}합니다. "
                     "확인할 것: 주요 점포의 음료 구매 결정 주체 확인.")
    if f["분기 추정매출(원)"] is not None:
        ideas.append(f"- 시장 변화 확인: 이번 분기 신규 개업 {f['개업 점포 수']}곳, 폐점 {f['폐업 점포 수']}곳입니다. "
                     "유불리는 이 수치만으로 판단하지 않습니다. 확인할 것: 현장에서 업종 전환·신규 점포 확인.")
    ages = f.get("서울 평균보다 뚜렷하게 높은 연령대")
    if ages:
        top = ages[0]
        ideas.append(f"- 고객층(점포 전체 매출 기준이며 음료 구매자는 아님): {top['구분']}의 매출 비중({top['매출(%)']}%)이 서울 같은 업종 평균({top['서울 평균(%)']}%)보다 높습니다. 이에 맞춘 음료 구성·판촉물을 제안합니다. "
                     "확인할 것: 일부 거래처 시범 납품 후 재주문율.")
    times = f.get("시간대 비중")
    if times:
        items = [i for i in times["항목"] if i["매출(%)"] is not None]
        if items:
            peak = max(items, key=lambda i: i["매출(%)"] / HOURS[i["구분"]])
            ideas.append(f"- 방문 시간: 1시간당 매출이 가장 많은 {peak['구분']}시는 점포가 바쁠 수 있어 "
                         "이 시간을 피해 방문합니다. 확인할 것: 거래처별 선호 시간 확인.")
    days = f.get("요일 비중")
    if days:
        items = [i for i in days["항목"] if i["매출(%)"] is not None]
        if items:
            low = min(items, key=lambda i: i["매출(%)"])
            ideas.append(f"- 공동 판촉: 매출 비중이 가장 낮은 {low['구분']}({low['매출(%)']}%)에 거래처 공동 행사를 시험합니다. "
                         "확인할 것: 행사 전후 같은 요일 매출 비교.")
    if not ideas:
        ideas.append("- 매출 데이터가 없어 전략 가설을 만들지 않습니다.")
    risk = "- 이 보고서에 반영되지 않은 것: " + ", ".join(f["분석하지 않은 항목"])
    return "\n".join([f"# {f['상권']} · {f['업종']} ({f['분석 분기']})", "",
                      "## 확인된 사실", *observed, "", "## 비교해서 보면", *meaning, risk, "",
                      "## 영업 제안 (현장 확인 필요)", *ideas, "", "_데이터를 정해진 규칙으로 정리한 자동 요약입니다._"])


def build_prompt(facts: dict) -> str:
    return "다음 분석 결과로 방문 준비서를 작성해줘.\n\n" + json.dumps(facts, ensure_ascii=False, indent=2)


def generate_report(facts: dict, api_key: str | None = None) -> str:
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY가 설정되지 않았습니다.")
    body = {"model": os.environ.get("LLM_MODEL", DEFAULT_MODEL), "max_tokens": 4000,
            "system": SYSTEM, "messages": [{"role": "user", "content": build_prompt(facts)}]}
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as res:
        data = json.load(res)
    return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")


def unverified_numbers(report: str, facts: dict) -> list[str]:
    """보고서의 소수점 수치 중 입력 데이터에 없는 것(검토용 경고)."""
    source = {float(x) for x in re.findall(r"-?\d+\.?\d*", json.dumps(facts, ensure_ascii=False))}
    source |= {abs(x) for x in source}
    found = re.findall(r"\d+\.\d+", report.replace(",", ""))
    return sorted({n for n in found if float(n) not in source})
