import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from agentic_workflow import run_offline_analysis


ROOT = Path(__file__).resolve().parents[1]


class ComparisonTests(unittest.TestCase):
    def test_explicit_months_and_reconciliation(self):
        frame = pd.read_csv(ROOT / "data/sample_sales.csv")
        answer = run_offline_analysis("Compare monthly sales by region from 2025-01 to 2025-04", frame)
        result = answer["result"]
        self.assertEqual((result["baseline"], result["current"]), (5700, 3550))
        self.assertEqual(sum(g["change"] for g in result["groups"]), result["change"])
        self.assertEqual(result["groups"][0], {"label": "North", "before": 2400, "after": 0, "change": -2400})

    def test_zero_baseline_and_invalid_dates(self):
        frame = pd.DataFrame({"date": ["2025-01-01", "2025-02-03", "bad"],
                              "group": ["a", None, "b"], "sales": [0, 8, 44]})
        result = run_offline_analysis("Compare monthly sales by group", frame)["result"]
        self.assertIsNone(result["percent_change"])
        self.assertEqual((result["change"], result["rows_used"]), (8, 2))
        with self.assertRaisesRegex(ValueError, "two different months"):
            run_offline_analysis("Compare monthly sales by group", frame.iloc[:1])

    def test_guided_comparison_switch_and_drilldown(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        next(w for w in app.selectbox if w.label.startswith("What would")).set_value("month_comparison").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[2].value, "-200")
        app.segmented_control[0].set_value("Compare totals").run()
        app.multiselect[0].set_value(["West"]).run()
        self.assertFalse(app.exception)
        self.assertEqual(list(app.dataframe[0].value.sales), [2100, 1650])
