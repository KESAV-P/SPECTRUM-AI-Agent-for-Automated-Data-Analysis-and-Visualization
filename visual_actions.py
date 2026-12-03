"""Calculations and interactive figures shared by the guided and question workflows."""
import pandas as pd
import plotly.express as px

from period_comparison import compare_months, comparison_figure, comparison_text

ACTIONS = {
    "month_comparison": ("Explain a monthly change", ["Group changes", "Compare totals"]),
    "ranking": ("Rank groups", ["Ranked bars", "Dot ranking"]),
    "share": ("Show shares", ["Donut", "Treemap", "Percentage bars"]),
    "cumulative": ("Track running total", ["Running area", "Step line", "Period changes"]),
    "quality": ("Check missing data", ["Missing-value bars", "Completeness grid"]),
}


def calculate(frame, plan):
    op = plan["operation"]
    if op == "quality":
        return {"operation": op, "rows": len(frame), "columns": [
            {"label": str(c), "missing": int(frame[c].isna().sum())} for c in frame
        ]}
    measure = plan["value_column"]
    if measure not in frame.select_dtypes(include="number"):
        raise ValueError("Choose a numeric measure for this action.")
    if op == "cumulative":
        date = plan["date_column"]
        if date not in frame or pd.api.types.is_numeric_dtype(frame[date]):
            raise ValueError("Choose a date column for the running total.")
        dates = pd.to_datetime(frame[date], errors="coerce", format="mixed", utc=True)
        values = frame[measure].groupby(dates.dt.floor("D")).sum(min_count=1).dropna().sort_index()
        if values.empty:
            raise ValueError("No rows contain both a usable date and a value.")
        running = values.cumsum()
        return {"operation": op, "value_column": measure, "date_column": date,
                "series": [{"date": day.date().isoformat(), "amount": float(v),
                            "running": float(running[day])} for day, v in values.items()]}
    group = plan["group_column"]
    if group not in frame or group == measure:
        raise ValueError("Choose a separate column to group the values.")
    labels = frame[group].astype("string")
    missing_label = "(Missing)"
    while labels.eq(missing_label).any():
        missing_label += "*"
    labels = labels.fillna(missing_label)
    if op == "month_comparison":
        return compare_months(frame, plan, labels, missing_label)
    grouped = frame[measure].groupby(labels)
    aggregation = plan.get("aggregation", "sum") if op == "ranking" else "sum"
    values = grouped.mean() if aggregation == "average" else grouped.sum(min_count=1)
    values = values.dropna().sort_values(ascending=False, kind="stable")
    if values.empty:
        raise ValueError("No groups have values to compare.")
    if op == "share" and (values.min() < 0 or values.sum() <= 0):
        raise ValueError("Shares need nonnegative group totals and a positive overall total. Try Rank groups.")
    result = {"operation": op, "value_column": measure, "group_column": group,
              "aggregation": aggregation, "missing_label": missing_label,
              "groups": [{"label": str(k), "value": float(v)} for k, v in values.items()]}
    if op == "share":
        total = float(values.sum())
        for item in result["groups"]:
            item["percent"] = 100 * item["value"] / total
        result["total"] = total
    return result


def takeaway(result):
    op = result["operation"]
    if op == "month_comparison":
        return comparison_text(result)
    if op == "quality":
        affected = [c for c in result["columns"] if c["missing"]]
        if not affected:
            return "Every cell in the selected rows has a value."
        top = max(affected, key=lambda c: c["missing"])
        return f"{top['label']} has the most blanks ({top['missing']:,} of {result['rows']:,} rows)."
    if op == "cumulative":
        points = result["series"]
        return f"Total {result['value_column']} reached {points[-1]['running']:,.6g} by {points[-1]['date']}, across {len(points)} recorded days."
    top = result["groups"][0]
    if op == "share":
        return f"{top['label']} accounts for {top['percent']:.1f}% of {result['value_column']} ({top['value']:,.6g} out of {result['total']:,.6g})."
    stat = "average" if result["aggregation"] == "average" else "total"
    return f"{top['label']} ranks first by {stat} {result['value_column']} at {top['value']:,.6g}."


def figure_for(result, view=None, limit=None):
    op = result["operation"]
    view = view or ACTIONS[op][1][0]
    if op == "month_comparison":
        return comparison_figure(result, view)
    if op == "quality":
        data = pd.DataFrame(result["columns"]).sort_values("missing")
        if view == "Completeness grid":
            matrix = pd.DataFrame({"Present": result["rows"] - data.missing, "Missing": data.missing}).set_axis(data.label)
            return px.imshow(matrix, text_auto=True, aspect="auto", color_continuous_scale=["#F1EEE5", "#944427"], labels={"color": "Rows"})
        return px.bar(data, x="missing", y="label", orientation="h", text_auto=True,
                      labels={"missing": "Rows with a blank", "label": "Column"})
    if op == "cumulative":
        data = pd.DataFrame(result["series"])
        labels = {"date": "Day", "running": f"Running total of {result['value_column']}", "amount": result["value_column"]}
        if view == "Period changes":
            fig = px.bar(data, x="date", y="amount", custom_data=["date"], labels=labels)
        elif view == "Step line":
            fig = px.line(data, x="date", y="running", custom_data=["date"], line_shape="hv", markers=True, labels=labels)
        else:
            fig = px.area(data, x="date", y="running", custom_data=["date"], markers=True, labels=labels)
        return fig.update_xaxes(type="date", rangeslider_visible=True)
    data = pd.DataFrame(result["groups"])
    labels = {"label": result["group_column"], "value": result["value_column"], "percent": "Share (%)"}
    if op == "ranking":
        data = data.head(limit or 12).iloc[::-1]
        if view == "Dot ranking":
            return px.scatter(data, x="value", y="label", custom_data=["label"], labels=labels).update_traces(marker_size=13)
        return px.bar(data, x="value", y="label", orientation="h", custom_data=["label"], labels=labels, text_auto=".3s")
    if view == "Donut":
        return px.pie(data, names="label", values="value", hole=.55, labels=labels)
    if view == "Treemap":
        return px.treemap(data, names="label", values="value", labels=labels)
    return px.bar(data, x="percent", y="label", custom_data=["label"], orientation="h", labels=labels, text_auto=".1f")
