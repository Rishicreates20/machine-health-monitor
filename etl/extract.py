"""Extract: read the raw FD001 text files exactly as NASA ships them."""

from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def read_raw_file(path):
    """Read one space-separated file that has no header row."""
    return pd.read_csv(path, sep=r"\s+", header=None)


def extract(raw_dir=RAW_DIR):
    """Return the raw train readings, test readings and true RUL values."""
    raw_dir = Path(raw_dir)
    train = read_raw_file(raw_dir / "train_FD001.txt")
    test = read_raw_file(raw_dir / "test_FD001.txt")
    true_rul = read_raw_file(raw_dir / "RUL_FD001.txt")
    return train, test, true_rul
