"""Check real offline data, navigation handoff and graceful failures."""
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from homepage import taipei_time
from race_data import read_catalogue

ROOT = Path(__file__).resolve().parent


class HomepageTests(unittest.TestCase):
    def app(self):
        return AppTest.from_file(str(ROOT / "demo.py"), default_timeout=30)

    def test_real_case_and_depths(self):
        with patch("fastf1.get_session", side_effect=AssertionError("offline only")):
            app = self.app().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("22 位" in x.value for x in app.success))
            self.assertEqual(len(app.selectbox(key="case_a").options), 22)
            self.assertIn("ANT · 基米・安東內利", app.selectbox(key="case_a").options)
            self.assertEqual(app.selectbox(key="case_a").value, "ANT")
            app.radio(key="case_depth").set_value("看判讀").run()
            self.assertTrue(any("油量" in x.value for x in app.markdown))
            app.radio(key="case_depth").set_value("查方法").run()
            self.assertTrue(any("取樣點數" in x.value for x in app.markdown))

    def test_analysis_handoff_and_return(self):
        app = self.app().run()
        app.selectbox(key="home_session").set_value("Q").run()
        app.button(key="home_analysis").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["page"], "analysis")
        self.assertEqual(app.selectbox(key="session_code").value, "Q")
        self.assertIn("美國站", app.selectbox(key="event_index").options[app.selectbox(key="event_index").value])
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["page"], "home")

    def test_missing_and_corrupt_data_keep_beginner_content(self):
        for target, effect in (("homepage.existing_path", None), ("homepage.read_payload", ValueError("broken"))):
            with self.subTest(target=target):
                kwargs = {"return_value": ROOT / "not-present.json"} if effect is None else {"side_effect": effect}
                with patch(target, **kwargs):
                    app = self.app().run()
                self.assertFalse(app.exception)
                self.assertTrue(any("第一次看 F1" in x.value for x in app.header))
                self.assertFalse(any(b.key == "home_analysis" for b in app.button))

    def test_same_driver_does_not_invent_comparison(self):
        app = self.app().run()
        app.selectbox(key="case_b").set_value(app.selectbox(key="case_a").value).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("不同車手" in x.value for x in app.info))

    def test_taiwan_export_time(self):
        self.assertEqual(taipei_time("2026-10-26T06:33:40+00:00"), "2026/10/26 14:33（台灣時間）")
        self.assertEqual(taipei_time(None), "未提供")
        self.assertEqual(taipei_time("broken"), "時間格式無效")

    def test_glossary_is_on_home_not_in_analysis(self):
        app = self.app().run()
        app.text_input(key="glossary_search").set_value("Brake").run()
        self.assertTrue(any("這不是煞車壓力" in x.value for x in app.markdown))
        app.button(key="home_analysis").click().run()
        self.assertEqual(len(app.tabs), 3)
        self.assertFalse(any("百科" in x.label for x in app.tabs))
        app.button[0].click().run()
        self.assertTrue(any("數據名詞與讀圖說明" in x.value for x in app.subheader))
        self.assertFalse(app.exception)

    def test_quick_entries_change_destination_and_selected_race(self):
        events = read_catalogue(ROOT / "data/schedule_2026.json")["events"]
        with patch("race_guide.next_race", return_value=events[21]), patch("fastf1.get_session", side_effect=AssertionError("offline only")):
            app = self.app().run()
            app.button(key="home_next").click().run()
            self.assertEqual(app.session_state["site_view"], "賽程與賽道")
            self.assertEqual(app.selectbox(key="home_event").value, 21)
            self.assertEqual(app.selectbox(key="home_session").value, "R")
            app.radio(key="site_view").set_value("觀賽首頁").run()
            app.button(key="home_beginner").click().run()
            self.assertEqual(app.session_state["site_view"], "車迷入門")
            self.assertTrue(any("第一次看 F1" in x.value for x in app.header))
            app.radio(key="site_view").set_value("觀賽首頁").run()
            app.button(key="home_case").click().run()
            self.assertEqual(app.session_state["home_section"], "案例與分析")
            self.assertEqual(app.selectbox(key="home_event").value, 21)
            self.assertTrue(any("卡達站賽事分析示範" in x.value for x in app.subheader))
            self.assertTrue(any("位可比較" in x.value for x in app.success))
            self.assertFalse(app.exception)

    def test_end_of_season_calendar_entry_keeps_saved_selection(self):
        with patch("race_guide.next_race", return_value=None):
            app = self.app().run()
            self.assertTrue(any("2026 賽季回顧" in x.proto.body for x in app.get("html")))
            self.assertTrue(any(b.key == "home_standings" for b in app.button))
            app.button(key="home_final_result").click().run()
            self.assertEqual(app.selectbox(key="home_event").value, 22)
            self.assertEqual(app.session_state["calendar_tab"], "正式賽果")
            app.radio(key="site_view").set_value("觀賽首頁").run()
            app.selectbox(key="home_event").set_value(19).run()
            app.button(key="home_calendar").click().run()
            self.assertEqual(app.session_state["site_view"], "賽程與賽道")
            self.assertEqual(app.selectbox(key="home_event").value, 19)
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
