import streamlit as st
from streamlit import Page

st.set_page_config(page_title="SPECTRUM Data Analyst", page_icon="📊", layout="wide")

pg = st.navigation(
    [
        Page("pages/agent.py", title="AI Analyst", icon=":material/auto_awesome:", default=True),
        Page("pages/explore.py", title="Explore Data", icon=":material/monitoring:"),
        Page("pages/about.py", title="About", icon=":material/menu_book:"),
    ], position="top"
)
pg.run()
