"""Shared navigation and validated, refreshable links for the 2026 site."""
import re
from html import escape
from urllib.parse import urlencode
import streamlit as st
from race_data import read_catalogue

VIEWS = {'觀賽首頁':'home', '賽程與賽道':'calendar', '積分榜':'standings', '車迷入門':'learn', '數據分析':'analysis'}
TABS = ['最快圈比對','整場節奏與輪胎','單圈資料']
RESULTS_TAB = '正式賽果'
GUIDE_TAB = '賽程與觀賽重點'
CALENDAR_TABS = (RESULTS_TAB, GUIDE_TAB)
STANDINGS_TYPES = ('車手', '車隊')
QUERY_KEYS = ('year','event','session','a','b','large','calendar_tab','standings_type')
PIT_KEYS = ('pit_driver', 'pit_lap')
BASE_URL = 'https://fastlap-f1.streamlit.app/'


def slug(event):
    return re.sub(r'[^a-z0-9]+','_',event.lower()).strip('_')


def analysis_url(identity, drivers, tab, *, large=False, pit=None):
    year, event, session = identity
    query = dict(site_view="數據分析", year=year, event=slug(event), session=session,
                 analysis_tab=tab, large=int(large))
    query.update(zip(("a", "b"), drivers))
    if pit is not None:
        query.update(zip(PIT_KEYS, pit))
    return BASE_URL + "?" + urlencode(query)


def calendar_url(identity, tab=RESULTS_TAB):
    year, event, session = identity
    params = dict(site_view="賽程與賽道", year=year, event=slug(event), session=session)
    if tab != RESULTS_TAB:
        params["calendar_tab"] = tab
    return BASE_URL + "?" + urlencode(params)


def query_signature(query):
    return tuple((k,str(query.get(k,''))) for k in ('site_view','analysis_tab')+QUERY_KEYS+PIT_KEYS)


def decode_link(query, catalogue):
    """Only catalogue identities, supported sessions and bounded codes are used."""
    events = catalogue['events']
    featured = next((i for i,e in enumerate(events) if e['event']=='United States Grand Prix'),0)
    notices=[]
    if query.get('year','2026')!='2026':
        notices.append('目前只開放 2026 賽季；連結未切換到其他年份。')
    view=query.get('site_view','觀賽首頁')
    if view not in VIEWS:
        notices.append('連結的頁面不存在，已回到觀賽首頁。')
        view='觀賽首頁'
    lookup={slug(e['event']):i for i,e in enumerate(events)}
    requested=query.get('event')
    index=lookup.get(requested,featured)
    if requested and requested not in lookup:
        notices.append('連結的分站不存在，已改用美國站。')
    code=query.get('session','R')
    if code not in events[index]['sessions']:
        notices.append('此分站沒有連結指定的場次，已改用正賽。')
        code='R'
    def driver(key):
        value=query.get(key)
        if value and re.fullmatch('[A-Z]{3}',value):
            return value
        if value:
            notices.append('連結的車手代碼格式無效，將使用可用車手。')
        return None
    tab=query.get('analysis_tab',TABS[0])
    if tab not in TABS:
        tab=TABS[0]
    pit = None
    if any(key in query for key in PIT_KEYS):
        pit_driver, pit_lap = (query.get(key, "") for key in PIT_KEYS)
        valid_event = requested in lookup and query.get("year", "2026") == "2026"
        if (view == "數據分析" and valid_event and code == query.get("session") and code in ("R", "S")
                and re.fullmatch(r"[A-Z]{3}", pit_driver) and re.fullmatch(r"[1-9][0-9]{0,2}", pit_lap)):
            pit = ((catalogue["year"], events[index]["event"], code), pit_driver, int(pit_lap))
            if "analysis_tab" not in query:
                tab = TABS[1]
        else:
            notices.append("進站連結的分站、車手或圈次格式無效，已使用一般分析設定。")
    calendar_tab = query.get('calendar_tab', RESULTS_TAB)
    if calendar_tab not in CALENDAR_TABS:
        calendar_tab = RESULTS_TAB
    return dict(view=view,index=index,code=code,a=driver('a'),b=driver('b'),tab=tab,
                calendar_tab=calendar_tab,
                large=query.get('large')=='1',pit=pit),notices


