"""Published links for the Qatar walkthrough."""
import streamlit as st

from race_data import existing_path
from race_pace import laps_path
from season_results import get_classification, load_results
from site_navigation import RESULTS_TAB, TABS, analysis_url, calendar_url

QATAR = "Qatar Grand Prix"
IDENTITY = (2026, QATAR, "R")
DRIVERS = ("ANT", "RUS")
PIT = ("ANT", 11)


def demo_url(tab):
    if tab == RESULTS_TAB:
        return calendar_url(IDENTITY)
    return analysis_url(IDENTITY, DRIVERS, tab, large=True, pit=PIT if tab == TABS[1] else None)


def walkthrough_available(root):
    year, event, code = IDENTITY
    result = get_classification(load_results(root, year), event, code)
    return bool(result and existing_path(root, *IDENTITY).is_file() and laps_path(root, *IDENTITY).is_file())


def render_qatar_demo(root):
    if not walkthrough_available(root):
        return
    with st.container(border=True, key="qatar_walkthrough"):
        st.subheader("卡達站賽事分析示範", anchor="qatar-demo")
        st.write("從正賽結果認識兩位車手，再對照最快圈與安東內利第 11 圈的換胎紀錄。")
        results, fastest, pit = st.columns(3)
        results.link_button("1｜查看正賽結果", demo_url(RESULTS_TAB), width="stretch")
        fastest.link_button("2｜比較 ANT／RUS 最快圈", demo_url(TABS[0]), width="stretch")
        pit.link_button("3｜查看 ANT 第 11 圈進站", demo_url(TABS[1]), width="stretch")
