from pathlib import Path
from datetime import timedelta

import pendulum

from airflow.decorators import dag, task
from airflow.operators.python import get_current_context
from airflow.providers.trino.hooks.trino import TrinoHook


SQL_DIR = Path("/opt/hw3/sql")


def run_sql(filename, day=None):
    sql = (SQL_DIR / filename).read_text(encoding="utf-8")

    if day is not None:
        sql = sql.replace("{{ ds }}", day)

    hook = TrinoHook(trino_conn_id="trino_shop")
    hook.run(sql, split_statements=True)


@dag(
    dag_id="hw3_shop",
    schedule="0 0 * * *",
    start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
    end_date=pendulum.datetime(2026, 7, 11, tz="UTC"),
    catchup=True,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1)
    }
)
def hw3_shop():

    @task
    def staging():
        run_sql("staging.sql")

    @task
    def intermediate():
        run_sql("intermediate.sql")

    @task
    def facts():
        day = get_current_context()["ds"]
        run_sql("facts.sql", day)

    @task
    def dimensions():
        run_sql("dimensions.sql")

    @task
    def check():
        day = get_current_context()["ds"]

        sql = (SQL_DIR / "check_day.sql").read_text(
            encoding="utf-8"
        )
        sql = sql.replace("{{ ds }}", day)

        hook = TrinoHook(trino_conn_id="trino_shop")
        violations = hook.get_records(sql)

        if violations:
            raise RuntimeError(
                f"Data check failed for {day}: {violations}"
            )

    staging() >> intermediate() >> facts() >> dimensions() >> check()


hw3_shop()