"""Linked lap inspection, preserving source gaps and pace quality decisions."""
from html import escape

import altair as alt
import pandas as pd
import streamlit as st
from analysis_charts import pace_charts, tyre_chart, _theme


def bounded_lap(value, lower, upper):
    try:
        number=float(value)
        return max(lower,min(upper,int(number))) if number.is_integer() else lower
    except (ValueError,TypeError,OverflowError):
        return lower


def selected_rows(annotated, chosen, lap):
    """Keep a row for missing drivers; never substitute a nearby lap."""
    result=[]
    for driver in chosen:
        rows=annotated[(annotated.driver==driver)&(annotated.lap==lap)]
        result.append((driver,None if rows.empty else rows.iloc[0].to_dict()))
    return result


def linked_chart(annotated, chosen, colours, tyres, lower, upper, focus):
    curve,excluded=pace_charts(annotated,chosen,colours,lower,upper)
    tyre=tyre_chart(annotated,chosen,tyres,lower,upper)
    tyre.encoding.y['title'] = '車手'
    pick=alt.selection_point(name='lap_pick',fields=['lap'],on='click',clear=False,toggle=False)
    scale=alt.Scale(domain=[lower-.5,upper+.5],nice=False,zero=False)
    laps = pd.DataFrame({'lap': range(lower, upper + 1)})
    hit = alt.Chart(laps, name='pace_hit').transform_calculate(
        left='datum.lap - 0.5', right='datum.lap + 0.5',
    ).mark_rect(opacity=0, aria=False, tooltip=None).encode(x=alt.X('left:Q', scale=scale), x2='right:Q')
    marker=alt.Chart(pd.DataFrame({'focus':[focus]}), name='pace_cursor').mark_rule(
        color='#f5f8fc',strokeDash=[5,4],strokeWidth=1.5,
    ).encode(x=alt.X('focus:Q',scale=scale))
    panels=[]
    for chart,title in ((curve,'有效逐圈圈速'),(excluded,'未納入節奏的圈'),(tyre,'逐圈輪胎使用')):
        chart=chart.copy(deep=True)
        chart.config=alt.Undefined
        chart.background=alt.Undefined
        chart.padding=alt.Undefined
        chart.encoding.x.scale=scale
        chart.mark['clip'] = True
        panel=alt.layer(hit, chart, marker, height=chart.height).add_params(pick).properties(title=title,width='container')
        panels.append(_theme(panel).configure_axisY(minExtent=36,maxExtent=36).properties(
            autosize=alt.AutoSizeParams(type='fit-x',contains='padding',resize=True)))
    return panels


def accept_chart_lap(chart_key, focus_key, lower, upper):
    points=st.session_state.get(chart_key,{}).get('selection',{}).get('lap_pick',[])
    if points:
        st.session_state[focus_key]=bounded_lap(points[-1].get('lap'),lower,upper)


def sector_times(rows):
    """Return the displayed milliseconds and gap (B minus A) for each sector."""
    sectors = []
    for number in (1, 2, 3):
        field = f"sector{number}_seconds"
        values = [None if row is None else row.get(field) for _, row in rows]
        a, b = (None if pd.isna(value) else round(value * 1000) for value in values)
        sectors.append((f"S{number}", a, b, None if a is None or b is None else b - a))
    return sectors


