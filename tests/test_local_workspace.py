import os
import socket
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from agentic_workflow import run_offline_analysis
from local_workspace import check_result, profile_columns, suggested_questions


class LocalWorkspaceTests(unittest.TestCase):
    def test_question_works_with_outbound_connections_blocked(self):
        frame = pd.DataFrame({"team": ["A", "B"], "cost": [2, 3]})
        with patch.dict(os.environ, {"GROQ_API_KEY": "test", "LANGSMITH_TRACING": "true"}), patch.object(
            socket.socket, "connect", side_effect=AssertionError("Unexpected network call")
        ):
            result = run_offline_analysis("Rank total cost by team", frame)["result"]
        self.assertTrue(check_result(frame, result)[1])
        result["groups"][0]["value"] += 1
        self.assertFalse(check_result(frame, result)[1])

    def test_schema_drives_plans(self):
        frame = pd.DataFrame({"when": ["2026-01-01"], "visits": [8]})
        q = next(q for q in suggested_questions(profile_columns(frame)) if "cumulative" in q)
        self.assertEqual(run_offline_analysis(q, frame)["result"]["date_column"], "when")

    def test_text_upload_plan_run_and_check(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
        app.file_uploader[0].upload("names.csv", b"name,city\nSam,\nLee,Chennai\n", "text/csv").run()
        self.assertEqual(app.selectbox[0].options, ["Check missing values"])
        next(b for b in app.button if b.label == "Use this plan").click().run()
        next(b for b in app.button if b.label == "Analyze question").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["last_analysis"]["result"]["operation"], "quality")
        self.assertTrue(any("Blank counts match" in msg.value for msg in app.success))
