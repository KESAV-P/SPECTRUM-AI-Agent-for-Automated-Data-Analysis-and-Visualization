import json
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from agentic_workflow import run_offline_analysis
from visual_actions import ACTIONS, figure_for


ROOT = Path(__file__).resolve().parents[1]


class VisualActionsTests(unittest.TestCase):
    def test_plans_calculations_and_all_chart_views(self):
        frame = pd.read_csv(ROOT / "data/sample_sales.csv")
        for question, op in [
            ("Rank total sales by region", "ranking"), ("Share of sales by region", "share"),
            ("Show cumulative sales over time", "cumulative"), ("Check missing values", "quality"),
        ]:
            with self.subTest(op=op):
                result = run_offline_analysis(question, frame)["result"]
                self.assertEqual(result["operation"], op)
                for view in ACTIONS[op][1]:
                    self.assertTrue(figure_for(result, view).data)
                if op == "ranking":
                    self.assertEqual(result["groups"][0], {"label": "West", "value": 5550})
                elif op == "share":
                    self.assertAlmostEqual(sum(g["percent"] for g in result["groups"]), 100)
                elif op == "cumulative":
                    self.assertEqual(result["series"][-1]["running"], frame.sales.sum())
                else:
                    self.assertIn({"label": "profit", "missing": 1}, result["columns"])

    def test_chart_event_filters_rows_and_clears(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        chart = app.get("plotly_chart")[0]
        states = app._tree.get_widget_states()
        event = states.widgets.add(id=chart.proto.id)
        event.string_value = json.dumps({"selection": {"points": [{"customdata": ["West"]}],
                                                      "point_indices": [3], "box": [], "lasso": []}})
        app._run(states)
        self.assertEqual(app.multiselect[0].value, ["West"])
        self.assertEqual(app.dataframe[0].value.sales.sum(), 5550)
        app.multiselect[0].set_value([]).run()
        self.assertEqual(len(app.dataframe[0].value), 12)

    def test_focus_survives_share_and_date_view_changes(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        action = next(w for w in app.selectbox if w.label.startswith("What would"))
        action.set_value("share").run()
        app.multiselect[0].set_value(["West"]).run()
        for view in ACTIONS["share"][1]:
            app.segmented_control[0].set_value(view).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.dataframe[0].value), 3)
        next(w for w in app.selectbox if w.label.startswith("What would")).set_value("cumulative").run()
        app.multiselect[0].set_value(["2025-01-05", "2025-01-12"]).run()
        for view in ACTIONS["cumulative"][1]:
            app.segmented_control[0].set_value(view).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.dataframe[0].value.sales.sum(), 4200)

    def test_text_only_quality(self):
        result = run_offline_analysis("Which columns have blanks?", pd.DataFrame({"city": ["East", None]}))
        self.assertEqual(result["result"]["columns"], [{"label": "city", "missing": 1}])

    def test_group_drilldown_and_briefing(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        next(b for b in app.button if b.label == "Brief me on this dataset").click().run()
        self.assertEqual(len(app.session_state["agent_brief"]), 3)
        app.multiselect[0].set_value(["West"]).run()
        self.assertFalse(app.exception)
        rows = app.dataframe[0].value
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows.sales.sum(), 5550)
