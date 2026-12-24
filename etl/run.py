"""Run the whole ETL once: python -m etl.run"""

from etl.extract import extract
from etl.load import get_db, load
from etl.transform import transform


def main():
    readings, true_rul = transform(*extract())
    load(readings, true_rul, get_db())

    counts = readings["split"].value_counts()
    print(f"Loaded {counts['train']} train rows, {counts['test']} test rows "
          f"and {len(true_rul)} true RUL values.")


if __name__ == "__main__":
    main()
