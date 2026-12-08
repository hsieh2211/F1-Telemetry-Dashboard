"""Render the season's published classifications and championship standings."""
import json
from html import escape

import streamlit as st

from season_profiles import load_profiles
from site_navigation import STANDINGS_TYPES, copy_link

STATUS_LABELS = {
    "NC": "未列名",
    "DNF": "未完賽",
    "DNS": "未起跑",
    "DSQ": "取消資格",
    "DQ": "取消資格",
    "EX": "取消資格",
    "DNQ": "未晉級",
    "WD": "退賽",
    "RT": "退賽",
}


@st.cache_data(show_spinner=False, max_entries=4)
def read_results(path, modified_at, year):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["year"] != year:
        raise ValueError("賽果資料的年份不符")
    return data


def load_results(root, year):
    path = root / "data" / f"results_{year}.json"
    try:
        return read_results(path, path.stat().st_mtime_ns, year)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def get_classification(data, event, code):
    return data["events"].get(event, {}).get(code) if data else None


def classification_value(value):
    if value in STATUS_LABELS:
        return STATUS_LABELS[value]
    if value.startswith("+") and value.endswith((" lap", " laps")):
        return f"落後 {value.split()[0][1:]} 圈"
    return value or "—"


def name_maps(root, year):
    profiles = load_profiles(root, year)
    drivers = {code: info["name_zh"] for code, info in profiles["drivers"].items()}
    teams = {info["name"]: info["name_zh"] for info in profiles["teams"].values()}
    return drivers, teams


def table(headers, rows, label):
    heading = "".join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = "".join(
        f'<tr><td>{position}</td><th scope="row">{driver}</th>'
        + "".join(f"<td>{value}</td>" for value in details) + "</tr>"
        for position, driver, *details in rows
    )
    st.html(f"""
      <style>
        .fp-results-table {{width:100%;border-collapse:collapse;line-height:1.45}}
        .fp-results-table th,.fp-results-table td {{padding:.55rem .45rem;border-bottom:1px solid #34445b;text-align:left}}
        .fp-results-table th {{color:var(--st-text-color);font-weight:600}}
        .fp-results-table tbody th {{font-weight:400;overflow-wrap:anywhere}}
        .fp-results-table th:first-child,.fp-results-table td:first-child {{width:3.5rem}}
        .fp-results-table td {{font-variant-numeric:tabular-nums}}
        .fp-results-table thead th:not(:nth-child(2)),.fp-results-table td {{white-space:nowrap}}
        .fp-results-table small {{display:block;opacity:.78}}
        @media(max-width:475px) {{
            .fp-results-table {{font-size:.88rem}}
            .fp-results-table th,.fp-results-table td {{padding:.45rem .25rem}}
            .fp-results-table th:first-child,.fp-results-table td:first-child {{width:auto}}
        }}
      </style>
      <table class="fp-results-table" aria-label="{escape(label)}"><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table>
    """)


def driver_cell(row, drivers, teams):
    name = drivers.get(row["code"], row["name"])
    team = teams.get(row["team"], row["team"])
    return f'<strong>{escape(name)}</strong><small>{escape(row["code"])} · {escape(team)}</small>'


def render_classification(root, year, title, code, result, checked_on, share_url):
    session_name = {"R": "正賽", "Q": "排位賽", "S": "衝刺賽"}[code]
    heading = f"{title} · {session_name}結果"
    st.subheader(heading)
    if result is None:
        st.info("這個場次的正式賽果尚未收錄。")
        return
    drivers, teams = name_maps(root, year)
    leaders = result["rows"][:1] if code == "Q" else result["rows"][:3]
    cards = []
    for row in leaders:
        if not row["position"].isdigit():
            continue
        name = escape(drivers.get(row["code"], row["name"]))
        team = escape(teams.get(row["team"], row["team"]))
        label = "排位第 1" if code == "Q" else f'第 {row["position"]} 名'
        detail = next((time for time in reversed(row["times"]) if time), "") if code == "Q" else row["time"]
        cards.append(f'<li><span>{label}</span><strong>{name}</strong>'
                     f'<small>{team} · {escape(classification_value(detail))}</small></li>')
    if cards:
        st.html(f'<ul class="fp-results-leaders" aria-label="本場領先車手">{"".join(cards)}</ul>')
    rows = []
    if code == "Q":
        headers = ("名次", "車手／車隊", "Q1", "Q2", "Q3")
    else:
        headers = ("名次", "車手／車隊", "用時／差距", "積分")
    for row in result["rows"]:
        identity = [escape(classification_value(row["position"])), driver_cell(row, drivers, teams)]
        if code == "Q":
            details = [escape(classification_value(value)) for value in row["times"]]
        else:
            detail = escape(classification_value(row["time"]))
            if row["laps"] is not None:
                detail += f'<small>{row["laps"]} 圈</small>'
            points = "—" if row["points"] is None else str(row["points"])
            details = [detail, escape(points)]
        rows.append(identity + details)
    if code == "Q":
        st.caption("名次依排位賽分類顯示。空白計時以「—」表示；若要查起跑位置，請看官方起跑順位。")
    else:
        st.caption("冠軍欄顯示完賽用時，其餘顯示相對差距或完賽狀態。")
    st.markdown(f'[查看 Formula 1 官方賽果]({result["source"]}) · 核對日期 {checked_on}')
    copy_link(share_url, "複製本場賽果連結", "賽果連結")
    table(headers, rows, heading)


