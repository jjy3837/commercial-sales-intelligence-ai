"""화면 위에 보여줄 요약 문장. 데이터에서 계산한 사실만 쓰고 좋고 나쁨은 판단하지 않는다."""
import numpy as np
import pandas as pd

from . import competition_analysis as comp
from . import consumer_analysis as cons
from . import market_analysis as market
from .config import AREA, HOURS, SMALL_STORES, quarter_label


MIN_CLOSED = 5   # 우선 확인 상권의 최소 폐점 수


def _eok(v):
    return f"{v / 1e12:,.2f}조원" if v >= 1e12 else f"{v / 1e8:,.1f}억원"


def _change(rate):
    if pd.isna(rate):
        return "비교할 자료가 없습니다"
    if round(rate, 1) == 0:
        return "거의 같습니다"
    return f"{abs(rate):.1f}% {'증가했습니다' if rate > 0 else '감소했습니다'}"


def market_lines(sel, base_q, comp_q):
    """sel: 업종 하나, 여러 분기."""
    cur = sel[sel["기준_년분기_코드"] == base_q].dropna(subset=["당월_매출_금액"])
    total = cur["당월_매출_금액"].sum()
    if not total:
        return []
    rate = market.growth(sel, base_q, comp_q)[0]
    lines = [f"분기 추정매출은 {_eok(total)}이며, 같은 상권끼리 비교하면 비교 분기보다 {_change(rate)}."]
    by_type = cur.groupby("상권_구분_코드_명")["당월_매출_금액"].sum()
    if len(by_type) > 1:
        lines.append(f"상권 유형 중 매출이 가장 큰 곳은 {by_type.idxmax()}으로 전체의 {by_type.max() / total:.0%}입니다.")
    by_area = cur.groupby(AREA)["당월_매출_금액"].sum()
    if len(by_area) > 10:
        lines.append(f"매출 상위 10개 상권이 전체 {len(by_area):,}곳 매출의 {by_area.nlargest(10).sum() / total:.0%}를 차지합니다.")
    return lines


def competition_lines(sel, base_q, comp_q):
    cur = sel[sel["기준_년분기_코드"] == base_q]
    if cur.empty:
        return []
    now = comp.summarize(cur)
    rate = market.growth(sel, base_q, comp_q, "전체_점포_수")[0]
    lines = [f"점포는 {now['점포 수']:,.0f}개이며 비교 분기보다 {_change(rate)}."]
    opened, closed = now["개업률(%)"], now["폐업률(%)"]
    if pd.notna(opened) and pd.notna(closed):
        relation = "같습니다" if round(opened, 1) == round(closed, 1) else ("높습니다" if opened > closed else "낮습니다")
        lines.append(f"개업률 {opened:.1f}%, 폐점률 {closed:.1f}%로 개업률이 폐점률{'과' if relation == '같습니다' else '보다'} {relation}.")
    areas = comp.area_table(cur)
    areas = areas[areas["전체_점포_수"] >= SMALL_STORES].dropna(subset=["점포 밀도"])
    if len(areas) > 1:
        top = areas.loc[areas["점포 밀도"].idxmax()]
        lines.append(f"점포 밀도가 가장 높은 상권은 {top['상권_코드_명']}({top['점포 밀도']:,.0f}개/km², 점포 {top['전체_점포_수']:.0f}개)입니다.")
    return lines


def consumer_lines(cur):
    lines = []
    for dim, label in [("성별", "성별"), ("연령대", "연령대"), ("요일", "요일"), ("시간대", "시간대")]:
        table = cons.shares(cur, dim)[0].set_index("구분")
        sales = table["매출 비중(%)"].dropna()
        if sales.empty:
            continue
        if dim == "시간대":
            name = (sales / sales.index.map(HOURS)).idxmax()
            line = f"{label}: 1시간당 결제가 가장 많은 때는 **{name}시**(전체 결제의 {sales[name]:.0f}%)입니다."
        else:
            name = sales.idxmax()
            line = f"{label}: 결제 금액 1위는 **{name}**({sales[name]:.0f}%)입니다."
        people = table.loc[name, "유동인구 비중(%)"]
        if pd.notna(people):
            line += f" 유동인구 비중은 {people:.0f}%입니다."
        lines.append(line)
    return lines


def _areas(cur, column, label, n=5):
    """column 값이 큰 상권 n곳의 표."""
    top = cur[cur[column] > 0].nlargest(n, [column, "전체_점포_수"])
    return pd.DataFrame({"상권": top["상권_코드_명"], "자치구": top["자치구_코드_명"],
                         label: top[column].astype(int), "전체 점포": top["전체_점포_수"].astype(int)})


