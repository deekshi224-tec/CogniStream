FROM apache/airflow:2.10.3-python3.12

USER root
COPY requirements.txt /tmp/requirements.txt
USER airflow
RUN pip install --no-cache-dir polars clickhouse-connect
