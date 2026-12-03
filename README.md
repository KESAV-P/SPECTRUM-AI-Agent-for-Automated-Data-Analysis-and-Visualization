# SPECTRUM — AI Agent for Automated Data Analysis and Visualization

SPECTRUM analyzes CSV and XLSX tables on the Streamlit host using an in-process rule-based agent and Pandas. Run it on a company-controlled workstation to keep analysis local. No provider client, model download or API key is required. Streamlit usage telemetry is disabled and the default server bind is loopback.

## Analyst workspace

1. **Planning** detects measures, dates and categories and suggests questions for the selected data. Choose a question and click **Use this plan**.
2. **Create & work** shows compatible charts, answers the prepared question, and lets users inspect matching records.
3. **Testing & debugging** compares supported outputs against source counts, totals or other invariants. Inspect run details and timing. A passed check covers the displayed invariant only.

| Question | Guided action | Ways to explore |
|---|---|---|
| What changed between months? | Explain a monthly change | Pick two months, compare group totals, inspect increases and decreases, and download their source records |
| Who leads? | Rank groups | Compare bars or dots, change the number of groups, select points to inspect records |
| Who contributes most? | Show shares | Switch between a donut, treemap and percentage bars, then inspect a group |
| How does the total build up? | Track running total | See an area chart, step line or daily amounts and zoom the date range |
| Where are records incomplete? | Check missing data | Compare missing counts or a completeness grid and inspect rows with blanks |

For the sample dataset, ask “Compare monthly sales by region from 2025-03 to 2025-04”. Without explicit months the comparison uses the two latest months with recorded values. Filters apply before aggregation. An incomplete month can therefore have a smaller recorded total.

Under **Create & work**, try “Rank total sales by region”, “What share of sales comes from each product?”, “Show cumulative sales over time”, or “Which columns have missing values?”. The Explore Data page also offers manual filtering and chart controls.

## Pages

| Page | Description |
|---|---|
| 📊 **Explore Data** | Upload, profile, filter, group, and visualize your dataset manually |
| 🤖 **AI Analyst** | Ask a natural-language question; the agent plans and runs the analysis |
| 📖 **About** | Renders this README and DEMO guide inline |

## Features

- **Upload CSV or Excel (.xlsx)** files up to 25 MB
- **Data profile**: column types, missing values, 10-row preview, and descriptive statistics (`describe()`)
- **Filter rows**: numeric conditions (`equals`, `greater than`, `less than`) or category match
- **Numeric summary**: count, mean, minimum, maximum for any numeric column
- **Group analysis** with aggregations: **Sum**, **Average**, **Median**, **Std**
- **Correlation heatmap** (auto-shown when ≥ 2 numeric columns)
- **Visualizations**: Bar, Line, Pie, Scatter, Histogram, Box, **Heatmap**
- **Download** filtered data as CSV directly from the Explore page
- **Local AI Analyst** uses a rule-based planner and predefined calculations.
  - Analysis types: `numeric_summary`, `grouped_analysis`, `time_trend`, **`correlation`**, **`outlier_detection`**
  - Download result as JSON
  - **History panel**: expander showing previous questions in the session

## Analysis types

| Operation | What it does |
|---|---|
| `numeric_summary` | Count, mean, min, max for a chosen column |
| `grouped_analysis` | Aggregate a numeric column by a categorical column |
| `time_trend` | Aggregate a numeric column over a date column |
| `correlation` | Pearson correlation matrix across all numeric columns |
| `outlier_detection` | IQR-fence outlier count for a chosen column |

## Try the sample dataset

Upload [`data/sample_sales.csv`](data/sample_sales.csv) in the app. It contains fictional sales records with dates, regions, products, quantities, sales, profit, and one missing profit value.

Example questions for the AI Analyst:

- **Which region has the highest total sales?** → grouped_analysis, region × sales, Sum
- **What is the average profit by product?** → grouped_analysis, product × profit, Average
- **How do sales change over time?** → time_trend, order_date × sales
- **Show correlations between columns** → correlation heatmap
- **Find outliers in sales** → outlier_detection on sales column

## Run locally

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the app:

```bash
streamlit run app.py
```

## Run the evaluation checks

With the virtual environment active:

```bash
python -m unittest discover -s tests -v
```

Tests cover local calculations, upload workflows, interactive charts, planner guidance and reconciliation. The local runtime is designed for a trusted operator. Shared enterprise hosting still needs identity, authorization, resource isolation and operational review.
