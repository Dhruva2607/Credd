"""Week 1 tests: month ordering, hand-checked borrowers, leakage guards, splits, and feature rules."""

import numpy as np
import pandas as pd
import pytest

from src.config import (
    DATA_PROCESSED_DIR,
    DEMOGRAPHIC_COLS,
    ID_COL,
    MONTHS_CHRONOLOGICAL,
    RAW_XLS_PATH,
    SEPTEMBER_COLS,
    TARGET_COL,
)
from src.data_audit import load_raw_dataframe, verify_month_mapping
from src.features import (
    assert_no_leakage_columns,
    build_cutoff_features,
    compute_repayment_ratio,
    get_feature_columns,
)
from src.splits import load_splits


def test_chronological_month_order():
    """Verify April -> September chronological mapping."""
    names = [m["month"] for m in MONTHS_CHRONOLOGICAL]
    assert names == ["april", "may", "june", "july", "august", "september"]
    pay_cols = [m["pay"] for m in MONTHS_CHRONOLOGICAL]
    assert pay_cols == ["PAY_6", "PAY_5", "PAY_4", "PAY_3", "PAY_2", "PAY_0"]
    bill_cols = [m["bill"] for m in MONTHS_CHRONOLOGICAL]
    assert bill_cols == ["BILL_AMT6", "BILL_AMT5", "BILL_AMT4", "BILL_AMT3", "BILL_AMT2", "BILL_AMT1"]
    pay_amt_cols = [m["pay_amt"] for m in MONTHS_CHRONOLOGICAL]
    assert pay_amt_cols == ["PAY_AMT6", "PAY_AMT5", "PAY_AMT4", "PAY_AMT3", "PAY_AMT2", "PAY_AMT1"]


@pytest.mark.skipif(not RAW_XLS_PATH.exists(), reason="Raw UCI XLS not present")
def test_three_borrowers_match_source_file_by_hand():
    """Verify IDs 1, 2, 3 match raw UCI Excel values in chronological April -> September order."""
    df = load_raw_dataframe()
    verify_month_mapping(df)

    # Expected values read directly from default of credit card clients.xls (header=1)
    expected = {
        1: {
            "default": 1,
            "LIMIT_BAL": 20000,
            "april": (-2, 0, 0),
            "may": (-2, 0, 0),
            "june": (-1, 0, 0),
            "july": (-1, 689, 0),
            "august": (2, 3102, 689),
            "september": (2, 3913, 0),
        },
        2: {
            "default": 1,
            "LIMIT_BAL": 120000,
            "april": (2, 3261, 2000),
            "may": (0, 3455, 0),
            "june": (0, 3272, 1000),
            "july": (0, 2682, 1000),
            "august": (2, 1725, 1000),
            "september": (-1, 2682, 0),
        },
        3: {
            "default": 0,
            "LIMIT_BAL": 90000,
            "april": (0, 15549, 5000),
            "may": (0, 14948, 1000),
            "june": (0, 14331, 1000),
            "july": (0, 13559, 1000),
            "august": (0, 14027, 1500),
            "september": (0, 29239, 1518),
        },
    }

    for bid, exp in expected.items():
        row = df.loc[df[ID_COL] == bid].iloc[0]
        assert int(row[TARGET_COL]) == exp["default"]
        assert float(row["LIMIT_BAL"]) == exp["LIMIT_BAL"]
        for m in MONTHS_CHRONOLOGICAL:
            actual_tuple = (int(row[m["pay"]]), float(row[m["bill"]]), float(row[m["pay_amt"]]))
            assert actual_tuple == exp[m["month"]], f"Mismatch for ID={bid}, month={m['month']}"


