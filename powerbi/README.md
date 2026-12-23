# Power BI dashboard

This folder has the measures, theme and layout. Build the report in Power BI Desktop and save it here as `churn_dashboard.pbix`.

1. Run `python run_pipeline.py`.
2. In Power BI Desktop choose **Get data > MySQL database** (server `localhost`, database `churn_db`) and select `customers`. To skip MySQL, choose **Get data > Text/CSV**, open `data/processed/telco_churn_clean.csv` and rename the table to `customers`.
3. Choose **View > Themes > Browse for themes** and open `theme.json`.
4. Add each formula from `measures.dax` with **New measure**. Format Churn Rate and Retention Rate as percentages.
5. Add the visuals:

| Visual | Fields |
|---|---|
| 4 cards | Total Customers, Churn Rate, Retention Rate, Lost Monthly Revenue |
| Bar chart | Contract, Churn Rate |
| Column chart | TenureGroup, Churn Rate |
| Bar chart | PaymentMethod, Churn Rate |
| Matrix | Contract (rows), InternetService (columns), Churn Rate (values) |
| Slicers | Contract, InternetService, gender, SeniorCitizen |

**Check the result:** the cards should show 7,043, 26.5%, 73.5% and $139.1K. With the Contract slicer set to Month-to-month, Churn Rate should be 42.7%.
