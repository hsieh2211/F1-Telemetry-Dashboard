"""Dedicated destinations reuse the site's season-scoped content and data."""
import streamlit as st
from race_data import read_catalogue, existing_path, SESSION_NAMES
from race_guide import load_guides, render_race_guide
from homepage import beginner_section, render_glossary
from season_content import load_season_content
from season_profiles import render_profiles
from site_navigation import CALENDAR_TABS, GUIDE_TAB, RESULTS_TAB, calendar_url, copy_link, go_to
from race_pace import laps_path
from season_results import get_classification, load_results, render_classification
from qatar_demo import IDENTITY as QATAR_RACE, demo_url, walkthrough_available


def calendar_event_label(event, guides):
    title = guides['events'].get(event['event'], {}).get('title', event['event'])
    return f"第 {event['round']} 站 · {title}"


def section_style(root):
    st.html('<style>'+(root/'homepage.css').read_text(encoding='utf-8')+'</style>')


def render_calendar(root):
    section_style(root)
    st.title('2026 賽程與賽道')
    st.write('選一站查看正式賽果、台灣時間與觀賽重點。')
    catalogue=read_catalogue(root/'data/schedule_2026.json')
    year = catalogue['year']
    guides=load_guides(root)
    events=catalogue['events']
    if st.session_state.get('home_event') not in range(len(events)):
        st.session_state['home_event'] = min(17, len(events) - 1)
    left,right=st.columns([2,1])
    index=left.selectbox('選擇 2026 分站',range(len(events)),key='home_event',
                         format_func=lambda i:calendar_event_label(events[i], guides))
    event=events[index]
    codes=[code for code in SESSION_NAMES if code in event['sessions']]
    if st.session_state.get('home_session') not in codes:
        st.session_state['home_session']='R'
    data = load_results(root, year)
    classifications = {code: get_classification(data, event["event"], code) for code in codes}
    fastest = {code: existing_path(root, year, event["event"], code).is_file() for code in codes}
    lap_data = {code: code in ("R", "S") and laps_path(root, year, event["event"], code).is_file() for code in codes}

    def session_label(code):
        coverage = [label for present, label in (
            (classifications[code], "賽果"), (fastest[code], "最快圈"), (lap_data[code], "逐圈資料")
        ) if present]
        return f"{SESSION_NAMES[code]} · {'／'.join(coverage) if coverage else '待收錄'}"

    code = right.selectbox("場次", codes, format_func=session_label, key="home_session")
    identity = (year, event["event"], code)
    exists, has_laps = fastest[code], lap_data[code]
    action, status = st.columns([1, 2])
    action.button(
        '分析這個場次', key='calendar_analysis', on_click=go_to,
        args=('數據分析',), disabled=not exists, type='primary',
    )
    if identity == QATAR_RACE and exists and has_laps:
        status.link_button("下一步｜比較 ANT／RUS 最快圈", demo_url("最快圈比對"))
    elif not exists:
        status.caption('這個場次尚無可比較的最快圈。')
    elif has_laps:
        status.caption('可查看最快圈、逐圈節奏與輪胎策略。')
    else:
        status.caption('可比較兩位車手的最快圈。')
    results, guide = st.tabs(CALENDAR_TABS, key="calendar_tab", on_change="rerun")
    if results.open:
        with results:
            result = classifications[code]
            title = guides["events"].get(event["event"], {}).get("title", event["event"])
            render_classification(root, year, title, code, result,
                                  data["checked_on"] if data else None, calendar_url(identity, RESULTS_TAB))
    if guide.open:
        with guide:
            render_race_guide(event,code,guides,catalogue)
            copy_link(calendar_url(identity, GUIDE_TAB), "複製本站賽程連結", "賽程連結")


def render_learning(root):
    section_style(root)
    st.title('2026 車迷入門')
    st.write('從基本問題開始，查名詞、認識車手與規則，再用真實數據練習判讀。')
    st.html("""
      <nav class="fp-learning-links" aria-label="入門指南目錄">
        <a href="#getting-started">第一次看 F1</a>
        <a href="#data-glossary">讀圖與名詞</a>
        <a href="#season-profiles">車手與車隊</a>
      </nav>
    """)
    beginner_section()
    render_glossary()
    if walkthrough_available(root):
        with st.container(border=True):
            st.subheader("用卡達站練習讀圖")
            fastest, pit = st.columns(2)
            fastest.link_button("讀時間差｜ANT／RUS 最快圈", demo_url("最快圈比對"), width="stretch")
            pit.link_button("讀輪胎策略｜ANT 第 11 圈進站", demo_url("整場節奏與輪胎"), width="stretch")
    render_profiles(root,2026,{})
    with st.expander('2026 賽車與規則'):
        learning=load_season_content(root,2026,'learning')
        st.caption(f"適用賽季：2026｜來源核對：{learning['checked_on']}。完整規定以 FIA 文件與當站公告為準。")
        for item in learning['rules']:
            st.markdown(f"**{item['title']}**")
            st.write(item['explanation'])
            st.caption(item['observe'])
        for source in learning['sources']:
            st.markdown(f"[{source['title']}]({source['url']})")

    st.button("前往數據分析", key="learn_analysis", on_click=go_to, args=("數據分析",))
