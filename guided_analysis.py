"""Live, local agent actions and linked views for inspecting an answer."""
from html import escape

import pandas as pd
import streamlit as st

from period_comparison import month_keys
from visual_actions import ACTIONS, calculate, figure_for, takeaway


def interactive_result(result, frame, key):
    op = result["operation"]
    if op == "month_comparison":
        metrics = st.columns(3)
        metrics[0].metric(result["baseline_month"], f"{result['baseline']:,.6g}", border=True)
        metrics[1].metric(result["comparison_month"], f"{result['current']:,.6g}", border=True)
        pct = result["percent_change"]
        metrics[2].metric("Change in total", f"{result['change']:+,.6g}",
                          delta=f"{pct:+.1f}%" if pct is not None else None, border=True)
    panel = st.container(key=f"{key}_result")
    panel.html(f'<header><div class="spectrum-meta">{escape(ACTIONS[op][0])}</div>'
               f'<h2 class="spectrum-finding">{escape(takeaway(result))}</h2></header>')
    view = st.segmented_control("Chart view", ACTIONS[op][1], default=ACTIONS[op][1][0],
                                key=f"{key}_{op}_view", selection_mode="single")
    limit = None
    if op == "ranking" and len(result["groups"]) > 1:
        count = len(result["groups"])
        limit = st.slider("Groups to display", 1, count, min(10, count), key=f"{key}_limit")
    view = view or ACTIONS[op][1][0]
    fig = figure_for(result, view, limit)
    fig.update_layout(margin=dict(l=8, r=24, t=10, b=16), height=325,
                      paper_bgcolor="#FFFDF7", plot_bgcolor="#FFFDF7",
                      font=dict(family="Avenir Next, Trebuchet MS, Verdana, sans-serif", color="#242820", size=13),
                      colorway=["#944427", "#7B8274", "#B0A99C", "#42473F", "#D5CCB9"],
                      xaxis_gridcolor="#DFE0D6", yaxis_gridcolor="#DFE0D6",
                      hoverlabel=dict(bgcolor="#242820", font_color="white"))
    if view in {"Donut", "Treemap"}:
        palette = fig.layout.colorway
        for trace in fig.data:
            trace.marker.colors = [palette[i % len(palette)] for i in range(len(trace.labels))]
    if op == "ranking":
        for trace in fig.data:
            trace.marker.color = ["#944427" if name == result["groups"][0]["label"] else "#8F9689" for name in trace.y]
            if trace.type == "bar":
                trace.update(textposition="outside", cliponaxis=False, textfont_color="#242820")
        fig.update_layout(bargap=.47)
        fig.update_yaxes(title_text=None, showgrid=False)
        fig.update_xaxes(title_text=None, tickformat="~s")
    if op == "cumulative":
        fig.update_traces(marker_color="#944427")
        fig.update_traces(line_color="#944427", selector=dict(type="scatter"))
        fig.update_layout(hovermode="x unified")
    if op in {"ranking", "share", "month_comparison"} and view not in {"Treemap", "Donut"}:
        fig.update_yaxes(type="category", automargin=True)
    rows = frame
    measure = result.get("value_column")
    if measure is not None:
        rows = rows.loc[rows[measure].notna()]
    if op == "month_comparison":
        months = month_keys(rows, result["date_column"])
        rows = rows[months.isin([result["baseline_month"], result["comparison_month"]])]
        st.caption("The chart shows up to 15 groups with the largest changes. Selecting a group includes both months.")

    if op == "quality":
        column = st.selectbox("Show blanks in", frame.columns, key=f"{key}_blank")
        rows = rows[rows[column].isna()]
        if view == "Missing-value bars":
            fig.update_traces(marker_color=["#944427" if label == str(column) else "#9A9D92" for label in fig.data[0].y])
        panel.plotly_chart(fig, theme=None, width="stretch", key=f"{key}_quality_chart")
        focused = True
    else:
        group = result.get("group_column")
        if op == "cumulative":
            choices = [point["date"] for point in result["series"]]
            row_keys = pd.to_datetime(rows[result["date_column"]], errors="coerce", format="mixed", utc=True).dt.strftime("%Y-%m-%d")
            rows = rows[row_keys.notna()]
            row_keys = row_keys.dropna()
            label = "Inspect days"
        else:
            choices = [item["label"] for item in result["groups"]]
            row_keys = rows[group].astype("string").fillna(result["missing_label"])
            label = f"Inspect {group}"

        scope = (key, op, group, measure, result.get("date_column"), result.get("baseline_month"),
                 result.get("comparison_month"), st.session_state.get("dataset_revision", 0))
        focus_key = f"focus_{scope}"
        chart_key = f"chart_{scope}_{view}_{limit}"
        focus = st.multiselect(label, choices, key=focus_key,
                               placeholder="Choose values to highlight and inspect")
        selectable = view not in {"Donut", "Treemap"}
        if selectable:
            def sync_selection():
                points = st.session_state[chart_key]["selection"]["points"]
                selected = {point["customdata"][0] for point in points if point.get("customdata")}
                st.session_state[focus_key] = [choice for choice in choices if choice in selected]

            st.caption("Click a mark or drag a box across several. Clear the picker above to see all records.")
            for trace in fig.data:
                trace.selectedpoints = [i for i, item in enumerate(trace.customdata) if item[0] in focus] if focus else None
            fig.update_layout(dragmode="select", clickmode="event+select")
            panel.plotly_chart(fig, theme=None, width="stretch", key=chart_key, on_select=sync_selection,
                            selection_mode=("points", "box", "lasso"))
        else:
            st.caption("Use the group picker to inspect records. The chart keeps the full total for context.")
            if view == "Donut":
                fig.update_traces(pull=[.09 if label in focus else 0 for label in fig.data[0].labels])
            else:
                fig.update_traces(marker_colors=["#944427" if label in focus else "#9A9D92"
                                                 for label in fig.data[0].labels] if focus else fig.data[0].marker.colors)
            panel.plotly_chart(fig, theme=None, width="stretch", key=chart_key)
        focused = bool(focus)
        if focused:
            rows = rows[row_keys.isin(focus)]
            if op == "month_comparison":
                picked = [item for item in result["groups"] if item["label"] in focus]
                before = sum(item["before"] for item in picked)
                after = sum(item["after"] for item in picked)
                st.info(f"Selected groups went from {before:,.6g} to {after:,.6g} ({after-before:+,.6g}).")
            else:
                stat = "Average" if result.get("aggregation") == "average" else "Total"
                value = rows[measure].mean() if stat == "Average" else rows[measure].sum()
                detail = f"{stat} {measure} for the selection: {value:,.6g}"
                if op == "share":
                    detail += f" · {100 * value / result['total']:.1f}% of the overall total"
                st.info(detail)

    with st.expander("Explore the underlying rows", expanded=focused):
        st.caption(f"{len(rows):,} matching records")
        st.dataframe(rows.head(500), width="stretch", hide_index=True)
        if len(rows) > 500:
            st.caption("Showing the first 500. Download to see every matching record.")
        st.download_button("Download matching records", rows.to_csv(index=False), "matching_records.csv",
                           key=f"{key}_download", mime="text/csv")


