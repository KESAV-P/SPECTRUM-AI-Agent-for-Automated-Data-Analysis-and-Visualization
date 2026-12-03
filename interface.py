"""Editorial layout shared by the analysis workspace."""
from html import escape
from pathlib import Path

import streamlit as st


def masthead(title, description):
    st.html(Path(__file__).parent / "assets" / "workspace.css")
    subtitle = f"<p>{escape(description)}</p>" if description else ""
    st.html(f'<header class="spectrum-head"><div class="spectrum-sign"><span class="spectrum-mark" aria-hidden="true"><b></b><b></b><b></b></span>Spectrum</div>'
            f'<h1>{escape(title)}</h1>{subtitle}</header>')
