"""Session-local planning and checks for tabular analyses."""
import math

import pandas as pd


def profile_columns(frame):
    numeric = frame.select_dtypes(include="number").columns.tolist()
    dates, groups = [], []
    for col in frame.select_dtypes(exclude="number"):
        sample = frame[col].dropna().head(100)
        if sample.empty:
            continue
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed", utc=True)
        named_date = "date" in str(col).lower().replace("-", "_").split("_")
        if parsed.notna().mean() >= .8 or (named_date and parsed.notna().any()):
            dates.append(col)
        else:
            groups.append(col)
    return numeric, dates, groups


def suggested_questions(profile):
    numeric, dates, groups = profile
    prompts = []
    if numeric:
        measure = "sales" if "sales" in numeric else numeric[0]
        if groups:
            prompts.append(f"Rank total {measure} by {groups[0]}")
        if dates:
            prompts.append(f"Show cumulative {measure} over time by {dates[0]}")
        prompts.extend([f"Summarize {measure}", f"Find outliers in {measure}"])
        if len(numeric) >= 2:
            prompts.append("Show correlations between columns")
    return prompts + ["Check missing values"]


def check_result(frame, result):
    op = result["operation"]
    if op == "quality":
        actual = sum(c["missing"] for c in result["columns"])
        expected = int(frame.isna().sum().sum())
        label = "Blank counts match the source cells"
    elif op == "month_comparison":
        actual = sum(g["change"] for g in result["groups"])
        expected = result["current"] - result["baseline"]
        label = "Group changes add up to the change in total"
    elif op == "scalar":
        rows = frame
        if scope := result.get("filter"):
            rows = rows[rows[scope["column"]].astype("string").eq(scope["value"])]
        values = rows[result["value_column"]].dropna()
        expected = values.sum() if result["aggregation"] == "sum" else values.mean()
        actual, label = result["value"], "Answer matches the filtered source values"
    elif op == "share":
        actual, expected = sum(g["percent"] for g in result["groups"]), 100
        label = "Group percentages add up to 100%"
    elif op in {"ranking", "grouped_analysis"} and result["aggregation"] == "sum":
        actual = sum(g["value"] for g in result["groups"])
        expected = frame[result["value_column"]].sum()
        label = "Group totals reconcile with the source measure"
    elif op == "cumulative":
        actual = result["series"][-1]["running"]
        dates = pd.to_datetime(frame[result["date_column"]], format="mixed", errors="coerce", utc=True)
        expected = frame.loc[dates.notna(), result["value_column"]].sum()
        label = "Final running total matches dated records"
    elif op == "numeric_summary":
        actual, expected = result["count"], frame[result["column"]].count()
        label = "Summary count matches nonblank source values"
    else:
        return None
    return label, math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-8)
