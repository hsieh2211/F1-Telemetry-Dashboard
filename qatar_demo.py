"""Published links for the Qatar walkthrough."""
from urllib.parse import urlencode

import streamlit as st

from race_data import existing_path
from race_pace import laps_path
from site_navigation import BASE_URL, TABS, analysis_url, slug

QATAR = "Qatar Grand Prix"
IDENTITY = (2026, QATAR, "R")
DRIVERS = ("ANT", "RUS")
PIT = ("ANT", 11)


def demo_url(tab):
    if tab == "正式賽果":
        return BASE_URL + "?" + urlencode(dict(site_view="賽程與賽道", year=IDENTITY[0],
                                                event=slug(QATAR), session=IDENTITY[2]))
    return analysis_url(IDENTITY, DRIVERS, tab, large=True, pit=PIT if tab == TABS[1] else None)


def render_qatar_demo(root):
    if not (existing_path(root, *IDENTITY).is_file() and laps_path(root, *IDENTITY).is_file()):
        return
    with st.container(border=True, key="qatar_walkthrough"):
        st.subheader("卡達站賽事分析示範")
        st.write("從正賽結果認識兩位車手，再對照最快圈與安東內利第 11 圈的換胎紀錄。")
        results, fastest, pit = st.columns(3)
        results.link_button("1｜查看正賽結果", demo_url("正式賽果"), width="stretch")
        fastest.link_button("2｜比較 ANT／RUS 最快圈", demo_url(TABS[0]), width="stretch")
        pit.link_button("3｜查看 ANT 第 11 圈進站", demo_url(TABS[1]), width="stretch")