def render_standings_tables(group, is_driver, drivers, teams):
    leader_points = group[0]["points"]
    cards, rows = [], []
    for rank, row in enumerate(group):
        position, points = row["position"], row["points"]
        team = escape(teams.get(row["team"], row["team"]))
        if is_driver:
            name = escape(drivers.get(row["code"], row["name"]))
            identity = driver_cell(row, drivers, teams)
        else:
            name = identity = team
        if rank < 3:
            gap = leader_points - points
            if rank == 0 and len(group) > 1:
                lead = points - group[1]["points"]
                summary = f"領先第 2 名 {lead} 分" if lead else "與第 2 名同分"
            elif rank == 0:
                summary = "第 1 名"
            else:
                summary = f"距榜首 {gap} 分" if gap else "與榜首同分"
            team_label = f"<small>{team}</small>" if is_driver else ""
            cards.append(f'''
                <li>
                  <span class="fp-podium-rank">第 {position} 名</span>
                  <h3>{name}</h3>{team_label}
                  <div class="fp-podium-points">{points}<span> 分</span></div>
                  <p>{summary}</p>
                </li>
            ''')
        gap_above = group[rank - 1]["points"] - points if rank else None
        if gap_above is None:
            gap_text = "—"
        elif gap_above == 0:
            gap_text = "同分"
        else:
            gap_text = f"{gap_above} 分"
        gap_style = ' class="fp-close-gap"' if gap_above == 1 else ""
        points_share = points / leader_points if leader_points else 0
        rows.append(f'''
            <tr>
              <td>{position}</td><th scope="row">{identity}</th>
              <td><meter min="0" max="1" value="{points_share:.6f}" aria-hidden="true"></meter><strong>{points}</strong></td>
              <td{gap_style}>{gap_text}</td>
            </tr>
        ''')
    st.html(f'<ol class="fp-podium" aria-label="積分前三名">{"".join(cards)}</ol>')
    st.subheader("完整排名")
    identity_label = "車手／車隊" if is_driver else "車隊"
    st.html(f'''
        <table class="fp-standings-table">
          <thead><tr>
            <th scope="col">名次</th><th scope="col">{identity_label}</th>
            <th scope="col">全年積分</th><th scope="col">與前一名差距</th>
          </tr></thead>
          <tbody>{"".join(rows)}</tbody>
        </table>
    ''')


def render_standings(root, year):
    with st.container(key="season_standings"):
        st.html("<style>" + (root / "standings.css").read_text(encoding="utf-8") + "</style>")
        st.title(f"{year} 年終積分榜")
        data = load_results(root, year)
        if data is None:
            st.info("年終積分榜暫時無法讀取。")
            return
        with st.container(key="standings_picker"):
            selected = st.radio(
                "積分榜類型", STANDINGS_TYPES, horizontal=True,
                key="standings_type", label_visibility="collapsed",
            )
        drivers, teams = name_maps(root, year)
        is_driver = selected == "車手"
        standings = data["standings"]
        group = standings["drivers" if is_driver else "teams"]
        if note := standings.get("note"):
            st.caption(note)
        st.markdown(f'[FIA 第 64 號文件]({standings["source"]}) · 核對日期 {data["checked_on"]}')
        render_standings_tables(group, is_driver, drivers, teams)
