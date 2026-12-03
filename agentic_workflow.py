"""In-process planner, calculator, validator, visualizer and reporter."""

from __future__ import annotations

import math
import re
from typing import Any, TypedDict

import pandas as pd
import plotly.express as px
from scalar_questions import QuestionGuidance, scalar_plan, scalar_result
from visual_actions import ACTIONS, calculate, figure_for, takeaway
from local_workspace import profile_columns


class AnalysisState(TypedDict, total=False):
    question: str
    dataframe: pd.DataFrame
    plan: dict[str, Any]
    result: dict[str, Any]
    figure: Any
    explanation: str
    trace: list[dict[str, str]]
    error: str


def _trace(state: AnalysisState, node: str, detail: str) -> list[dict[str, str]]:
    return [*state.get("trace", []), {"step": node, "detail": detail}]


def _offline_plan(question: str, frame: pd.DataFrame) -> dict:
    """Keyword-based rule planner that requires no API key."""
    q = question.lower()

    def column_words(name):
        return " ".join(re.findall(r"[^\W_]+", str(name).casefold()))

    words = f" {column_words(question)} "

    def mentioned(columns):
        matches = [c for c in columns if f" {column_words(c)} " in words]
        return max(matches, key=lambda c: len(column_words(c)), default=None)

    numeric = frame.select_dtypes(include="number").columns.tolist()
    if any(word in q for word in ["missing", "blank", "completeness", "data quality"]):
        return {"operation": "quality", "chart_type": "Missing-value bars", "value_column": "",
                "group_column": "", "date_column": "", "aggregation": "sum"}
    if not numeric:
        raise ValueError("This analysis needs a numeric column.")
    _, dates, categories = profile_columns(frame)
    measure = mentioned(numeric)
    value_column = numeric[0] if measure is None else measure
    group = mentioned(categories)
    group_column = group if group is not None else next(iter(categories), "")
    date = mentioned(dates)
    date_column = date if date is not None else next(iter(dates), "")

    # Determine operation
    if any(word in q for word in ["month", "what changed", "drove the change", "contributed to the change"]) and ("compar" in q or "chang" in q or "drove" in q):
        operation = "month_comparison"
    elif "running total" in q or "cumulative" in q:
        operation = "cumulative"
    elif any(kw in words.split() for kw in ["share", "shares", "contribution", "proportion", "percentage"]):
        operation = "share"
    elif "rank" in q or "leaderboard" in q:
        operation = "ranking"
    elif any(kw in q for kw in ["correlat", "relationship", "heatmap", "together"]):
        operation = "correlation"
    elif any(kw in q for kw in ["outlier", "anomal", "unusual", "extreme"]):
        operation = "outlier_detection"
    elif any(kw in q for kw in ["trend", "over time", "timeline", "by date", "time series"]):
        operation = "time_trend"
    elif group is not None or any(kw in q for kw in ["group", "per ", "each "]):
        operation = "grouped_analysis"
    elif any(kw in q for kw in ["summar", "describ", "overview", "statistic", "distribution", "minimum", "maximum"]):
        operation = "numeric_summary"
    else:
        raise QuestionGuidance("This question is outside the offline analyst’s supported patterns. Try a total, average, summary, ranking or trend.")

    if operation == "grouped_analysis" and not categories:
        raise ValueError("Grouping needs a categorical column.")
    if operation == "time_trend" and not dates:
        raise ValueError("A time trend needs a date column.")

    aggregation = "sum" if ("total" in q or "sum" in q or operation == "time_trend") else "average"
    if "average" in q or "mean" in q:
        aggregation = "average"

    # chart_type
    if operation in ACTIONS:
        chart_type = ACTIONS[operation][1][0]
        if operation == "ranking" and "average" not in q and "mean" not in q:
            aggregation = "sum"
    elif operation == "correlation":
        chart_type = "heatmap"
    elif operation == "outlier_detection":
        chart_type = "box"
    elif operation == "time_trend":
        chart_type = "line"
    elif operation == "grouped_analysis":
        if "pie" in q or "proportion" in q:
            chart_type = "pie"
        else:
            chart_type = "bar"
    else:  # numeric_summary
        chart_type = "histogram"

    periods = {}
    if operation == "month_comparison":
        explicit = sorted(set(re.findall(r"\b\d{4}-\d{2}\b", question)))
        if explicit and len(explicit) != 2:
            raise ValueError("Specify two months as YYYY-MM, or omit both to compare the latest recorded months.")
        if explicit:
            periods = dict(baseline_month=explicit[0], comparison_month=explicit[1])
        elif re.search(r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b", q):
            raise ValueError("Enter both month names as YYYY-MM to choose the comparison.")
    return {
        **periods,
        "operation": operation,
        "value_column": value_column,
        "group_column": group_column,
        "date_column": date_column,
        "aggregation": aggregation,
        "chart_type": chart_type,
    }


def _plan_node(state: AnalysisState) -> dict[str, Any]:
    direct = scalar_plan(state["question"], state["dataframe"])
    if direct:
        return {"plan": direct, "trace": _trace(state, "Planner", "Matched the requested measure, aggregation and row scope.")}
    # Offline mode: use keyword-based planner
    frame = state["dataframe"]
    plan = _offline_plan(state["question"], frame)
    return {
        "plan": plan,
        "trace": _trace(state, "Planner (offline)", f"Selected {plan['operation']} on {plan['value_column']}."),
    }



def _analysis_node(state: AnalysisState) -> dict[str, Any]:
    frame, plan = state["dataframe"], state["plan"]
    value_column = plan["value_column"]
    operation = plan["operation"]
    if operation == "scalar":
        result = scalar_result(frame, plan)
    elif operation in ACTIONS:
        result = calculate(frame, plan)
    elif operation == "numeric_summary":
        values = frame[value_column].dropna()
        if values.empty:
            raise ValueError(f"Column '{value_column}' has no numeric values.")
        result = {"operation": operation, "column": value_column, "count": int(values.count()),
                  "mean": float(values.mean()), "minimum": float(values.min()), "maximum": float(values.max())}
    elif operation == "grouped_analysis":
        group_column = plan["group_column"]
        grouped = frame.groupby(group_column, dropna=False)[value_column]
        values = grouped.sum(min_count=1) if plan["aggregation"] == "sum" else grouped.mean()
        result = {"operation": operation, "group_column": group_column, "value_column": value_column,
                  "aggregation": plan["aggregation"], "groups": [
                      {"label": str(label), "value": float(value)} for label, value in values.items() if pd.notna(value)
                  ]}
    elif operation == "time_trend":
        date_column = plan["date_column"]
        dates = pd.to_datetime(frame[date_column], errors="coerce", format="mixed")
        trend = pd.DataFrame({"Date": dates, "Value": frame[value_column]}).dropna()
        total = float(trend["Value"].sum())
        grouped = trend.groupby("Date")["Value"]
        trend = grouped.mean() if plan["aggregation"] == "average" else grouped.sum()
        if trend.empty:
            raise ValueError(f"Column '{date_column}' has no usable dates paired with '{value_column}'.")
        result = {"operation": operation, "date_column": date_column, "value_column": value_column,
                  "points": int(len(trend)), "start": trend.index.min().isoformat(),
                  "end": trend.index.max().isoformat(), "total": total,
                  "aggregation": plan["aggregation"], "series": [
                      {"date": day.isoformat(), "value": float(value)} for day, value in trend.items()
                  ]}
    elif operation == "correlation":
        numerics = frame.select_dtypes(include="number")
        if numerics.shape[1] < 2:
            raise ValueError("Correlation needs at least two numeric columns.")
        corr = numerics.corr()
        pairs = [
            {"col_a": a, "col_b": b, "r": round(float(corr.loc[a, b]), 4)}
            for i, a in enumerate(corr.columns) for b in corr.columns[i + 1:] if pd.notna(corr.loc[a, b])
        ]
        if not pairs:
            raise ValueError("No pair has enough overlapping, varying values for correlation.")
        result = {"operation": operation, "pairs": pairs, "columns": list(numerics.columns)}
    elif operation == "outlier_detection":
        values = frame[value_column].dropna()
        q1, q3 = float(values.quantile(0.25)), float(values.quantile(0.75))
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (frame[value_column] < lower) | (frame[value_column] > upper)
        outlier_count = int(mask.sum())
        result = {
            "operation": operation, "column": value_column,
            "q1": q1, "q3": q3, "iqr": round(iqr, 4),
            "lower_fence": round(lower, 4), "upper_fence": round(upper, 4),
            "outlier_count": outlier_count,
            "total_rows": int(len(frame[value_column].dropna()))
        }
    else:
        raise ValueError("Unsupported analysis operation.")
    return {"result": result,
            "trace": _trace(state, "Analyst", f"Calculated results with Python from {len(frame):,} rows.")}


def _visualizer_node(state: AnalysisState) -> dict[str, Any]:
    frame, plan, result = state["dataframe"], state["plan"], state["result"]
    operation = plan["operation"]
    value_column = plan["value_column"]
    chart_type = plan["chart_type"]
    figure = None
    if operation in ACTIONS:
        figure = figure_for(result)
    elif operation == "numeric_summary" and chart_type == "histogram":
        figure = px.histogram(frame, x=value_column, title=f"Distribution of {value_column}")
    elif operation == "grouped_analysis":
        values = pd.Series(
            {group["label"]: group["value"] for group in result["groups"]}, name="Value"
        )
        chart_frame = values.rename_axis(plan["group_column"]).reset_index()
        if chart_type == "pie":
            figure = px.pie(chart_frame, names=plan["group_column"], values="Value")
        else:
            figure = px.bar(chart_frame, x=plan["group_column"], y="Value")
    elif operation == "time_trend":
        trend = pd.DataFrame(result["series"])
        figure = px.line(trend, x="date", y="value", markers=True, title=f"{value_column} over time")
    elif operation == "correlation":
        numerics = frame.select_dtypes(include="number")
        corr = numerics.corr()
        figure = px.imshow(corr, text_auto=".2f", color_continuous_scale="RdBu_r",
                           zmin=-1, zmax=1, title="Correlation Heatmap")
    elif operation == "outlier_detection":
        figure = px.box(frame, y=value_column, title=f"Outlier view: {value_column}")
    return {"figure": figure, "trace": _trace(state, "Visualizer", f"Selected a {chart_type} chart for {operation}.")}


def _validation_node(state: AnalysisState) -> dict[str, Any]:
    result = state["result"]
    def numeric_values(value: Any) -> list[float]:
        if isinstance(value, dict):
            return [number for nested in value.values() for number in numeric_values(nested)]
        if isinstance(value, list):
            return [number for nested in value for number in numeric_values(nested)]
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return [float(value)]
        return []

    numbers = numeric_values(result)
    if not all(math.isfinite(number) for number in numbers):
        raise ValueError("Validation found a non-finite numeric result.")
    return {"trace": _trace(state, "Validator", "Checked selected columns and confirmed finite numeric results.")}


def _report_node(state: AnalysisState) -> dict[str, Any]:
    if state["result"]["operation"] == "scalar":
        result = state["result"]
        stat = "Total" if result["aggregation"] == "sum" else "Average"
        scope = result.get("filter")
        label = f"{scope['column']} = {scope['value']}" if scope else "all selected rows"
        explanation = (f"{stat} {result['value_column']} · {label} · {result['matching_rows']:,} matching rows"
                       f" · {result['value']:,.10g}")
        if result["values_used"] < result["matching_rows"]:
            explanation += f" ({result['values_used']} nonblank values used)"
        return {"explanation": explanation, "trace": _trace(state, "Reporter", "Reported the verified scalar calculation.")}
    result = state["result"]
    op = result["operation"]
    if op in ACTIONS:
        explanation = takeaway(result)
    elif op == "grouped_analysis":
        groups = result["groups"]
        if not groups:
            raise ValueError("No groups contain numeric values.")
        lowest = bool(re.search(r"\b(lowest|least|smallest|minimum)\b", state["question"], re.I))
        extreme = (min if lowest else max)(row["value"] for row in groups)
        labels = ", ".join(row["label"] for row in groups if row["value"] == extreme)
        stat = "total" if result["aggregation"] == "sum" else "average"
        direction = "lowest" if lowest else "highest"
        explanation = f"The {direction} {stat} {result['value_column']} is {extreme:,.6g} ({labels})."
    elif op == "numeric_summary":
        explanation = (f"{result['column']} averages {result['mean']:,.6g} across {result['count']:,} values, "
                       f"ranging from {result['minimum']:,.6g} to {result['maximum']:,.6g}.")
    elif op == "time_trend":
        first, last = result["series"][0], result["series"][-1]
        stat = "Total" if result["aggregation"] == "sum" else "Average"
        explanation = (f"{stat} {result['value_column']} was {first['value']:,.6g} on {first['date']} "
                       f"and {last['value']:,.6g} on {last['date']}.")
    elif op == "correlation":
        pair = max(result["pairs"], key=lambda pair: abs(pair["r"]))
        explanation = f"The strongest observed linear correlation is between {pair['col_a']} and {pair['col_b']} (r = {pair['r']})."
    else:
        explanation = f"{result['outlier_count']} of {result['total_rows']} values in {result['column']} fall outside the IQR fences."
    return {"explanation": explanation, "trace": _trace(state, "Reporter (offline)", "Generated a template explanation from the computed result.")}



def prepare_analysis(question: str, dataframe: pd.DataFrame) -> AnalysisState:
    state = AnalysisState(question=question, dataframe=dataframe, trace=[])
    state.update(_plan_node(state))
    return state


def execute_analysis(prepared: AnalysisState) -> AnalysisState:
    state = prepared.copy()
    for stage in (_analysis_node, _validation_node, _visualizer_node, _report_node):
        state.update(stage(state))
    return state


def run_offline_analysis(question: str, dataframe: pd.DataFrame) -> AnalysisState:
    return execute_analysis(prepare_analysis(question, dataframe))
