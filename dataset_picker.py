from pathlib import Path

import pandas as pd
import streamlit as st


def reset_dataset():
    st.session_state["dataset_revision"] = st.session_state.get("dataset_revision", 0) + 1
    for key in ("profile_source", "column_profile", "agent_question", "dataset", "dataset_name", "analysis_data", "history", "last_analysis", "question_issue", "guided_result", "agent_brief"):
        st.session_state.pop(key, None)


sample_file = Path(__file__).resolve().parent / "data" / "sample_sales.csv"

def use_sample():
    reset_dataset()
    st.session_state["upload_version"] = st.session_state.get("upload_version", 0) + 1


def choose_dataset():
    with st.expander("Change dataset", icon=":material/folder_open:"):
        uploaded_file = st.file_uploader(
            "Choose a CSV or Excel file", type=["csv", "xlsx"], max_upload_size=25,
            key=f"upload_{st.session_state.get('upload_version', 0)}",
            help="Up to 25 MB. Excel imports the first worksheet.", on_change=reset_dataset,
        )
        if uploaded_file is not None or st.session_state.get("dataset_name", "Sample sales") != "Sample sales":
            st.button("Use sample sales instead", on_click=use_sample)
        st.download_button("Download sample sales CSV", sample_file.read_bytes(), "sample_sales.csv", "text/csv")

    if "dataset" not in st.session_state:
        try:
            if uploaded_file is None:
                dataset = pd.read_csv(sample_file)
                name = "Sample sales"
            elif uploaded_file.name.lower().endswith(".xlsx"):
                dataset = pd.read_excel(uploaded_file, sheet_name=0)
                name = uploaded_file.name
            else:
                dataset = pd.read_csv(uploaded_file)
                name = uploaded_file.name
        except Exception:
            st.error("Could not read this file. Open Change dataset to replace or remove it.")
            st.stop()
        if dataset.empty:
            st.error("This file does not contain any data rows to preview.")
            st.stop()
        st.session_state.update(dataset=dataset, dataset_name=name)
        if uploaded_file is not None:
            st.success(f"Loaded {len(dataset):,} rows and {len(dataset.columns):,} columns.")

    return st.session_state["dataset"]
