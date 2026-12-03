from pathlib import Path

import streamlit as st

from interface import masthead

masthead("Workspace guide", "Learn how to explore a dataset and run your first analysis.")

readme_path = Path(__file__).parent.parent / "README.md"
demo_path = Path(__file__).parent.parent / "DEMO.md"

overview, tutorial = st.tabs(["Project overview", "Demo walkthrough"])

if readme_path.exists():
    overview.markdown(readme_path.read_text())
else:
    st.warning("README.md not found.")

if demo_path.exists():
    tutorial.markdown(demo_path.read_text())
else:
    st.warning("DEMO.md not found.")
