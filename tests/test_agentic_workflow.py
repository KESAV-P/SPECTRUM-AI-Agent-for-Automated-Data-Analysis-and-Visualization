import unittest
from pathlib import Path

import pandas as pd

from agentic_workflow import run_offline_analysis


class AgentWorkflowTests(unittest.TestCase):
    def test_offline_numeric_summary_runs_without_api_key(self):
        from agentic_workflow import run_offline_analysis
        df = pd.DataFrame({"region": ["North", "South", "North"], "sales": [10, 5, 7]})
        result = run_offline_analysis("What is the summary of sales?", df)
        self.assertEqual(result["result"]["operation"], "numeric_summary")
        self.assertEqual(result["result"]["column"], "sales")
        self.assertIn("mean", result["result"])
        # Offline trace should include "Reporter (offline)"
        steps = [s["step"] for s in result["trace"]]
        self.assertIn("Reporter (offline)", steps)

    def test_offline_grouped_analysis(self):
        from agentic_workflow import run_offline_analysis
        df = pd.DataFrame({"region": ["North", "South", "North"], "sales": [10, 5, 7]})
        result = run_offline_analysis("Group sales by region", df)
        self.assertEqual(result["result"]["operation"], "grouped_analysis")

    def test_offline_correlation_operation(self):
        from agentic_workflow import run_offline_analysis
        df = pd.DataFrame({"x": [1, 2, 3, 4, 5], "y": [2, 4, 6, 8, 10], "z": [5, 4, 3, 2, 1]})
        result = run_offline_analysis("Show correlations between columns", df)
        self.assertEqual(result["result"]["operation"], "correlation")
        self.assertIn("pairs", result["result"])
        self.assertIsNotNone(result.get("figure"))

    def test_offline_outlier_detection(self):
        from agentic_workflow import run_offline_analysis
        df = pd.DataFrame({"region": ["A"] * 10, "sales": [10, 11, 12, 10, 11, 13, 10, 100, 11, 12]})
        result = run_offline_analysis("Find outliers in sales", df)
        self.assertEqual(result["result"]["operation"], "outlier_detection")
        self.assertGreater(result["result"]["outlier_count"], 0)

    def test_time_trend_operation(self):
        """Grouped analysis test via offline for time_trend."""
        dates = ["2025-01-01", "2025-02-01", "2025-03-01"]
        df = pd.DataFrame({"order_date": dates, "sales": [100, 200, 150]})
        from agentic_workflow import run_offline_analysis
        result = run_offline_analysis("How do sales change over time by order_date?", df)
        self.assertEqual(result["result"]["operation"], "time_trend")
        self.assertFalse(result.get("error"))

    def test_documented_questions_use_named_columns(self):
        from agentic_workflow import run_offline_analysis
        frame = pd.read_csv(Path(__file__).resolve().parents[1] / "data/sample_sales.csv")
        result = run_offline_analysis("Which region has the highest total sales?", frame)
        self.assertIn({"label": "West", "value": 5550}, result["result"]["groups"])
        self.assertIn("West", result["explanation"])
        result = run_offline_analysis("What is the average profit by product?", frame)
        self.assertEqual(result["result"]["group_column"], "product")
        self.assertEqual(result["result"]["value_column"], "profit")
        self.assertIn({"label": "Desk", "value": 380}, result["result"]["groups"])

    def test_average_trend_agrees_with_chart(self):
        from agentic_workflow import run_offline_analysis
        frame = pd.DataFrame({"date": ["2025-01-01"] * 2, "sales": [10, 30]})
        result = run_offline_analysis("Average sales over time", frame)
        self.assertEqual(result["result"]["series"][0]["value"], 20)
        self.assertEqual(list(result["figure"].data[0].y), [20])

    def test_constant_column_does_not_hide_valid_correlations(self):
        from agentic_workflow import run_offline_analysis
        frame = pd.DataFrame({"a": [1, 2], "b": [2, 4], "constant": [3, 3]})
        result = run_offline_analysis("Show correlations", frame)
        self.assertEqual(result["result"]["pairs"], [{"col_a": "a", "col_b": "b", "r": 1}])
