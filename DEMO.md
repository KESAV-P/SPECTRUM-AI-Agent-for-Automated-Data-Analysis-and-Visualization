# SPECTRUM Prototype Demo

## Before the demo

From the project folder, activate the virtual environment and run:

```bash
streamlit run app.py
```

Open the local URL shown in the terminal (normally `http://localhost:8501`) and upload `data/sample_sales.csv`.

## Five-minute walkthrough

1. **Introduce the prototype.** SPECTRUM has three pages: **Explore Data**, **AI Analyst**, and **About**. The Explore page works without any API key. The analyst runs local rules and calculations.

2. **Show the data profile.** On the Explore page, upload `sample_sales.csv`. The app confirms "Loaded 12 rows and 7 columns." Point out the inferred column types, the missing `profit` value, the 10-row preview, and the new **Descriptive statistics** table (count/mean/std/min/max for each numeric column).

3. **Show a numeric summary.** Select `sales`. Expected: count 12, mean 1375, minimum 300, maximum 2400.

4. **Compare regions.** In the Group analysis section, choose `region`, `sales`, and **Sum**. Expected totals: West 5,550; North 3,900; South 3,800; East 3,250. Try switching the aggregation to **Median** or **Std** to show the new options.

5. **Show the correlation heatmap.** The heatmap appears automatically below the Group analysis section since the dataset has multiple numeric columns. Point out positive and negative correlations.

6. **Personalize the chart.** Change the chart type to **Heatmap** to show the correlation matrix as a visualization choice. Try **Bar**, **Pie**, or **Line** to see different views. Adjust the theme.

7. **Show a trend.** Choose **Line**, then select `order_date` and `sales`. The chart shows 12 dated records in chronological order.

8. **Demonstrate a filter.** Select `sales`, choose `greater than`, enter `1500`. The status caption confirms "Analysis uses 5 of 12 rows."

9. **Download filtered data.** Click the **Download filtered data as CSV** button to export the current filtered view.

10. **Plan and run a question.** Clear the filter to use all rows. Open Planning, choose a suggested question and press Use this plan. In Create & work press Analyze question.
11. **Verify the answer.** Open Testing & debugging, choose Question and inspect the reported check, trace and execution time.
12. **Try another schema.** Upload a text-only CSV. The plan offers a missing-value check. Upload a table with dates and a numeric measure to reveal running totals.

Excel imports use the first worksheet. Local planning supports a fixed analysis vocabulary. Reconciliation checks verify specific numerical properties; they do not establish that a question was interpreted correctly.
