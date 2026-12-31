import plotly.express as px
import streamlit as st

from src.config import quarter_label

COLORS = ["#1F4E79", "#E08A1E", "#5B8C5A", "#8E6C9E"]


def _show(fig):
    fig.update_layout(margin=dict(l=10, r=10, t=50, b=10), legend_title_text="", height=360)
    st.plotly_chart(fig, width="stretch")


def line(data, x, y, title, color=None):
    d = data.copy()
    if x == "기준_년분기_코드":
        d[x] = d[x].map(quarter_label)
    fig = px.line(d, x=x, y=y, color=color, title=title, markers=True, color_discrete_sequence=COLORS)
    fig.update_xaxes(type="category", title="")
    fig.update_yaxes(tickformat=",")
    _show(fig)


def bar(data, x, y, title, color=None):
    d = data.copy()
    if x == "기준_년분기_코드":
        d[x] = d[x].map(quarter_label)
    fig = px.bar(d, x=x, y=y, color=color, barmode="group", title=title, color_discrete_sequence=COLORS)
    fig.update_xaxes(type="category", title="")
    fig.update_yaxes(tickformat=",")
    _show(fig)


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
    fig = px.scatter(data, x=x, y=y, hover_name=hover, title=title, log_x=True, log_y=True,
                     opacity=0.55, color_discrete_sequence=COLORS)
    _show(fig)

