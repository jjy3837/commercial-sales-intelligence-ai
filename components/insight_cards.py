"""영업 전략 제안 배치. 맨 위 핵심 시사점 요약, 카드 안 순서는 시사점 → 근거 → 세부 전략."""
import streamlit as st

from components.tables import _commas


def _card(item):
    with st.container(border=True):
        st.subheader(item["title"])
        st.info(f"**시사점** · {item['implication']}")
        st.metric(f"근거 · {item['label']}", item["value"])
        if item["note"]:
            st.markdown(item["note"])
        if item["table"] is not None:
            st.dataframe(item["table"], hide_index=True, width="stretch", column_config=_commas(item["table"]))
        st.markdown("**세부 전략**\n" + "\n".join(f"- {a}" for a in item["actions"]))
        st.caption(item["source"])


def render(found, keys):
    """keys 순서대로 한 줄에 카드 두 장씩. 카드가 한 장이면 전체 너비를 쓴다."""
    items = [found[k] for k in keys if k in found]
    if not items:
        return
    st.header("영업 전략 제안")
    st.caption("시사점과 근거는 데이터에서 계산한 값이고, 세부 전략은 현장 확인이 필요한 제안입니다.")
    if len(items) > 2:
        with st.container(border=True):
            st.markdown("**핵심 시사점**\n" + "\n".join(f"- **{i['title']}**: {i['implication']}" for i in items))
    for start in range(0, len(items), 2):
        if len(items) == 1:
            _card(items[0])
            continue
        for column, item in zip(st.columns(2), items[start:start + 2]):
            with column:
                _card(item)
