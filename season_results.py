"""Render the season's published classifications and championship standings."""
import json
from html import escape

import streamlit as st

from season_profiles import load_profiles

STATUS_LABELS = {
    "NC": "未列名",
    "DNF": "未完賽",
    "DNS": "未起跑",
    "DSQ": "取消資格",
    "DQ": "取消資格",
    "EX": "取消資格",
    "DNQ": "未晉級",
    "WD": "退賽",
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


def table(headers, rows):
    heading = "".join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>"
        for row in rows
    )
    st.html(f"""
      <style>
        .fp-results-table {{width:100%;border-collapse:collapse;line-height:1.45}}
        .fp-results-table th,.fp-results-table td {{padding:.55rem .45rem;border-bottom:1px solid #34445b;text-align:left}}
        .fp-results-table th {{color:var(--st-text-color);font-weight:600}}
        .fp-results-table th:first-child,.fp-results-table td:first-child {{width:3.5rem}}
        .fp-results-table td:not(:nth-child(2)) {{font-variant-numeric:tabular-nums}}
        .fp-results-table small {{display:block;opacity:.78}}
        @media(max-width:475px) {{
            .fp-results-table {{font-size:.88rem}}
            .fp-results-table th,.fp-results-table td {{padding:.45rem .25rem}}
            .fp-results-table th:first-child,.fp-results-table td:first-child {{width:auto}}
        }}
      </style>
      <table class="fp-results-table"><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table>
    """)


def driver_cell(row, drivers, teams):
    name = drivers.get(row["code"], row["name"])
    team = teams.get(row["team"], row["team"])
    return f'<strong>{escape(name)}</strong><small>{escape(row["code"])} · {escape(team)}</small>'


def render_classification(root, year, event, code):
    data = load_results(root, year)
    result = data["events"].get(event, {}).get(code) if data else None
    if result is None:
        st.info("這個場次的正式賽果尚未收錄。")
        return
    drivers, teams = name_maps(root, year)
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
    st.markdown(f'[查看 Formula 1 官方賽果]({result["source"]})')
    table(headers, rows)


def render_standings(root, year):
    st.title(f"{year} 年終積分榜")
    data = load_results(root, year)
    if data is None:
        st.info("年終積分榜暫時無法讀取。")
        return
    st.caption(f'依 FIA 官方順位列出，核對日期 {data["checked_on"]}。')
    if note := data["standings"].get("note"):
        st.info(note)
    selected = st.radio("積分榜類型", ("車手", "車隊"), horizontal=True, key="standings_type")
    drivers, teams = name_maps(root, year)
    is_driver = selected == "車手"
    group = data["standings"]["drivers" if is_driver else "teams"]
    rows = []
    for row in group:
        name = driver_cell(row, drivers, teams) if is_driver else escape(teams.get(row["team"], row["team"]))
        rows.append((str(row["position"]), name, escape(str(row["points"]))))
    table(("名次", "車手／車隊" if is_driver else "車隊", "全年積分"), rows)
    st.markdown(f'[查看 FIA 年終積分文件]({data["standings"]["source"]})')
