import plotly.express as px
import streamlit as st

COLORS = ["#1F4E79", "#E08A1E", "#5B8C5A", "#8E6C9E"]


def _show(fig, title):
    """휴대폰에서도 깨지지 않도록 제목은 줄바꿈되는 본문 글자로, 범례는 그래프 위에 가로로 둔다."""
    st.markdown(f"**{title}**")
    fig.update_layout(margin=dict(l=0, r=0, t=40, b=0), legend_title_text="", height=360,
                      legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"))
    fig.update_xaxes(fixedrange=True, automargin=True)   # 손가락으로 넘길 때 확대되지 않게 고정
    fig.update_yaxes(fixedrange=True, automargin=True)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _labels(data, x):
    """가로축 글자가 눕지 않도록 긴 이름은 두 줄로 나눈다."""
    d = data.copy()
    if x == "기준_년분기_코드":
        d[x] = d[x].map(lambda q: f"{q // 10 % 100}년<br>{q % 10}분기")
    else:
        d[x] = d[x].astype(str).str.replace(" ", "<br>")
    return d


def _axes(fig, y):
    fig.update_xaxes(type="category", title="", tickangle=0)
    # 단위는 그래프 제목에 있으므로 세로축 제목은 빼서 폭을 확보한다.
    fig.update_yaxes(tickformat=",", title="", ticksuffix="%" if "%" in y else "")


def line(data, x, y, title, color=None):
    fig = px.line(_labels(data, x), x=x, y=y, color=color, markers=True, color_discrete_sequence=COLORS)
    _axes(fig, y)
    _show(fig, title)


def bar(data, x, y, title, color=None):
    fig = px.bar(_labels(data, x), x=x, y=y, color=color, barmode="group", color_discrete_sequence=COLORS)
    _axes(fig, y)
    _show(fig, title)


def area_map(data):
    fig = px.scatter_map(data, lat="위도", lon="경도", color="구분", hover_name="상권_코드_명",
                         hover_data={"자치구_코드_명": True, "선정 이유": True, "위도": False, "경도": False},
                         labels={"자치구_코드_명": "자치구", "선정 이유": "선정 근거"},
                         zoom=10, center={"lat": float(data["위도"].mean()), "lon": float(data["경도"].mean())},
                         map_style="open-street-map", color_discrete_sequence=COLORS)
    fig.update_traces(marker_size=10)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend_title_text="", height=560,
                      legend=dict(orientation="h", y=1.02, x=0))
    st.plotly_chart(fig, width="stretch")


def scatter(data, x, y, title, hover):
    fig = px.scatter(data, x=x, y=y, hover_name=hover, log_x=True, log_y=True,
                     opacity=0.55, color_discrete_sequence=COLORS)
    _show(fig, title)

