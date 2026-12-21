# RevenueIQ

**Which email generated incremental revenue, and should the retailer personalize its next campaign?**

RevenueIQ follows 64,000 randomized assignments from source validation to a budget-constrained contact plan. It includes a portable dashboard, a PostgreSQL warehouse, two executed notebooks, an Excel scenario workbook, a Power BI project, a FastAPI service and a Streamlit workbench.

[Executive brief](docs/Executive_Brief.pdf) · [Three-minute walkthrough](docs/Walkthrough.mp4) · [Methods and data dictionary](docs/Methods.md) · [Portfolio notes](docs/Portfolio.md)

![RevenueIQ overview](docs/Overview.png)

## Start here

1. Extract the entire ZIP. On Windows use a short folder such as `C:\RevenueIQ`.
2. Double-click **RevenueIQ.html**. It runs offline in a modern browser and includes all six views. No Python, API key or database is required to explore it.
3. Open **Budget planner**, set the budget to $100, cost to $0.05 and margin to 40%. Leave the other defaults unchanged. The plan selects 2,000 customers. Compare the forecast with the independent historical check, then download the proposed contacts. No emails are sent.
4. Open **Model lab** and **Experiments** to explain why the highest estimated profit might fail to replicate.

## What the experiment shows

| Two-week assignment | Customers | Buyers | Conversion | Observed sales | Sales per customer |
|---|---:|---:|---:|---:|---:|
| No email | 21,306 | 122 | 0.573% | $13,908.33 | $0.65 |
| Men's merchandise | 21,307 | 267 | 1.253% | $30,311.69 | $1.42 |
| Women's merchandise | 21,387 | 189 | 0.884% | $23,038.11 | $1.08 |

The men's email produced **0.681 percentage points** more purchases and **$0.770 more revenue per assigned customer** than control. The pointwise 95% bootstrap interval for incremental revenue was $0.484 to $1.056. The merchandise labels describe the campaign content. The dataset contains no customer gender field.

On 16,000 held-out customers, at 40% assumed margin and $0.05 per send, the unrestricted personalized strategy returned an estimated **$0.013 less profit per eligible customer** than the men's campaign sent to everyone. The paired approximate 95% interval ranged from −$0.092 to +$0.066. A fresh trial is warranted. The project makes no claim of realized savings.

## Run the Python apps

Use **64-bit Python 3.12**. On Windows, double-click `run-local.bat` for an isolated environment, FastAPI on port 8000 and Streamlit on port 8501. The first installation needs internet access. Close both terminals to stop the apps. For manual setup in PowerShell run the commands below from the project root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

In a second terminal in the same folder run

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

For macOS or Linux create the environment with `python3.12 -m venv .venv`, run `source .venv/bin/activate`, then replace the Windows interpreter path with `python`. XGBoost and LightGBM require an OpenMP runtime on some systems.

