# The official Airflow image plus the two model libraries it does not include.
# pandas, scikit-learn, SQLAlchemy and psycopg2 are already in it.
FROM apache/airflow:3.4.1-python3.12

# xgboost-cpu is XGBoost without the large GPU libraries.
RUN pip install --no-cache-dir "statsmodels==0.15.0" "xgboost-cpu==3.5.0"
