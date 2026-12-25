"""Central configuration for CreditPulse ML pipeline."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
DATA_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
MODELS_DIR = ROOT_DIR / "models" / "week1"
REPORTS_DIR = ROOT_DIR / "reports"

RAW_XLS_PATH = DATA_RAW_DIR / "default of credit card clients.xls"
UCI_DATASET_URL = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip"

SEED = 42

TARGET_COL = "default payment next month"
ID_COL = "ID"
LIMIT_COL = "LIMIT_BAL"
DEMOGRAPHIC_COLS = ["SEX", "EDUCATION", "MARRIAGE", "AGE"]

# Chronological month mapping (oldest -> newest)
# Raw UCI columns are newest-first (PAY_0 = Sept, ..., PAY_6 = April)
MONTHS_CHRONOLOGICAL = [
    {"month": "april", "index": 0, "pay": "PAY_6", "bill": "BILL_AMT6", "pay_amt": "PAY_AMT6"},
    {"month": "may", "index": 1, "pay": "PAY_5", "bill": "BILL_AMT5", "pay_amt": "PAY_AMT5"},
    {"month": "june", "index": 2, "pay": "PAY_4", "bill": "BILL_AMT4", "pay_amt": "PAY_AMT4"},
    {"month": "july", "index": 3, "pay": "PAY_3", "bill": "BILL_AMT3", "pay_amt": "PAY_AMT3"},
    {"month": "august", "index": 4, "pay": "PAY_2", "bill": "BILL_AMT2", "pay_amt": "PAY_AMT2"},
    # September is NEVER a model input
    {"month": "september", "index": 5, "pay": "PAY_0", "bill": "BILL_AMT1", "pay_amt": "PAY_AMT1"},
]

CUTOFF_MONTHS = {
    "june": ["april", "may", "june"],
    "july": ["april", "may", "june", "july"],
    "august": ["april", "may", "june", "july", "august"],
}

SEPTEMBER_COLS = ["PAY_0", "BILL_AMT1", "PAY_AMT1"]

# Exact 6 currency-free features per month in April -> August order
SEQUENCE_FEATURE_NAMES = [
    "utilization_ratio",
    "pay_to_bill_ratio",
    "no_previous_bill",
    "bill_change_pct",
    "pay_to_limit_ratio",
    "pay_status",
]