def current_selection():
    previous=st.session_state.get('_route_selection',{})
    analysis=st.session_state.get('page')=='analysis'
    def value(key,fallback):
        result=st.session_state.get(key)
        return previous.get(fallback) if result is None else result
    return dict(index=value('event_index' if analysis else 'home_event','index'),
                code=value('session_code' if analysis else 'home_session','code') or 'R',
                a=value('analysis_a' if analysis else 'case_a','a'),
                b=value('analysis_b' if analysis else 'case_b','b'))


def mirror_selection(selection):
    for source,keys in [('index',('event_index','home_event')),('code',('session_code','home_session')),
                        ('a',('analysis_a','case_a')),('b',('analysis_b','case_b'))]:
        if selection.get(source) is not None:
            for key in keys:
                st.session_state[key]=selection[source]


def go_to(view, calendar_tab=None):
    selection=current_selection()
    mirror_selection(selection)
    st.session_state['_route_selection']=selection
    st.session_state['site_view']=view
    st.session_state['page']=VIEWS[view]
    if calendar_tab is not None:
        st.session_state['calendar_tab']=calendar_tab
    if view=='觀賽首頁':
        st.session_state['home_section']='案例與分析'


def on_nav_change():
    go_to(st.session_state['site_view'])


def restore_link(root):
    query=st.query_params.to_dict()
    signature=query_signature(query)
    last=st.session_state.get('_route_query')
    # Native tab binding has already restored its own value. A tab-only URL
    # change must not reinterpret an omitted/default navigation parameter as
    # a request to leave the current analysis destination.
    if last is not None:
        changed={key for (key,value),(_,old) in zip(signature,last) if value!=old}
        if changed=={'analysis_tab'}:
            st.session_state['_route_query']=signature
            return
    explicit=any(k in query for k in ('site_view','analysis_tab')+QUERY_KEYS+PIT_KEYS)
    if explicit and signature!=last:
        catalogue=read_catalogue(root/'data/schedule_2026.json')
        selection,notices=decode_link(query,catalogue)
        mirror_selection(selection)
        if selection['view'] == '賽程與賽道':
            st.session_state['calendar_tab'] = selection['calendar_tab']
        if selection['view'] == '積分榜':
            kind = query.get('standings_type')
            st.session_state['standings_type'] = kind if kind in STANDINGS_TYPES else STANDINGS_TYPES[0]
        st.session_state.update(page=VIEWS[selection['view']],site_view=selection['view'],
                                analysis_tab=selection['tab'],analysis_large=selection['large'],
                                _route_selection=selection,_route_notice=notices,_route_pit=selection['pit'])
    st.session_state['_route_query']=signature


def render_navigation(root):
    try:
        restore_link(root)
    except (OSError,ValueError,TypeError,KeyError):
        # Existing page-specific loaders still display their own data errors.
        pass
    page=st.session_state.get('page','home')
    # Existing homepage handoffs set `page`; keep that established path valid.
    if st.session_state.get('_rendered_page')!=page:
        st.session_state['site_view']=next((v for v,p in VIEWS.items() if p==page),'觀賽首頁')
    with st.container(key='site_navigation'):
        st.radio('網站導覽',list(VIEWS),key='site_view',horizontal=True,
                 bind='query-params',on_change=on_nav_change,label_visibility='collapsed')
    view=st.session_state['site_view']
    st.session_state['page']=VIEWS[view]
    st.session_state['_rendered_page']=VIEWS[view]
    if st.session_state.get('_scroll_view')!=view:
        st.session_state['_scroll_view']=view
        # A destination change starts at its heading. Ordinary widget reruns
        # must leave the visitor's reading/chart position alone.
        st.html('<script>/* destination: '+VIEWS[view]+''' */
          requestAnimationFrame(() => requestAnimationFrame(() => {
            const main = document.querySelector('[data-testid="stMain"]');
            if (main) main.scrollTo({top: 0, behavior: 'instant'});
          }));
        </script>''',unsafe_allow_javascript=True)
    for notice in st.session_state.pop('_route_notice',[]):
        st.info(notice)
    return VIEWS[view]