def show_sector_comparison(rows, lap):
    a_code, b_code = (escape(code) for code, _ in rows)
    sectors = sector_times(rows)
    comparable_gaps = [abs(gap) for _, _, _, gap in sectors if gap is not None]
    largest_gap = max(comparable_gaps, default=0)
    body = []
    for label, a, b, gap in sectors:
        a_time, b_time = ("—" if value is None else f"{value / 1000:.3f}" for value in (a, b))
        if gap is None:
            result = "資料缺漏"
        elif gap == 0:
            result = "用時相同"
        else:
            faster = a_code if gap > 0 else b_code
            result = f"{faster} 快 {abs(gap) / 1000:.3f}"
            if abs(gap) == largest_gap:
                result = f"<strong>{result}</strong>"
        body.append(f'<tr><th scope="row">{label}</th><td>{a_time}</td><td>{b_time}</td><td>{result}</td></tr>')
    no_pair = '這一圈沒有兩位車手皆有計時的分段。'
    partial = f'兩位車手都有計時的區段為 {len(comparable_gaps)}／{len(sectors)} 段。'
    coverage = no_pair if not comparable_gaps else partial if len(comparable_gaps) < len(sectors) else ''
    excluded = [escape(code) for code, row in rows if row is not None and not row['included']]
    exclusion = ' 的這一圈未納入有效圈節奏。分段仍顯示 FastF1 原始計時，排除原因可在圈次明細查看。'
    excluded_notice = '、'.join(excluded) + exclusion if excluded else ''
    st.html(
        f'<table class="fp-sector-table"><caption>第 {lap} 圈 · 分段計時（秒）</caption>'
        f'<thead><tr><th scope="col">分段</th><th scope="col">{a_code}</th>'
        f'<th scope="col">{b_code}</th><th scope="col">差距</th></tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table>'
        '<div class="fp-sector-notes">'
        '<div>S1、S2、S3 依序是單圈的三個計時區段。— 表示缺少計時，粗體標示最大用時差。</div>'
        f'<div class="fp-sector-note"><span aria-hidden="true">{no_pair}</span>'
        f'<span aria-hidden="true">{partial}</span><span>{coverage}</span></div>'
        f'<div class="fp-sector-note"><span aria-hidden="true">{a_code}、{b_code}{exclusion}</span>'
        f'<span>{excluded_notice}</span></div></div>'
    )


def show_lap_details(rows, focus, tyres):
    with st.container(border=True,key='pace_lap_details'):
        st.markdown(f'### 第 {focus} 圈 · 同步查看')
        st.caption('對齊同一比賽圈次；不代表各車在同一時刻或同一賽道位置。')
        for start in range(0,len(rows),2):
            for column,(driver,row) in zip(st.columns(min(2,len(rows)-start)),rows[start:start+2]):
                with column:
                    st.markdown(f'**{driver} · 第 {focus} 圈**')
                    if row is None:
                        st.info('此圈未提供紀錄，不以其他圈補值。')
                        continue
                    def number(field,suffix='',digits=0):
                        value=row.get(field)
                        return '未提供' if pd.isna(value) else f'{value:.{digits}f}{suffix}'
                    st.write('圈速：'+number('lap_seconds',' 秒',3))
                    compound=row.get('compound')
                    st.write('輪胎：'+tyres.get(compound,('未提供',))[0]+' · 胎齡 '+number('tyre_life',' 圈'))
                    st.caption('輪胎段：'+number('stint'))
                    if row['included']:
                        st.caption('已納入有效圈節奏')
                    else:
                        st.write('未納入節奏：'+row['excluded_reason'])
                    events=[]
                    for field,label in (('pit_in_seconds','進站'),('pit_out_seconds','出站')):
                        if pd.notna(row.get(field)):
                            events.append(label+' '+number(field,' 秒',3))
                    st.write('進出站：'+('；'.join(events) if events else '此圈未記錄時間'))
        st.caption('進出站時間沿用場次計時原點，可能跨圈；不是停車換胎秒數，也不是進站損失。')


@st.fragment
def render_lap_workbench(annotated, chosen, colours, tyres, lower, upper, identity, sector_pair):
    suffix='_'.join(map(str,identity))
    focus_key='pace_focus_'+suffix
    st.session_state[focus_key]=bounded_lap(st.session_state.get(focus_key,lower),lower,upper)
    focus=st.selectbox('同步查看圈次',range(lower,upper+1),key=focus_key,format_func=lambda n:f'第 {n} 圈')
    rows = selected_rows(annotated, chosen, focus)
    st.caption('手機左右拖曳選圈、上下滑動瀏覽。手指放開或滑鼠停下後，更新分段計時。')
    chart_key='pace_linked_'+suffix+'_'+'_'.join(chosen)+f'_{lower}_{upper}'
    with st.container(key='pace_linked_charts'):
        for index,chart in enumerate(linked_chart(annotated,chosen,colours,tyres,lower,upper,focus)):
            key=chart_key+'_'+str(index)
            st.altair_chart(chart,width='stretch',theme=None,key=key,selection_mode='lap_pick',
                            on_select=lambda key=key:accept_chart_lap(key,focus_key,lower,upper))
            if index == 0 and len(sector_pair) == 2:
                details = dict(rows)
                show_sector_comparison([(code, details.get(code)) for code in sector_pair], focus)
    show_lap_details(rows,focus,tyres)