| Local page | What to use it for |
|---|---|
| [Dashboard](http://127.0.0.1:8000/) | Portable HTML as served by FastAPI |
| [API documentation](http://127.0.0.1:8000/docs) | Interactive schemas, predictions, contact plans and CSV exports |
| [Streamlit workbench](http://127.0.0.1:8501/) | Drill into customers, query models and export filtered data |

The services are intended for local use. They share the same Python modules and saved outputs. The Streamlit process can run independently of FastAPI. Restart both after a refresh because each process may cache data.

### Try the API

```powershell
$body = '{"budget":100,"cost":0.05,"margin":0.4,"cap":6000,"campaign":"Auto"}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/plan -ContentType application/json -Body $body
Invoke-WebRequest -Method Post -Uri 'http://127.0.0.1:8000/plan?csv=true' -ContentType application/json -Body $body -OutFile contacts.csv
```

`POST /predict` scores a new customer with the calibrated XGBoost benchmark. Use the sample defaults in Swagger. `POST /plan` selects among the pre-scored test population. It accepts proportions for margin and minimum lift. The dashboard displays percentages and percentage points. `GET /results/paired` exposes the paired policy comparisons.

## Rebuild from the source experiment

Activate the virtual environment or use its explicit interpreter. CPU training uses no paid service. Install the training dependencies only for the full pipeline.

```bash
python -m pip install -r requirements-train.txt
python run.py --train --test
```

This verifies the bundled source against its SHA-256 digest, regenerates experimental comparisons, trains clustering and purchase models, estimates treatment effects, writes MLflow metrics to a local SQLite database, recompiles the offline HTML and Power BI model, and runs the tests. Follow `output/build.log` for progress. Run `python run.py --test` for just the reporting refresh and tests. SQL snapshots update separately using the PostgreSQL commands below. The PDF, workbook, walkthrough and notebook outputs are reference snapshots. They are separate from the automated build.

`runs.db` is generated on training. To inspect metrics in Python use `import mlflow; mlflow.set_tracking_uri("sqlite:///runs.db"); print(mlflow.search_runs(experiment_names=["RevenueIQ"]))`. Run each training job in a fresh directory or let MLflow append to your own experiment history. No user records are sent to a remote service by default.

To rerun the notebooks locally, install `jupyterlab` in the training environment and run `python -m jupyterlab`. Open [Customer analysis](notebooks/01_Customer_analysis.ipynb) followed by [Model audit](notebooks/02_Model_audit.ipynb). Both contain saved outputs.

## Business intelligence

- **Excel** — [RevenueIQ.xlsx](docs/RevenueIQ.xlsx) compares both campaigns on the same budget. Change the amber cells for segment, budget, margin and cost. The formula model applies historical average lift. The dashboard planner uses individual estimates, so the two answer different questions. [ExcelTools.bas](docs/ExcelTools.bas) contains optional desktop automation.
- **Power BI** — Open [RevenueIQ.pbip](powerbi/RevenueIQ.pbip) in Power BI Desktop with project and enhanced report format support. Keep both adjacent folders. Select **Refresh** if data is initially empty. The model embeds a compressed aggregate table with Power Query M, 19 DAX measures and three disconnected scenario tables. No local CSV paths are required. The five pages cover executive overview, customer intelligence, marketing funnel, experiment effects and budget scenarios. Save As PBIX in Desktop if desired.
- See [Desktop tools](docs/Desktop.md) for the campaign assumptions, slicer behavior and optional Excel features.

## Warehouse and services

For local Docker Compose, create an untracked `.env` file in the root with a line of the form `PGPASSWORD=your_own_local_password`. Use a new password. Then run

```bash
docker compose up --build -d
docker compose logs warehouse
docker compose exec postgres psql -U riq -d revenueiq -c "SELECT * FROM riq.arm_stats"
docker compose down
```

The one-off warehouse container exits after loading the snapshot. Its CSV exports remain in the container. The supplied project already includes those outputs. PostgreSQL data persists in the named volume. Run `docker compose up -d postgres` for only the database.

For a native PostgreSQL 16 installation or a local Compose database, use a dedicated development database. The loader replaces rows in its own **riq** schema. Use the following in a PowerShell session with the training environment activated. Set the password to match the database.

```powershell
$env:PGPASSWORD = Read-Host 'Local database password'
$env:DATABASE_URL = 'postgresql://riq@localhost:5432/revenueiq'
python -m pip install dbt-postgres==1.11.0
python run.py --postgres --dbt --test
```

Set PGHOST, PGPORT, PGUSER and PGDATABASE as well if using a different connection for dbt. The Python loader uses DATABASE_URL. dbt uses the PG variables. The user needs permission to create the riq and analytics schemas. The 35 queries are in [questions.sql](sql/questions.sql). In a SQL editor first run `SET search_path TO riq, public;`. The corresponding CSVs in [output/sql](output/sql) use matching question numbers. An empty result with a header is valid for checks such as negative channel lift.

The optional [Airflow DAG](dags/revenueiq.py) is for a separately managed Airflow 2.10 environment on Linux. Mount the project on the worker, set RIQ_HOME and the database variables, install training and dbt dependencies in its .venv and copy the DAG into the scheduler's DAG folder. It runs on manual trigger because the source is a fixed experiment.

## Verification and scope

See [QA notes](docs/Verification.md) for the tested environment and remaining desktop checks. Inspect the workflow in [.github/workflows/test.yml](.github/workflows/test.yml) before running it on your own repository. This distribution is local. No GitHub push or cloud deployment occurred.

## Attribution and publication

Kevin Hillstrom published the [MineThatData E-Mail Analytics and Data Mining Challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html) in 2008. The [scikit-uplift data mirror](https://github.com/maks-sh/scikit-uplift-data/releases/download/hillstrom-v1/hillstorm_no_indices.csv.gz) provides the compressed source snapshot. This is a historical research case study. Check the dataset owner's redistribution terms before publicly hosting customer-level data, including the embedded scoring pool in the HTML. For a public portfolio you can show the brief, visuals and code with the source link and keep row-level artifacts private.
