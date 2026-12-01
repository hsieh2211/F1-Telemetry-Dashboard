"""A fixed Qatar example for live project demonstrations."""
from urllib.parse import urlencode

import streamlit as st

from race_data import existing_path
from race_pace import laps_path
from site_navigation import BASE_URL

QATAR = "Qatar Grand Prix"


def demo_url(tab):
    query = urlencode({"site_view": "數據分析", "year": "2026", "event": "qatar_grand_prix",
                       "session": "R", "a": "ANT", "b": "RUS", "large": "1", "analysis_tab": tab})
    return BASE_URL + "?" + query


def render_qatar_demo(root):
    if not (existing_path(root, 2026, QATAR, "R").is_file() and laps_path(root, 2026, QATAR, "R").is_file()):
        return
    with st.container(border=True):
        st.subheader("卡達站賽事分析示範")
        st.write("用 ANT 與 RUS 的最快圈觀察差異，再看 ANT 第 11 圈進站前後的胎種、胎齡與圈速。")
        fastest, pit = st.columns(2)
        fastest.link_button("比較兩位車手的最快圈", demo_url("最快圈比對"), width="stretch")
        pit.link_button("查看正賽進站前後", demo_url("整場節奏與輪胎"), width="stretch")