def watch_areas(cur, rate):
    """같은 분기의 서울 평균 폐점률(rate)로 구한 예상보다 폐점이 뚜렷하게 많은 상권.

    기준: 폐점 MIN_CLOSED곳 이상이면서 예상 + 2×√예상 초과. 위험 판정이 아니라 확인 순서를 정하는 용도다.
    """
    expected = cur["전체_점포_수"] * rate
    hit = (cur["폐업_점포_수"] >= MIN_CLOSED) & (cur["폐업_점포_수"] > expected + 2 * np.sqrt(expected))
    d = cur[hit].assign(_e=expected[hit], _x=cur.loc[hit, "폐업_점포_수"] - expected[hit])
    d = d.sort_values("_x", ascending=False)
    return pd.DataFrame({"상권": d["상권_코드_명"], "자치구": d["자치구_코드_명"],
                         "폐점": d["폐업_점포_수"].astype(int), "예상 폐점": d["_e"].round(1),
                         "전체 점포": d["전체_점포_수"].astype(int)})


def sales_insights(sel, base_q, comp_q, city=None):
    """city: 자치구·상권 필터를 적용하지 않은 같은 업종 자료(서울 평균 계산용). 없으면 sel을 쓴다.

    영업 담당자용 인사이트. 근거는 데이터에서 계산한 사실, 할 일은 현장에서 확인할 제안이다.

    항목: title, implication(시사점), label·value(핵심 수치), note(보충 근거), table(표 또는 None),
    actions(세부 전략), source(자료)
    """
    cur = sel[sel["기준_년분기_코드"] == base_q]
    out = {}
    if cur.empty:
        return out

    def card(key, title, implication, label, value, actions, note="", table=None, data="추정매출"):
        out[key] = {"title": title, "implication": implication, "label": label, "value": value, "note": note,
                    "table": table, "actions": actions,
                    "source": f"자료: 서울시 상권분석서비스 {data}, {quarter_label(base_q)}"}

    before = sel[sel["기준_년분기_코드"] == comp_q]

    def compared(column):
        """비교 분기 대비 건수 변화. 두 분기에 모두 있는 상권만 센다."""
        areas = set(cur["상권_코드"]) & set(before["상권_코드"])
        now = cur[cur["상권_코드"].isin(areas)][column].sum()
        then = before[before["상권_코드"].isin(areas)][column].sum()
        if not then:
            return ""
        text = f"비교 분기({quarter_label(comp_q)}) {then:,.0f}곳 → {now:,.0f}곳 ({(now - then) / then:+.1%})"
        if now != cur[column].sum():
            text += ". 두 분기 모두 자료가 있는 상권만 비교해 위 수치와 다릅니다."
        return text

    def spread(column, total_count):
        """건수가 상위 5개 상권에 몰려 있는지."""
        if cur["상권_코드"].nunique() <= 5:
            return ""
        share = cur.groupby("상권_코드")[column].sum().nlargest(5).sum() / total_count
        if share >= 0.3:
            return f"상위 5개 상권부터 방문하는 것이 효율적입니다. 새 점포의 {share:.0%}가 이 상권들에 있습니다."
        return f"새 거래처는 지역을 나눠 찾아야 합니다. 새 점포가 여러 상권에 흩어져 있습니다(상위 5개 상권에 {share:.0%}뿐)."

    districts = cur.groupby("자치구_코드_명")["당월_매출_금액"].sum()
    total = districts.sum()
    if len(districts) > 3 and total:
        big = districts.nlargest(3)
        rates = market.growth_by(sel, base_q, comp_q, "자치구_코드_명").set_index("자치구_코드_명")["성장률(%)"]
        table = pd.DataFrame({"자치구": big.index, "분기 매출(억원)": (big / 1e8).round(0).astype(int).to_numpy(),
                              "매출 비중(%)": (big / total * 100).round(1).to_numpy(),
                              "성장률(%)": rates.reindex(big.index).round(1).to_numpy()})
        actions = [f"**{', '.join(big.index)}**부터 담당자와 방문 주기 결정"]
        rates = rates[districts[districts >= districts.median()].index].dropna()
        note = ""
        if len(rates) and rates.max() > 0:
            note = f"증가율 1위(매출 중간 이상 자치구): {rates.idxmax()} {rates.max():+.1f}%"
            actions.append(f"**{rates.idxmax()}**는 증가 원인과 추가 거래처 확인")
        share = big.sum() / total
        implication = (f"상위 3개 자치구부터 공략하는 것이 효율적입니다. 매출의 {share:.0%}가 이 3곳에서 나옵니다."
                       if share >= 0.5 else
                       f"상위 3개 자치구 밖의 지역도 영업 대상에 넣어야 합니다. "
                       f"매출의 {1 - share:.0%}가 나머지 {len(districts) - 3}개 자치구에서 나옵니다.")
        card("region", "담당 지역 배분", implication, "매출 상위 3개 자치구의 비중", f"{share:.0%}", actions, note, table)

    single = cur["상권_코드"].nunique() == 1
    chain = (cur["서비스_업종_코드"] == "CS300002").all()   # 편의점은 본부 단위 거래가 일반적
    opened, closed = cur["개업_점포_수"].sum(), cur["폐업_점포_수"].sum()
    if opened > 0:
        gap = opened - closed
        balance = f"이번 분기 신규 개업 {opened:,.0f}곳, 폐점 {closed:,.0f}곳"
        if abs(gap) / cur["전체_점포_수"].sum() < 0.01:
            balance += "으로 전체 점포 규모는 거의 그대로입니다."
        else:
            balance += f"으로 {'신규 개업' if gap > 0 else '폐점'}이 {abs(gap):,.0f}곳 더 많습니다."
        head = ("" if single else spread("개업_점포_수", opened)) or (
            f"새로 문을 연 {opened:,.0f}곳을 방문해 거래 가능성을 확인할 필요가 있습니다.")
        card("new", "신규 거래처 후보", head,
             "이번 분기 신규 개업 점포", f"{opened:,.0f}곳",
             ["본부에서 입점을 정하는 경우가 많으므로 **본부 영업 담당**과 협의",
              "신규점의 취급·진열 여부 확인"] if chain else
             ["신규 점포의 **음료 납품처와 진열 현황** 확인", "확인 후 신규 거래 제안"],
             "\n\n".join(filter(None, [balance, compared("개업_점포_수")])), None if single else _areas(cur, "개업_점포_수", "신규 개업"), "점포")
    if closed > 0:
        base = (sel if city is None else city)
        base = base[base["기준_년분기_코드"] == base_q]
        rate = base["폐업_점포_수"].sum() / base["전체_점포_수"].sum()
        watch = watch_areas(cur, rate)
        if single:
            head = (f"이번 분기 {closed:,.0f}곳이 폐점했고, 우선 확인 기준에 {'해당합니다' if len(watch) else '해당하지 않습니다'}."
                    " 위험 여부는 현장 정보와 함께 판단해 주세요.")
        elif len(watch):
            head = (f"우선 확인 상권 {len(watch):,}곳의 거래처부터 확인하는 것을 권장합니다. "
                    "서울 평균보다 폐점이 뚜렷하게 많은 곳이며, 위험 여부는 담당자가 판단해 주세요.")
        else:
            head = f"이번 분기 {closed:,.0f}곳이 폐점했습니다. 우선 확인 기준에 해당하는 상권은 없습니다."
        basis = (f"우선 확인 기준: 폐점 {MIN_CLOSED}곳 이상이면서 예상(서울 평균 폐점률 {rate:.1%} 적용)보다 뚜렷하게 많은 상권")
        card("close", "기존 거래처 관리", head, "이번 분기 폐점 점포", f"{closed:,.0f}곳",
             ["취급 점포 감소가 **발주량**에 미치는 영향 확인"] if chain else
             ["우선 확인 상권의 거래처 **영업 여부** 확인" if not single else "이 상권 거래처의 **영업 여부** 확인",
              "확인 결과에 따라 **재고·미수금** 점검 여부 결정"] if len(watch) else
             ["정기 방문 때 거래처의 **영업 여부** 확인", "폐점한 거래처가 있으면 **재고·미수금** 점검"],
             "\n\n".join(filter(None, [compared("폐업_점포_수"), basis])),
             watch if len(watch) and not single else None, "점포")

    time = cons.shares(cur, "시간대")[0].set_index("구분")["매출 비중(%)"].dropna()
    if len(time):
        hourly = time / time.index.map(HOURS)
        peak = hourly.idxmax()
        top = time[hourly.nlargest(3).index]
        card("time", "납품·방문 시간", f"납품·진열은 {peak.split('~')[0]}시 전에 마치는 것을 권장합니다. {peak}시에 결제가 가장 몰립니다(전체 결제의 {time[peak]:.0f}%).",
             f"{peak}시 결제 비중", f"{time[peak]:.0f}%",
             [f"납품과 진열은 **{peak.split('~')[0]}시 전**에 완료",
              f"점주 상담은 **{peak}시를 피해** 잡는 것을 검토"],
             "시간 구간의 길이가 달라 1시간당 결제 비중이 큰 순서로 골랐습니다.",
             table=pd.DataFrame({"시간대": [f"{i}시" for i in top.index], "결제 비중(%)": top.round(1).to_numpy()}))

    age = cons.shares(cur, "연령대")[0].set_index("구분")
    gap = (age["매출 비중(%)"] - age["유동인구 비중(%)"]).dropna()
    if len(gap) and gap.max() >= 3:
        name = gap.idxmax()
        paid, passed = age.loc[name, "매출 비중(%)"], age.loc[name, "유동인구 비중(%)"]
        card("target", "판촉 대상 제안", f"{name}를 판촉 시험 대상으로 검토할 만합니다. 유동인구의 {age.loc[name, '유동인구 비중(%)']:.0f}%인데 결제 금액의 {age.loc[name, '매출 비중(%)']:.0f}%를 차지합니다.",
             f"{name} 결제 비중", f"{paid:.0f}%",
             [f"**{name}** 대상 제품·판촉을 일부 거래처에서 소규모로 시험"],
             f"유동인구 비중 {passed:.0f}%보다 {paid - passed:.0f}%포인트 높음. 점포 전체 결제 기준이며 음료 선호는 아닙니다.",
             data="추정매출·유동인구")
    return out
