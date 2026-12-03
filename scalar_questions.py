"""Recognize explicit scalar questions before consulting either planner."""
import re



class QuestionGuidance(ValueError):
    """An unsupported or ambiguous request that needs a user-facing explanation."""


def scalar_plan(question, frame):
    text = question.strip().rstrip("?.!").strip()
    if re.search(r"\b(forecast\w*|predict\w*|next (?:week|month|quarter|year))\b", text, re.I):
        raise QuestionGuidance("Forecasting is unsupported. Ask for a historical trend or compare two recorded months.")
    match = re.fullmatch(
        r"(?:(?:what(?: is|'s)|show(?: me)?|calculate|give me|find)\s+)?(?:the\s+)?"
        r"(total|sum|average|mean)\s+(?:of\s+)?(.+?)(?:\s+(?:in|for|where)\s+(.+))?",
        text, re.I,
    )
    if not match:
        return None
    stat, measure_name, scope = match.groups()
    # Existing comparison and time-series operations have their own planners.
    if re.search(r"\b(by|per|each|over time|across|grouped)\b", measure_name, re.I):
        return None
    numeric = frame.select_dtypes(include="number")
    normalize = lambda name: " ".join(str(name).replace("_", " ").casefold().split())
    measures = [col for col in numeric if normalize(col) == normalize(measure_name)]
    if len(measures) != 1:
        raise QuestionGuidance("Choose one numeric measure by its column name.")
    plan = {"operation": "scalar", "aggregation": "sum" if stat.lower() in {"sum", "total"} else "average",
            "value_column": measures[0], "chart_type": "metric"}
    if scope:
        candidates = frame.select_dtypes(exclude="number").columns
        explicit = re.fullmatch(r"(.+?)\s*(?:=|\s+is\s+)\s*(.+)", scope, re.I)
        if explicit:
            column, scope = explicit.groups()
            candidates = [col for col in candidates if normalize(col) == normalize(column)]
        target = scope.strip().strip("\"'").casefold()
        filters = []
        for col in candidates:
            for value in frame[col].dropna().astype(str).unique():
                if value.casefold() == target:
                    filters.append({"column": col, "value": value})
        if len(filters) != 1:
            raise QuestionGuidance("Choose one matching category from the selected rows, for example ‘where region = West’.")
        plan["filter"] = filters[0]
    return plan


def scalar_result(frame, plan):
    selected = frame
    scope = plan.get("filter")
    if scope:
        selected = frame[frame[scope["column"]].astype("string").eq(scope["value"])]
    values = selected[plan["value_column"]].dropna()
    if values.empty:
        raise QuestionGuidance("The matching rows contain no recorded values for that measure.")
    value = values.sum() if plan["aggregation"] == "sum" else values.mean()
    return {**plan, "matching_rows": len(selected), "values_used": len(values), "value": float(value)}
