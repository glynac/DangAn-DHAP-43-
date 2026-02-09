from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os
import logging

import pandas as pd
from sqlalchemy import create_engine, text

PG_HOST = os.getenv("PG_HOST", "postgres")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DB = os.getenv("PG_DB", "airflow")
PG_USER = os.getenv("PG_USER", "airflow")
PG_PASSWORD = os.getenv("PG_PASSWORD", "airflow")

DATA_DIR = os.getenv("AIRFLOW_DATA_DIR", "/opt/airflow/data")
CSV_FILENAME = os.getenv("CSV_FILENAME", "customer_care_emails_sample.csv")
CSV_PATH = os.path.join(DATA_DIR, CSV_FILENAME)

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.customer_care_emails (
  subject TEXT,
  sender TEXT,
  receiver TEXT,
  timestamp TIMESTAMP,
  message_body TEXT,
  thread_id TEXT NOT NULL,
  email_types TEXT,
  email_status TEXT,
  email_criticality TEXT,
  product_types TEXT,
  agent_effectivity TEXT,
  agent_efficiency TEXT,
  customer_satisfaction FLOAT
);
"""


def get_engine():
    return create_engine(
        f"postgresql://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DB}"
    )


def create_table_if_not_exists():
    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(text(CREATE_TABLE_SQL))
        conn.commit()

def load_csv_to_postgres():
    if not os.path.isfile(CSV_PATH):
        raise FileNotFoundError(f"Don't find file CSV: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)

    df = df.dropna(subset=["thread_id"])
    
    engine = get_engine()
    df.to_sql(
        "customer_care_emails",
        engine,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=1000,
    )


with DAG(
    dag_id="customer_care_email_ingestion",
    start_date=datetime(2024, 1, 1),
    schedule_interval="0 2 * * *",
    catchup=False,
    tags=["ingestion", "csv", "postgres"],
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
    },
) as dag:
    create_table = PythonOperator(
        task_id="create_table",
        python_callable=create_table_if_not_exists,
    )
    load_csv = PythonOperator(
        task_id="load_csv",
        python_callable=load_csv_to_postgres,
    )
    create_table >> load_csv
