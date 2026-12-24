# Machine Health Monitor

A predictive maintenance pipeline for jet engines, built on NASA's C-MAPSS
sensor data (FD001). So far it has the ETL step: Python reads the raw files,
cleans them and loads them into PostgreSQL.

## Set up (Windows, PowerShell)

1. Install the packages:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Download `CMAPSSData.zip` from
   [NASA](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data) and
   copy `train_FD001.txt`, `test_FD001.txt` and `RUL_FD001.txt` into `data/raw/`.

3. In pgAdmin, create an empty database called `machine_health`.

4. Tell the ETL how to reach it, with your own password:

   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/machine_health"
   ```

   This lasts until you close the window. If the password has a special
   character such as `@`, write it URL-encoded (`@` is `%40`).

## Run

```powershell
python -m etl.run
pytest
```

The ETL creates its tables from `sql/schema.sql` the first time. You can run it
as often as you like: each run replaces the rows, so nothing is duplicated.

## How the ETL works

| Step | What it does |
| :--- | :--- |
| `etl/extract.py` | Reads the three text files as they are. |
| `etl/transform.py` | Names the 26 columns, drops sensors that never change in the training data, and adds `rul_label` (last cycle minus current cycle) to training rows. |
| `etl/load.py` | Deletes the old rows and inserts the new ones in a single transaction, so a failed load leaves the previous data untouched. |
