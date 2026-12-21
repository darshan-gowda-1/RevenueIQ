"""Optional Airflow 2.10 DAG. Supply the project and its venv to each worker."""

from airflow import DAG
from airflow.operators.bash import BashOperator
from datetime import datetime, timezone

with DAG(
    "revenueiq",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["analytics"],
) as dag:

    def task(name, cmd):
        return BashOperator(
            task_id=name,
            bash_command='set -eu\ncd "$RIQ_HOME"\n. .venv/bin/activate\n' + cmd,
        )

    train = task("rebuild", "python run.py --train")
    load = task("postgres", "python load_sql.py")
    transform = task(
        "dbt", "dbt build --project-dir warehouse --profiles-dir warehouse"
    )
    check = task("check", "python -m pytest -q")
    train >> load >> transform >> check