def sync_link(root):
    catalogue=read_catalogue(root/'data/schedule_2026.json')
    selection=current_selection()
    index=selection.get('index')
    if index is None:
        index=next((i for i,e in enumerate(catalogue['events']) if e['event']=='United States Grand Prix'),0)
    index=max(0,min(int(index),len(catalogue['events'])-1))
    selection['index']=index
    st.session_state['_route_selection']=selection
    desired=dict(year='2026',event=slug(catalogue['events'][index]['event']),session=selection['code'])
    for key in ('a','b'):
        if selection.get(key):
            desired[key]=selection[key]
    if st.session_state.get('page')=='analysis':
        desired['large']='1' if st.session_state.get('analysis_large') else '0'
    if st.session_state.get('page') == 'calendar' and st.session_state.get('calendar_tab') == GUIDE_TAB:
        desired['calendar_tab'] = GUIDE_TAB
    if st.session_state.get('page') == 'standings':
        desired['standings_type'] = st.session_state.get('standings_type', STANDINGS_TYPES[0])
    current=st.query_params.to_dict()
    for key in QUERY_KEYS:
        if key not in desired and key in current:
            del st.query_params[key]
    if st.session_state.get("page") != "analysis" or any(
        current.get(key, "2026" if key == "year" else None) != desired[key]
        for key in ("year", "event", "session")
    ):
        for key in PIT_KEYS:
            if key in current:
                del st.query_params[key]
    updates={k:v for k,v in desired.items() if current.get(k)!=v}
    if updates:
        st.query_params.update(updates)
    st.session_state['_route_query']=query_signature(st.query_params.to_dict())
    public={'site_view':st.session_state.get('site_view','觀賽首頁'),**desired}
    if st.session_state.get('page')=='analysis':
        public['analysis_tab']=st.session_state.get('analysis_tab',TABS[0])
    return BASE_URL+'?'+urlencode(public)


def copy_link(url, label, input_label):
    st.html(
        f'''<div class="fp-copy-comparison">
  <style>
    .fp-copy-comparison button {{
      color: var(--st-text-color, #e5edf8);
      background: transparent;
      border: 1px solid #52637a;
      border-radius: .5rem;
      padding: .45rem .75rem;
      min-height: 44px;
      cursor: pointer;
    }}
    .fp-copy-comparison button:hover {{ border-color: #ff786c; }}
    .fp-copy-comparison input {{ display: block; width: 100%; margin-top: .4rem; }}
    .fp-copy-comparison input[hidden] {{ display: none; }}
    .fp-copy-comparison [role="status"] {{ margin-inline-start: .5rem; }}
  </style>
  <button type="button">{escape(label)}</button>
  <span role="status"></span>
  <input type="url" aria-label="{escape(input_label)}" value="{escape(url)}" readonly hidden>
</div>
<script>
  if (!document.documentElement.dataset.fpCopyComparison) {{
    document.documentElement.dataset.fpCopyComparison = "true";
    document.addEventListener("click", async (event) => {{
      const button = event.target.closest(".fp-copy-comparison button");
      if (!button) return;
      const panel = button.parentElement;
      const input = panel.querySelector("input");
      const status = panel.querySelector('[role="status"]');
      try {{
        await navigator.clipboard.writeText(input.value);
        input.hidden = true;
        status.textContent = "已複製";
      }} catch {{
        status.textContent = "請手動複製下方連結";
        input.hidden = false;
        input.focus();
        input.select();
      }}
    }});
  }}
</script>''',
        unsafe_allow_javascript=True,
    )


def share_current(root):
    try:
        url = sync_link(root)
    except (OSError, ValueError, TypeError, KeyError):
        return
    if st.session_state.get("page") == "analysis":
        copy_link(url, "複製這組比較連結", "比較連結")
        return
