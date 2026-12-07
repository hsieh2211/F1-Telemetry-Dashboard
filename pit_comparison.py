"""Show recorded laps around a pit entry and its adjacent exit."""
from html import escape

import pandas as pd
import streamlit as st

from race_pace import pace_rows


def pit_visits(driver_laps):
    """Pair recorded entries and exits only within the same or next lap."""
    visits = {}
    records = driver_laps.set_index("lap")
    for entry in driver_laps[driver_laps.pit_in_seconds.notna()].itertuples():
        for number in (entry.lap, entry.lap + 1):
            if number not in records.index:
                continue
            exit_time = records.at[number, "pit_out_seconds"]
            next_entry = records.at[number, "pit_in_seconds"]
            if number != entry.lap and pd.notna(next_entry) and pd.notna(exit_time) and next_entry <= exit_time:
                continue
            if pd.notna(exit_time) and exit_time >= entry.pit_in_seconds:
                visits[int(entry.lap)] = int(number)
                break
    return visits


def comparison_rows(driver_laps, entry_lap, exit_lap, tyres):
    records = pace_rows(driver_laps).set_index("lap")
    checkpoints = [(entry_lap - 1, "進站前一圈"), (entry_lap, "進站圈")]
    if exit_lap == entry_lap:
        checkpoints[-1] = (entry_lap, "進出站圈")
    else:
        checkpoints.append((exit_lap, "出站圈"))
    checkpoints.append((exit_lap + 1, "出站後一圈"))

    def display(value, digits=0):
        return "未提供" if pd.isna(value) else f"{value:.{digits}f}"

    rows = []
    for lap, stage in checkpoints:
        if lap < 1 or lap not in records.index:
            rows.append([stage, str(lap) if lap > 0 else "—", "未提供", "未提供", "未提供", "未提供", "無圈次紀錄"])
            continue
        row = records.loc[lap]
        compound = row.compound
        tyre = tyres.get(compound, ("未提供" if pd.isna(compound) else str(compound),))[0]
        rows.append([stage, str(lap), display(row.lap_seconds, 3), tyre, display(row.tyre_life),
                     display(row.stint), "採用" if row.included else row.excluded_reason])
    return pd.DataFrame(rows, columns=["階段", "圈次", "圈速（秒）", "胎種", "胎齡（圈）", "輪胎段", "節奏統計"])


def pit_summary_table(rows):
    cells = []
    for stage, lap, seconds, tyre, age, _, _ in rows.itertuples(index=False, name=None):
        elapsed = escape(seconds)
        lap_label = "無圈次" if lap == "—" else f"第 {escape(lap)} 圈"
        age_label = "胎齡未提供" if age == "未提供" else f"胎齡 {escape(age)} 圈"
        cells.append(
            f'<tr><th scope="row">{escape(stage)}<small>{lap_label}</small></th>'
            f'<td>{elapsed}</td><td>{escape(tyre)}<small>{age_label}</small></td></tr>'
        )
    return (
        '<table class="fp-pit-table" aria-label="進站前後圈速與輪胎">'
        '<thead><tr><th scope="col">階段與圈次</th><th scope="col">圈速（秒）</th>'
        '<th scope="col">胎種與胎齡</th></tr></thead>'
        '<tbody>' + "".join(cells) + '</tbody></table>'
    )


@st.fragment
def render_pit_comparison(frame, chosen, tyres, identity):
    visits = {}
    for code in chosen:
        laps = frame[frame.driver.eq(code)]
        paired = pit_visits(laps)
        if paired:
            visits[code] = (laps, paired)
    if not visits:
        return

    year, event, session = identity
    key = f"pit_compare_{year}_{event}_{session}"
    with st.container(border=True):
        st.subheader("進站前後對照")
        st.caption("對照進站前一圈、進出站圈與出站後一圈。這裡以整場紀錄查找進出站配對。")
        left, right = st.columns(2)
        driver = left.selectbox("進站車手", list(visits), key=key + "_driver")
        driver_laps, paired = visits[driver]
        entry = right.selectbox("進站圈次", sorted(paired), format_func=lambda lap: f"第 {lap} 圈",
                               key=key + "_" + driver)
        rows = comparison_rows(driver_laps, entry, paired[entry], tyres)
        st.html(pit_summary_table(rows))
        with st.expander("輪胎段與圈速統計細節"):
            st.dataframe(rows, hide_index=True, width="stretch")
        st.caption("進出站圈保留原始圈速與排除原因。圈速也會受到交通、油量和賽道狀況影響，不能單憑這幾圈歸因於輪胎。")
