import pandas as pd
import streamlit as st


def won(v):
    if pd.isna(v):
        return "데이터 없음"
    if abs(v) >= 1e12:
        return f"{v / 1e12:,.2f}조원"
    if abs(v) >= 1e8:
        return f"{v / 1e8:,.1f}억원"
    return f"{v / 1e4:,.0f}만원"


def num(v, digits=0, suffix=""):
    return "데이터 없음" if pd.isna(v) else f"{v:,.{digits}f}{suffix}"


def delta(v):
    return None if pd.isna(v) else f"{v:+.1f}%"


def cards(items):
    """items: (라벨, 값, 증감 문자열 또는 None)"""
    for col, (label, value, change) in zip(st.columns(len(items)), items):
        col.metric(label, value, change)
