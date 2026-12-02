"""Offline lap comparison with a shared distance probe and explicit alignment."""
import altair as alt
import numpy as np
import pandas as pd
from analysis_charts import _theme
from analysis_theme import PALETTE


def aligned_samples(reference, comparison, delta):
    """Probe on A's original grid; B is interpolated by relative lap progress.

    Brake is a discrete signal: take the preceding B sample, never interpolate it.
    Original exports remain unchanged and downloadable separately.
    """
    a, b = reference, comparison
    ad, bd = a.Distance.to_numpy(), b.Distance.to_numpy()
    ap = (ad - ad[0]) / (ad[-1] - ad[0])
    bp = (bd - bd[0]) / (bd[-1] - bd[0])
    result = pd.DataFrame({"distance": ad, "delta": delta})
    for key in ("Speed", "Throttle"):
        result[f"a_{key}"] = a[key].to_numpy()
        result[f"b_{key}"] = np.interp(ap, bp, b[key])
    result["a_Brake"] = a.Brake.to_numpy()
    prior = np.clip(np.searchsorted(bp, ap, side="right") - 1, 0, len(b) - 1)
    result["b_Brake"] = b.Brake.to_numpy()[prior]
    return result


def telemetry_chart(reference, comparison, delta, a_code, b_code, view="重點檢視", window=None, large=False):
    data = aligned_samples(reference, comparison, delta)
    if window is not None and window[0] >= window[1]:
        raise ValueError("請選擇起點小於終點的距離區段")
    scale = alt.Scale(domain=list(window), nice=False, zero=False) if window else alt.Scale(zero=False)
    colours = alt.Scale(domain=[a_code, b_code], range=list(PALETTE[:2]))
    probe = alt.selection_point(
        name="lap_probe", fields=["distance"], toggle=False, empty=False,
        on="click, pointermove[event.pointerType === 'mouse']", clear="dblclick",
    )
    x = alt.X("distance:Q", title="A 車手圈內距離（公尺）", axis=alt.Axis(tickCount=5, format=",.0f"), scale=scale)
    base = alt.Chart(data).encode(x=x)

    def signal(key, title, height, stepped=False):
        chart = (base.transform_fold([f"a_{key}", f"b_{key}"], as_=["series", "value"])
                 .transform_calculate(driver=f"datum.series === 'a_{key}' ? '{a_code}' : '{b_code}'")
                 .mark_line(clip=True, strokeWidth=2, interpolate="step-after" if stepped else "linear")
                 .encode(y=alt.Y("value:Q", title=title, scale=alt.Scale(zero=key != "Speed"), axis=alt.Axis(values=[0,1]) if stepped else alt.Axis(tickCount=6)),
                         color=alt.Color("driver:N", title=None, scale=colours, legend=None),
                         strokeDash=alt.StrokeDash("driver:N", scale=alt.Scale(domain=[a_code,b_code],range=[[1,0],[6,3]]),legend=None)))
        rule = base.transform_filter(probe).mark_rule(clip=True, color="#e1e8f1", strokeDash=[3,3], tooltip=None)
        return (chart + rule).properties(height=height)

    speed = signal("Speed", "速度（km/h）", 420 if large else 340)
    visible = data if window is None else data.loc[data.distance.between(*window)]
    lower, upper = window if window is not None else (data.distance.iloc[0], data.distance.iloc[-1])
    midpoints = (visible.distance.shift(-1) + visible.distance) / 2
    targets = visible.assign(left=midpoints.shift().fillna(lower), right=midpoints.fillna(upper))
    hits = (alt.Chart(targets).mark_rect(opacity=0, clip=True, aria=False, tooltip=None)
            .encode(x=alt.X("left:Q", title="A 車手圈內距離（公尺）", axis=alt.Axis(tickCount=5, format=",.0f"), scale=scale), x2="right:Q")
            .properties(name="telemetry_samples").add_params(probe))
    speed = speed + hits

    # The readout shares Vega's selection and occupies a fixed space above the plot.
    # A tap updates it in the browser without triggering a Streamlit rerun.
    readout = alt.Chart(data).transform_filter(probe).transform_calculate(
        summary="'距離 ' + format(datum.distance, ',.0f') + ' m　｜　時間差 ' + format(datum.delta, '+.3f') + ' 秒'",
        a_line=f"'{a_code}　' + format(datum.a_Speed, '.1f') + ' km/h　油門 ' + format(datum.a_Throttle, '.0f') + '%　煞車 ' + format(datum.a_Brake, '.0f')",
        b_line=f"'{b_code}　' + format(datum.b_Speed, '.1f') + ' km/h　油門 ' + format(datum.b_Throttle, '.0f') + '%　煞車 ' + format(datum.b_Brake, '.0f')",
    )
    readout_lines = [
        readout.mark_text(align="left", color=color, fontSize=13).encode(
            x=alt.value(0), y=alt.value(y), text=f"{field}:N"
        )
        for field, y, color in [("summary", 9, "#edf3fb"), ("a_line", 29, PALETTE[0]), ("b_line", 49, PALETTE[1])]
    ]
    placeholder = (alt.Chart(pd.DataFrame({"hint": ["點選速度圖，或左右滑動查值"]}))
                   .transform_filter('!length(data(\"lap_probe_store\"))')
                   .mark_text(align="left", color="#c4d1e2", fontSize=13)
                   .encode(x=alt.value(0), y=alt.value(9), text="hint:N"))
    readout_panel = alt.layer(placeholder, *readout_lines).properties(height=60)
    zero = alt.Chart(pd.DataFrame({"zero":[0]})).mark_rule(color="#8794a7",strokeDash=[4,4]).encode(y="zero:Q")
    positive = base.transform_calculate(positive="max(0, datum.delta)").mark_area(clip=True, opacity=.2, color=PALETTE[0]).encode(y=alt.Y("positive:Q",title="時間差（秒）"))
    negative = base.transform_calculate(negative="min(0, datum.delta)").mark_area(clip=True, opacity=.2, color=PALETTE[1]).encode(y=alt.Y("negative:Q",title="時間差（秒）"))
    line = base.mark_line(clip=True, color="#e1e8f1",strokeWidth=1.5).encode(y="delta:Q")
    cursor = base.transform_filter(probe).mark_rule(clip=True, color="#e1e8f1", strokeDash=[3,3], tooltip=None)
    difference = (positive + negative + line + zero + cursor).properties(height=220 if large else 180)
    charts = [speed, difference]
    if view in ("完整訊號", "油門訊號"):
        charts.append(signal("Throttle", "油門（%）", 120))
    if view in ("完整訊號", "煞車訊號"):
        charts.append(signal("Brake", "煞車（0／1）", 85, stepped=True))
    chart = alt.vconcat(readout_panel, *charts, spacing=16).resolve_scale(x="shared", color="shared")
    themed = _theme(chart)
    themed = themed.configure_axis(labelFontSize=16 if large else 14, titleFontSize=16 if large else 14, labelColor="#c4d1e2", titleColor="#d5e0ef", gridColor="#29374a", domainColor="#40506a", titleFontWeight="normal", labelPadding=7, titlePadding=12)
    return themed.properties(description="兩個個人最快圈的比較，B 車手數值依訊號類型採對齊估計或前筆取樣。點選速度圖或左右滑動，可在圖上方查值。")
