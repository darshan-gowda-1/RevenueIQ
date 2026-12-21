# Verification record

| Area | Checks performed |
|---|---|
| Dataset | Pinned file hash, 64,000 rows, 578 purchases, 9,394 visits, $67,258.13 in spending and no missing values |
| Python | 34 pytest cases passed on Linux with Python 3.12. Two dependency deprecation warnings occurred. |
| Training | Full pipeline trained twice. Campaign, uplift and policy tables matched. The forest classification threshold differed by about 1e-17 between runs. |
| PostgreSQL | Loaded the source twice on PostgreSQL 16.2, ran 35 numbered queries and reconciled counts and sales. |
| dbt | Two tables built and four data tests passed with dbt-postgres 1.11.0. |
| FastAPI | TestClient checks plus local HTTP requests for dashboard, health and a $100 plan yielding 2,000 contacts. |
| Streamlit | AppTest loaded all six views without exceptions. |
| HTML | Chromium desktop and 390-pixel mobile checks across all sections. Filter, zero-budget, $100 budget and CSV download tested. |
| Power BI | Validated 45 schema-bearing configuration and report files against Microsoft JSON schemas. Parsed model metadata and decompressed the embedded data to verify totals. |
| Excel | Rendered both worksheets, checked formulas and formatting, simulated budgets of $0, $300 and $500 and restored the default. |
| Notebooks | Executed all Python cells in order with an in-process runner, captured plots and tables, and validated both notebook structures. |
| Environment | Resolved Windows and Linux Python 3.12 training dependencies. The Windows launchers were not executed. |

The included PBIP source has not been opened in Power BI Desktop. A PBIX binary is not supplied. The Excel workbook has not been opened in Microsoft Excel. The optional VBA, Power Query, PivotTable, Goal Seek and Solver procedures require desktop validation. The Docker and Airflow definitions and GitHub Actions workflow are supplied for deployment and have not run on those platforms. The browser dashboard and Python services work independently of those integrations.

The source experiment is historical. Costs and margin are illustrative settings. Anonymous row IDs are only suitable for demonstrating a targeting policy. There is no connection to an email delivery service.