def guided_analysis(frame, profile):
    numeric, dates, groups = profile
    st.session_state.pop("guided_result", None)
    available = []
    if numeric and groups:
        available.extend(["ranking", "share"])
    if numeric and dates:
        available.append("cumulative")
    available.append("quality")
    canvas, rail = st.columns([2.45, 1], gap="medium")
    with rail, st.container(key="controls"):
        st.subheader("Analysis settings")
        if st.button("Brief me on this dataset", icon=":material/auto_awesome:"):
            measure = "sales" if "sales" in numeric else next(iter(numeric), None)
            findings = []
            for action in available:
                if action == "share" and "ranking" in available:
                    continue
                plan = {"operation": action, "value_column": measure,
                        "group_column": next(iter(groups), None), "date_column": next(iter(dates), None)}
                try:
                    findings.append(takeaway(calculate(frame, plan)))
                except ValueError as error:
                    findings.append(str(error))
            st.session_state["agent_brief"] = findings
        if st.session_state.get("agent_brief"):
            with st.container(border=True):
                st.markdown("#### Dataset briefing")
                for finding in st.session_state["agent_brief"]:
                    st.write(f"• {finding}")
        if groups and dates and numeric:
            available.append("month_comparison")
        op = st.selectbox("What would you like to understand?", available, format_func=lambda k: ACTIONS[k][0])
        plan = {"operation": op}
        if op != "quality":
            plan["value_column"] = st.selectbox("Measure to analyze", numeric,
                                                         index=numeric.index("sales") if "sales" in numeric else 0)
            if op == "cumulative":
                plan["date_column"] = st.selectbox("Date to follow", dates)
            else:
                plan["group_column"] = st.selectbox("Compare groups by", groups)
        if op == "month_comparison":
            plan["date_column"] = st.selectbox("Date for comparison", dates)
            months = month_keys(frame, plan["date_column"])
            choices = sorted(months[frame[plan["value_column"]].notna()].dropna().unique())
            if len(choices) < 2:
                st.info("Select a measure with recorded values in two different months.")
                return
            baseline = st.selectbox("Baseline month", choices[:-1], index=len(choices) - 2)
            later = [month for month in choices if month > baseline]
            plan.update(baseline_month=baseline, comparison_month=st.selectbox("Compare with month", later, index=len(later) - 1))
    try:
        result = calculate(frame, plan)
    except ValueError as error:
        st.info(str(error))
        return
    st.session_state["guided_result"] = result
    with canvas:
        interactive_result(result, frame, "guided")
