"""Month-to-month comparisons of recorded totals."""
import pandas as pd
import plotly.express as px


def month_keys(frame, date):
    if date not in frame or pd.api.types.is_numeric_dtype(frame[date]):
        raise ValueError("Choose a date column to compare months.")
    dates = pd.to_datetime(frame[date], format="mixed", errors="coerce", utc=True)
    return dates.dt.strftime("%Y-%m")


def compare_months(frame, plan, labels, missing_label):
    measure, date = plan["value_column"], plan["date_column"]
    months = month_keys(frame, date)
    valid = frame[measure].notna() & months.notna()
    available = sorted(months[valid].unique())
    if len(available) < 2:
        raise ValueError("This comparison needs recorded values in at least two different months.")
    before = plan.get("baseline_month") or available[-2]
    after = plan.get("comparison_month") or available[-1]
    if before not in available or after not in available or before >= after:
        raise ValueError("Select two available months, with the baseline month first.")
    selected = valid & months.isin([before, after])
    values = frame.loc[selected, measure]
    totals = values.groupby([labels[selected], months[selected]]).sum().unstack(fill_value=0)
    totals["change"] = totals[after] - totals[before]
    totals = totals.sort_values("change", key=abs, ascending=False, kind="stable")
    baseline, current = float(totals[before].sum()), float(totals[after].sum())
    change = current - baseline
    return {"operation": "month_comparison", "value_column": measure, "group_column": plan["group_column"],
            "date_column": date, "baseline_month": before, "comparison_month": after,
            "baseline": baseline, "current": current, "change": change,
            "percent_change": change * 100 / baseline if baseline > 0 else None,
            "rows_used": int(selected.sum()), "missing_label": missing_label,
            "groups": [{"label": str(label), "before": float(row[before]), "after": float(row[after]),
                        "change": float(row["change"])} for label, row in totals.iterrows()]}


def comparison_text(result):
    change = result["change"]
    direction = "rose" if change > 0 else "fell"
    movement = f"{direction} by {abs(change):,.6g}" if change else "stayed the same"
    start, end = result["baseline_month"], result["comparison_month"]
    text = f"Recorded {result['value_column']} {movement} from {start} to {end}."
    top = result["groups"][0]
    if top["change"]:
        direction = "added" if top["change"] > 0 else "accounted for a decrease of"
        text += f" The largest group change was in {top['label']}, which {direction} {abs(top['change']):,.6g}."
    return text


def comparison_figure(result, view):
    data = pd.DataFrame(result["groups"]).head(15).iloc[::-1]
    labels = {"label": result["group_column"], "change": f"Change in {result['value_column']}"}
    if view == "Compare totals":
        data = data.rename(columns={"before": result["baseline_month"], "after": result["comparison_month"]})
        return px.bar(data, y="label", x=[result["baseline_month"], result["comparison_month"]],
                      custom_data=["label"], orientation="h", barmode="group", labels={**labels, "variable": "Month", "value": result["value_column"]})
    fig = px.bar(data, x="change", y="label", custom_data=["label"], orientation="h", labels=labels, text_auto=".3s")
    fig.update_traces(marker_color=["#944427" if v < 0 else "#72796D" for v in data.change])
    return fig.add_vline(x=0, line_color="#555B50", line_width=1)
