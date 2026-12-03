import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from agentic_workflow import run_offline_analysis
from scalar_questions import QuestionGuidance


ROOT = Path(__file__).resolve().parents[1]


class ScalarQuestionsTests(unittest.TestCase):
    def test_local_calculations_use_selected_rows_without_provider_calls(self):
        frame = pd.DataFrame({"region": ["West", "West", "East"], "profit": [0, None, 20]})
        result = run_offline_analysis("Average profit where region = west", frame)["result"]
        self.assertEqual((result["matching_rows"], result["values_used"], result["value"]), (2, 1, 0))
        for text in ["Average profit in North", "Forecast next month's profit"]:
            with self.assertRaises(QuestionGuidance):
                run_offline_analysis(text, frame)

    def test_three_audit_questions_on_analyst_page(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        for text, expected in [("What is total sales?", 16500), ("What is average profit in West?", 370),
                               ("Forecast next month's sales", None)]:
            app.text_input[0].set_value(text).run()
            next(b for b in app.button if b.label == "Analyze question").click().run()
            self.assertFalse(app.exception)
            if expected is None:
                self.assertTrue(any("Forecasting is unsupported" in msg.value for msg in app.info))
                self.assertNotIn("last_analysis", app.session_state)
            else:
                self.assertEqual(app.session_state["last_analysis"]["result"]["value"], expected)
