"""Navigation must preserve comparisons and restore a shared URL offline."""
import unittest
from html import unescape
from pathlib import Path
import re
from urllib.parse import urlparse,parse_qs
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from race_data import read_catalogue
from season_results import get_classification, load_results
from site_navigation import GUIDE_TAB, RESULTS_TAB, decode_link, BASE_URL

ROOT=Path(__file__).resolve().parent
IS_FILE=Path.is_file


def without_qatar_files(path):
    return not path.name.startswith("2026_qatar_grand_prix_") and IS_FILE(path)


class SiteNavigationTests(unittest.TestCase):
    def app(self,query=None):
        app=AppTest.from_file(str(ROOT/'demo.py'),default_timeout=30)
        if query:
            app.query_params.update(query)
        return app

    def test_shared_analysis_restores_event_session_drivers_and_tab(self):
        query=dict(site_view='數據分析',year='2026',event='las_vegas_grand_prix',session='R',a='NOR',b='VER',analysis_tab='整場節奏與輪胎')
        with patch('fastf1.get_session',side_effect=AssertionError('offline')):
            app=self.app(query).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['page'],'analysis')
            self.assertEqual(app.selectbox(key='event_index').value,20)
            self.assertEqual(app.selectbox(key='analysis_a').value,'NOR')
            self.assertEqual(app.selectbox(key='analysis_b').value,'VER')
            self.assertEqual(app.session_state['analysis_tab'],'整場節奏與輪胎')
            share_html = next(x.proto.body for x in app.get("html") if 'aria-label="比較連結"' in x.proto.body)
            url = unescape(re.search(r'aria-label="比較連結" value="([^"]+)"', share_html).group(1))
            self.assertTrue(url.startswith(BASE_URL))
            shared={k:v[-1] for k,v in parse_qs(urlparse(url).query).items()}
            fresh=self.app(shared).run()
            self.assertFalse(fresh.exception)
            self.assertEqual(fresh.selectbox(key='analysis_a').value,'NOR')
            self.assertEqual(fresh.selectbox(key='analysis_b').value,'VER')
            self.assertEqual(fresh.session_state['analysis_tab'],'整場節奏與輪胎')

    def test_result_share_preserves_session_from_analysis_and_opens_fresh(self):
        query = dict(site_view="數據分析", event="chinese_grand_prix", session="S", a="ANT", b="RUS")
        app = self.app(query).run()
        app.button(key="analysis_results").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["calendar_tab"], RESULTS_TAB)
        self.assertEqual(app.selectbox(key="home_session").value, "S")

        def link_params(label):
            html = next(item.proto.body for item in app.get("html") if f'aria-label="{label}"' in item.proto.body)
            url = unescape(re.search(rf'aria-label="{label}" value="([^"]+)"', html).group(1))
            return {key: values[-1] for key, values in parse_qs(urlparse(url).query).items()}

        result_link = link_params("賽果連結")
        fresh = self.app(result_link).run()
        self.assertFalse(fresh.exception)
        self.assertEqual(fresh.selectbox(key="home_session").value, "S")
        self.assertEqual(fresh.session_state["calendar_tab"], RESULTS_TAB)
        self.assertTrue(any("中國站 · 衝刺賽結果" in item.proto.body for item in fresh.get("html")))
        self.assertTrue(any("/china/sprint-results" in item.value for item in fresh.markdown))

        app.session_state["calendar_tab"] = GUIDE_TAB
        app.run()
        fresh_guide = self.app(link_params("賽程連結")).run()
        self.assertFalse(fresh_guide.exception)
        self.assertEqual(fresh_guide.session_state["calendar_tab"], GUIDE_TAB)
        self.assertEqual(fresh_guide.selectbox(key="home_session").value, "S")

    def test_result_snapshot_covers_every_listed_session(self):
        catalogue = read_catalogue(ROOT / "data/schedule_2026.json")
        data = load_results(ROOT, catalogue["year"])
        for event in catalogue["events"]:
            for code in event["sessions"]:
                with self.subTest(event=event["event"], session=code):
                    result = get_classification(data, event["event"], code)
                    self.assertTrue(result["rows"])
                    self.assertTrue(result["source"].startswith("https://www.formula1.com/"))

    def test_standings_url_restores_the_selected_browse_view(self):
        app = self.app(dict(site_view="積分榜")).run()
        app.radio(key="standings_type").set_value("車隊").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.query_params["standings_type"], "車隊")
        fresh = self.app(dict(app.query_params)).run()
        self.assertFalse(fresh.exception)
        self.assertEqual(fresh.radio(key="standings_type").value, "車隊")

    def test_calendar_labels_distinguish_results_from_telemetry_availability(self):
        app = self.app(dict(site_view="賽程與賽道", event="british_grand_prix", session="S")).run()
        self.assertFalse(app.exception)
        options = app.selectbox(key="home_session").options
        self.assertIn("衝刺賽 (Sprint) · 賽果", options)
        self.assertIn("正賽 (Race) · 賽果／最快圈／逐圈資料", options)
        self.assertIn("排位賽 (Qualifying) · 賽果／最快圈", options)

    def test_pit_share_restores_another_station_and_an_extra_driver(self):
        from qatar_demo import demo_url

        qatar = {key: values[-1] for key, values in parse_qs(
            urlparse(demo_url("整場節奏與輪胎")).query
        ).items()}
        app = self.app(qatar).run()
        self.assertFalse(app.exception)
        qatar_key = "pit_compare_2026_Qatar Grand Prix_R"
        self.assertEqual(app.selectbox(key=qatar_key + "_driver").value, "ANT")
        self.assertEqual(app.selectbox(key=qatar_key + "_ANT").value, 11)
        app.selectbox(key=qatar_key + "_ANT").set_value(35).run()
        self.assertEqual(app.selectbox(key=qatar_key + "_ANT").value, 35)

        url = dict(qatar, event="abu_dhabi_grand_prix", a="VER", b="PIA", pit_driver="ALO", pit_lap="37")
        app = self.app(url).run()
        self.assertFalse(app.exception)
        key = "pit_compare_2026_Abu Dhabi Grand Prix_R"
        self.assertEqual(app.selectbox(key=key + "_driver").value, "ALO")
        self.assertEqual(app.selectbox(key=key + "_ALO").value, 37)
        self.assertEqual(app.selectbox(key="analysis_a").value, "VER")
        self.assertEqual(app.selectbox(key="analysis_b").value, "PIA")
        app.selectbox(key=key + "_ALO").set_value(15).run()
        part = next(x.proto.body for x in app.get("html") if 'aria-label="進站比較連結"' in x.proto.body)
        link = unescape(re.search(r'aria-label="進站比較連結" value="([^"]+)"', part).group(1))
        shared = {key: values[-1] for key, values in parse_qs(urlparse(link).query).items()}
        self.assertEqual(shared, dict(url, pit_lap="15"))
        fresh = self.app(shared).run()
        self.assertFalse(fresh.exception)
        self.assertEqual(fresh.selectbox(key=key + "_ALO").value, 15)

    def test_missing_pit_lap_provides_a_fallback(self):
        query = dict(site_view="數據分析", year="2026", event="qatar_grand_prix",
                     session="R", a="ANT", b="RUS", pit_driver="ANT", pit_lap="999")
        app = self.app(query).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("沒有連結指定" in item.value for item in app.info))
        self.assertEqual(app.selectbox(key="pit_compare_2026_Qatar Grand Prix_R_ANT").value, 11)

    def test_navigation_roundtrip_retains_selection(self):
        app=self.app().run()
        app.selectbox(key='home_event').set_value(20).run()
        app.selectbox(key='case_b').set_value('NOR').run()
        app.radio(key='site_view').set_value('賽程與賽道').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['page'],'calendar')
        self.assertEqual(app.selectbox(key='home_event').value,20)
        app.button(key='calendar_analysis').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key='analysis_b').value,'NOR')
        app.radio(key='site_view').set_value('車迷入門').run()
        self.assertFalse(app.exception)
        self.assertTrue(any('第一次看 F1' in h.value for h in app.header))
        app.radio(key='site_view').set_value('數據分析').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key='event_index').value,20)
        self.assertEqual(app.selectbox(key='analysis_b').value,'NOR')

    def test_control_changes_update_share_without_reapplying_old_url(self):
        app=self.app(dict(site_view='數據分析',event='las_vegas_grand_prix',a='ANT',b='LEC')).run()
        app.selectbox(key='analysis_b').set_value('NOR').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.query_params['b'],'NOR')
        app.selectbox(key='event_index').set_value(17).run()
        self.assertEqual(app.selectbox(key='event_index').value,17)
        self.assertEqual(app.query_params['event'],'united_states_grand_prix')

    def test_invalid_link_is_bounded_and_explained(self):
        catalogue=read_catalogue(ROOT/'data/schedule_2026.json')
        result,notices=decode_link(dict(site_view='../secret',year='2027',event='../../etc/passwd',session='Z',a='<script>',analysis_tab='bad'),catalogue)
        self.assertEqual(result['view'],'觀賽首頁')
        self.assertEqual(result['index'],17)
        self.assertEqual(result['code'],'R')
        self.assertIsNone(result['a'])
        self.assertGreaterEqual(len(notices),4)
        app=self.app(dict(site_view='數據分析',event='las_vegas_grand_prix',a='ZZZ',b='LEC')).run()
        self.assertFalse(app.exception)
        self.assertTrue(any('不在本場名單' in i.value for i in app.info))
        self.assertNotEqual(app.selectbox(key='analysis_a').value,'ZZZ')

    def test_calendar_without_data_keeps_learning_path(self):
        with patch.object(Path, "is_file", autospec=True, side_effect=without_qatar_files):
            app=self.app(dict(site_view='賽程與賽道',event='qatar_grand_prix')).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.button(key='calendar_analysis').disabled)
            self.assertTrue(any('尚無可比較' in i.value for i in app.caption))
            self.assertTrue(any('本場領先車手' in h.proto.body for h in app.get('html')))
            app.radio(key='site_view').set_value('車迷入門').run()
        self.assertFalse(app.exception)

    def test_reading_detour_preserves_analysis_context(self):
        app=self.app(dict(site_view='數據分析',event='las_vegas_grand_prix',a='NOR',b='VER',analysis_tab='單圈資料',large='1')).run()
        app.radio(key='site_view').set_value('車迷入門').run()
        # Two learning reruns exercise Streamlit's cleanup of hidden widgets.
        app.text_input(key='glossary_search').set_value('Brake').run()
        app.radio(key='site_view').set_value('數據分析').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['analysis_tab'],'單圈資料')
        self.assertTrue(app.checkbox(key='analysis_large').value)
        self.assertEqual(app.selectbox(key='analysis_a').value,'NOR')
        self.assertEqual(app.selectbox(key='analysis_b').value,'VER')

    def test_calendar_distinguishes_fastest_and_lap_coverage(self):
        with patch.object(Path, "is_file", autospec=True, side_effect=without_qatar_files):
            app=self.app(dict(site_view='賽程與賽道',event='las_vegas_grand_prix',session='R')).run()
            self.assertFalse(app.exception)
            self.assertTrue(any('第 21 站 · 拉斯維加斯站' in option for option in app.selectbox(key='home_event').options))
            self.assertTrue(any('逐圈節奏與輪胎策略' in x.value for x in app.caption))
            app.selectbox(key='home_session').set_value('Q').run()
            self.assertTrue(any('可比較兩位車手的最快圈' in x.value for x in app.caption))
            app.selectbox(key='home_event').set_value(21).run()
        self.assertTrue(app.button(key='calendar_analysis').disabled)
        self.assertTrue(any('尚無可比較' in x.value for x in app.caption))

    def test_deploy_replaces_retained_homepage_callback(self):
        import homepage
        with patch.object(homepage,'choose_home_entry',side_effect=AssertionError('stale UI callback')), patch.object(homepage,'_fp_ui_release','older',create=True):
            app=self.app().run()
            app.button(key='home_beginner').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['site_view'],'車迷入門')

if __name__=='__main__':
    unittest.main()
