import json
from time import perf_counter

import streamlit as st
from agentic_workflow import execute_analysis, prepare_analysis
from local_workspace import profile_columns, suggested_questions, check_result

from scalar_questions import QuestionGuidance
from dataset_picker import choose_dataset
from guided_analysis import guided_analysis, interactive_result
from visual_actions import ACTIONS, takeaway
from interface import masthead

masthead("Local analysis agent", "Ask a question. Inspect the agent’s plan, then run it on your selected data.")
source, change = st.columns([3, 2], vertical_alignment="center")
with change:
    dataset = choose_dataset()
analysis_data = st.session_state.get("analysis_data", dataset)
source.caption(f"{st.session_state['dataset_name']}  /  {len(analysis_data):,} selected rows  /  {len(dataset.columns)} columns")
planning, work, testing = st.tabs(["Planning", "Create & work", "Testing & debugging"])
if st.session_state.get("profile_source") is not analysis_data:
    st.session_state["column_profile"] = profile_columns(analysis_data)
    st.session_state["profile_source"] = analysis_data
profile = st.session_state["column_profile"]
prompts = suggested_questions(profile)
with planning:
    st.subheader("What should the agent investigate?")
    goal = st.selectbox("Suggested question", prompts)
    if st.button("Use this plan"):
        st.session_state["agent_question"] = goal
    # Session history initialisation
    if "history" not in st.session_state:
        st.session_state["history"] = []

    history = st.session_state["history"]

    with st.expander("Suggested questions"):
        for prompt in prompts:
            if st.button(prompt):
                st.session_state["agent_question"] = prompt
    question = st.text_input("Ask a question about this dataset", key="agent_question", placeholder=goal)

    if analysis_data.empty:
        st.info("The current filter matches no rows. Change it on the Explore page.")

    prepared = None
    planning_issue = None
    if question.strip() and not analysis_data.empty:
        try:
            prepared = prepare_analysis(question, analysis_data)
        except ValueError as issue:
            planning_issue = str(issue)
            st.caption(planning_issue)
        else:
            plan = prepared["plan"]
            operation = plan["operation"]
            operation_names = {"scalar": "Calculate a value", "numeric_summary": "Summarize values",
                               "correlation": "Compare numeric relationships", "time_trend": "Track change over time",
                               "grouped_analysis": "Compare groups", "outlier_detection": "Find unusual values"}
            title = ACTIONS[operation][0] if operation in ACTIONS else operation_names[operation]
            with st.container(border=True):
                st.markdown("**Agent’s proposed calculation**")
                st.text(title)
                if operation not in {"quality", "correlation"}:
                    st.text(f"Measure · {plan['value_column']}")
                if operation in {"scalar", "grouped_analysis", "ranking", "time_trend"}:
                    st.text(f"Calculation · {plan['aggregation']}")
                if operation in {"grouped_analysis", "ranking", "share", "month_comparison"}:
                    st.text(f"Group by · {plan['group_column']}")
                if operation in {"cumulative", "time_trend", "month_comparison"}:
                    st.text(f"Date column · {plan['date_column']}")
                if scope := plan.get("filter"):
                    st.text(f"Include rows where {scope['column']} = {scope['value']}")
                st.caption(f"Input: {len(analysis_data):,} selected rows · Runs locally")
    disabled = analysis_data.empty or not question.strip()
    if st.button("Analyze question", disabled=disabled, type="primary", icon=":material/auto_awesome:"):
        try:
            with st.spinner("Analyzing the selected data…"):
                started = perf_counter()
                if prepared is None:
                    raise QuestionGuidance(planning_issue or "Choose a supported question.")
                result = execute_analysis(prepared)
                elapsed = perf_counter() - started
            st.session_state.pop("question_issue", None)
            entry = {key: result[key] for key in ("explanation", "plan", "result")}
            entry["question"] = question
            history.append(entry)
            st.session_state["last_analysis"] = {**entry, "seconds": elapsed, "trace": result["trace"], "figure": result["figure"]}
        except QuestionGuidance as error:
            st.session_state.pop("last_analysis", None)
            st.session_state["question_issue"] = str(error)
            st.info(str(error))
        except Exception as error:
            st.session_state.pop("last_analysis", None)
            st.session_state["question_issue"] = "Check the selected columns, missing values and filter, then retry."
            st.error(st.session_state["question_issue"])

    latest = st.session_state.get("last_analysis")
    if latest and latest["question"] == question:
        st.success(latest["explanation"])
        st.caption("Open Create & work for the chart and Testing & debugging for checks.")

with work:
    result = st.session_state.get("last_analysis")
    if result:
        st.subheader(result["question"])
        if result["result"]["operation"] not in ACTIONS or result["explanation"] != takeaway(result["result"]):
            st.write(result["explanation"])

        if result["result"]["operation"] in ACTIONS:
            interactive_result(result["result"], analysis_data, "answer")
        elif result.get("figure") is not None:
            st.plotly_chart(result["figure"], width="stretch")

        with st.expander("How the agent calculated this answer"):
            for step in result["trace"]:
                st.write(f"**{step['step']}:** {step['detail']}")
            st.write("**Plan selected:**")
            st.json(result["plan"])

        with st.expander("Verified calculation"):
            st.json(result["result"])

        st.download_button(
            "Download result JSON",
            data=json.dumps(result["result"], indent=2),
            file_name="result.json",
            mime="application/json",
        )

    # Analysis history panel
    with st.expander(f"History ({len(history)} analyses)"):
        if history:
            for i, entry in enumerate(history, 1):
                st.markdown(f"**{i}. {entry['question']}**")
                st.write(entry["explanation"])
                st.divider()
        else:
            st.write("No analyses yet.")

    st.subheader("Explore with guided controls")
    if not analysis_data.empty:
        guided_analysis(analysis_data, profile)

with testing:
    st.subheader("Check the current analysis")
    if issue := st.session_state.get("question_issue"):
        st.warning(issue)
    runs = {}
    if not analysis_data.empty and st.session_state.get("guided_result"):
        runs["Guided chart"] = st.session_state["guided_result"]
    latest = st.session_state.get("last_analysis")
    if latest:
        runs["Question"] = latest["result"]
    if runs:
        name = st.radio("Result to inspect", list(runs), index=len(runs)-1, horizontal=True)
        checked = runs[name]
        check = check_result(analysis_data, checked)
        if check:
            label, passed = check
            if passed:
                st.success(label)
            else:
                st.error(f"Check failed: {label}")
        else:
            st.info("No independent reconciliation is defined for this operation. Inspect the calculation below.")
        if name == "Question":
            if "seconds" in latest:
                st.caption(f"Local execution time: {latest['seconds']:.3f} seconds")
            st.json(latest["trace"], expanded=False)
        st.json(checked, expanded=False)
    else:
        st.info("Run an analysis on a nonempty selection to see its checks.")