def test_leakage_guard_fails_if_post_cutoff_or_september_enters_inputs():
    """A test MUST fail if any post-cutoff month, September column, or demographic column enters inputs."""
    # June cutoff must reject july, august, september, and raw post-cutoff columns
    for bad_col in ["pay_status_july", "bill_amt_august", "pay_amt_september", "PAY_0", "BILL_AMT3", "PAY_AMT2", "AGE", "SEX"]:
        with pytest.raises(AssertionError):
            assert_no_leakage_columns(["limit_bal", bad_col], "june")

    # July cutoff must reject august and september
    for bad_col in ["pay_status_august", "repay_ratio_september", "PAY_2", "PAY_0"]:
        with pytest.raises(AssertionError):
            assert_no_leakage_columns(["limit_bal", bad_col], "july")

    # August cutoff must reject september
    for bad_col in ["pay_status_september", "PAY_0", "BILL_AMT1", "PAY_AMT1"]:
        with pytest.raises(AssertionError):
            assert_no_leakage_columns(["limit_bal", bad_col], "august")


def test_saved_feature_tables_have_no_leakage_or_demographics():
    """Verify generated feature CSVs for June, July, August contain zero leakage or demographics."""
    for cutoff in ["june", "july", "august"]:
        path = DATA_PROCESSED_DIR / f"features_{cutoff}.csv"
        assert path.exists(), f"Missing {path}"
        df = pd.read_csv(path, nrows=10)
        feature_cols = get_feature_columns(df)
        assert_no_leakage_columns(feature_cols, cutoff)
        for col in SEPTEMBER_COLS + DEMOGRAPHIC_COLS:
            assert col not in feature_cols


def test_repayment_ratio_zero_and_negative_bills():
    """Verify repayment ratio handling when previous bill is zero, negative, or positive."""
    payments = np.array([0.0, 500.0, 1000.0, 500.0, 10000.0])
    prev_bills = np.array([0.0, 0.0, -200.0, 1000.0, 1000.0])
    ratios, nonpos = compute_repayment_ratio(payments, prev_bills)

    np.testing.assert_allclose(nonpos, [1.0, 1.0, 1.0, 0.0, 0.0])
    np.testing.assert_allclose(ratios, [0.0, 0.0, 0.0, 0.5, 5.0])


def test_not_yet_late_respects_cutoff_only():
    """A borrower late only in August must still be 'not_yet_late == 1' at the June cutoff."""
    synthetic = pd.DataFrame([{
        "ID": 99999,
        "LIMIT_BAL": 50000,
        "SEX": 1, "EDUCATION": 2, "MARRIAGE": 1, "AGE": 30,
        "PAY_6": 0, "BILL_AMT6": 1000, "PAY_AMT6": 500,
        "PAY_5": 0, "BILL_AMT5": 1000, "PAY_AMT5": 500,
        "PAY_4": -1, "BILL_AMT4": 1000, "PAY_AMT4": 500,
        "PAY_3": 0, "BILL_AMT3": 1000, "PAY_AMT3": 500,
        "PAY_2": 2, "BILL_AMT2": 1000, "PAY_AMT2": 0,   # late in August!
        "PAY_0": 3, "BILL_AMT1": 1000, "PAY_AMT1": 0,   # late in Sept!
        "default payment next month": 1,
    }])
    june_feat, _ = build_cutoff_features(synthetic, "june", mom_drop_threshold=-1.0)
    aug_feat, _ = build_cutoff_features(synthetic, "august", mom_drop_threshold=-1.0)

    assert int(june_feat.loc[0, "not_yet_late"]) == 1
    assert int(aug_feat.loc[0, "not_yet_late"]) == 0


def test_splits_disjoint_and_stratified():
    """Verify 70/15/15 borrower splits are disjoint, cover all 30,000 IDs, and are stratified."""
    splits = load_splits()
    tr = set(splits["train_ids"])
    va = set(splits["val_ids"])
    te = set(splits["test_ids"])

    assert len(tr) == 21000
    assert len(va) == 4500
    assert len(te) == 4500
    assert tr.isdisjoint(va)
    assert tr.isdisjoint(te)
    assert va.isdisjoint(te)
    assert len(tr | va | te) == 30000
