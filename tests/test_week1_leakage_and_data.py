"""Week 1 tests: month ordering, hand-checked borrowers, leakage guards, currency-free scale invariance, and splits."""

import numpy as np
import pandas as pd
import pytest

from ml.config import (
    ID_COL,
    MONTHS_CHRONOLOGICAL,
    RAW_XLS_PATH,
    SEQUENCE_FEATURE_NAMES,
    TARGET_COL,
)
from ml.data_audit import load_raw_dataframe, verify_month_mapping
from ml.features import assert_no_leakage_columns, build_sequence_features
from ml.splits import load_splits


def _make_sample_df() -> pd.DataFrame:
    return pd.DataFrame([
        {
            "ID": 99991,
            "LIMIT_BAL": 50000,
            "SEX": 1, "EDUCATION": 2, "MARRIAGE": 1, "AGE": 30,
            "PAY_6": 0, "BILL_AMT6": 10000, "PAY_AMT6": 1000,   # April
            "PAY_5": 0, "BILL_AMT5": 12000, "PAY_AMT5": 5000,   # May: ratio 5000/10000 = 0.5
            "PAY_4": -1, "BILL_AMT4": 0, "PAY_AMT4": 6000,      # June: ratio 6000/12000 = 0.5
            "PAY_3": 0, "BILL_AMT3": 8000, "PAY_AMT3": 0,       # July: prev bill=0 -> no_previous_bill=1, ratio=0
            "PAY_2": 2, "BILL_AMT2": 10000, "PAY_AMT2": 2000,   # Aug: ratio 2000/8000 = 0.25 (late!)
            "PAY_0": 3, "BILL_AMT1": 15000, "PAY_AMT1": 0,      # Sept: post-cutoff!
            "default payment next month": 1,
        },
        {
            "ID": 99992,
            "LIMIT_BAL": 100000,
            "SEX": 2, "EDUCATION": 1, "MARRIAGE": 2, "AGE": 42,
            "PAY_6": -1, "BILL_AMT6": -500, "PAY_AMT6": 0,      # April: neg bill
            "PAY_5": 0, "BILL_AMT5": 20000, "PAY_AMT5": 100,    # May: prev bill=-500 -> no_previous_bill=1
            "PAY_4": 0, "BILL_AMT4": 20000, "PAY_AMT4": 10000,  # June: ratio 10000/20000 = 0.5
            "PAY_3": 0, "BILL_AMT3": 20000, "PAY_AMT3": 2000,   # July: ratio 2000/20000 = 0.1 (drop -0.4)
            "PAY_2": 0, "BILL_AMT2": 20000, "PAY_AMT2": 20000,  # Aug: ratio 1.0
            "PAY_0": 0, "BILL_AMT1": 20000, "PAY_AMT1": 20000,  # Sept
            "default payment next month": 0,
        },
    ])


def test_chronological_month_order():
    """Verify April -> September chronological mapping."""
    assert [m["month"] for m in MONTHS_CHRONOLOGICAL] == [
        "april", "may", "june", "july", "august", "september"
    ]
    assert [m["pay"] for m in MONTHS_CHRONOLOGICAL] == [
        "PAY_6", "PAY_5", "PAY_4", "PAY_3", "PAY_2", "PAY_0"
    ]
    assert [m["bill"] for m in MONTHS_CHRONOLOGICAL] == [
        "BILL_AMT6", "BILL_AMT5", "BILL_AMT4", "BILL_AMT3", "BILL_AMT2", "BILL_AMT1"
    ]
    assert [m["pay_amt"] for m in MONTHS_CHRONOLOGICAL] == [
        "PAY_AMT6", "PAY_AMT5", "PAY_AMT4", "PAY_AMT3", "PAY_AMT2", "PAY_AMT1"
    ]


@pytest.mark.skipif(not RAW_XLS_PATH.exists(), reason="Raw UCI XLS not present")
def test_three_borrowers_match_source_file_by_hand():
    """Verify IDs 1, 2, 3 match raw UCI Excel values in chronological April -> September order."""
    df = load_raw_dataframe()
    verify_month_mapping(df)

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


def test_leakage_guard_fails_if_post_cutoff_september_demographics_or_raw_enters():
    """A test MUST fail if post-cutoff, September, demographic, or raw currency columns enter inputs."""
    for bad_col in [
        "july_utilization_ratio",
        "august_pay_status",
        "september_pay_status",
        "PAY_0",
        "BILL_AMT3",
        "PAY_AMT2",
        "AGE",
        "SEX",
        "LIMIT_BAL",
        "bill_amt_april",
    ]:
        with pytest.raises(AssertionError):
            assert_no_leakage_columns(["april_utilization_ratio", bad_col], "june")

    for bad_col in ["august_utilization_ratio", "september_pay_status", "PAY_2", "PAY_0"]:
        with pytest.raises(AssertionError):
            assert_no_leakage_columns(["april_utilization_ratio", bad_col], "july")

    for bad_col in ["september_pay_status", "PAY_0", "BILL_AMT1", "PAY_AMT1"]:
        with pytest.raises(AssertionError):
            assert_no_leakage_columns(["april_utilization_ratio", bad_col], "august")


def test_rejects_nonpositive_limit_bal():
    """build_sequence_features must reject rows where LIMIT_BAL <= 0."""
    df = _make_sample_df()
    df.loc[0, "LIMIT_BAL"] = 0
    with pytest.raises(ValueError, match="LIMIT_BAL <= 0"):
        build_sequence_features(df, "june")

    df.loc[0, "LIMIT_BAL"] = -1000
    with pytest.raises(ValueError, match="LIMIT_BAL <= 0"):
        build_sequence_features(df, "august")


def test_scale_invariance_and_no_nan_or_inf():
    """Multiplying LIMIT_BAL and all BILL_AMT/PAY_AMT by the same factor leaves every feature unchanged."""
    df = _make_sample_df()
    scaled_df = df.copy()
    scale_factor = 7.5
    amount_cols = ["LIMIT_BAL"] + [
        c for m in MONTHS_CHRONOLOGICAL for c in (m["bill"], m["pay_amt"])
    ]
    scaled_df[amount_cols] = scaled_df[amount_cols] * scale_factor

    for cutoff in ["june", "july", "august"]:
        base = build_sequence_features(df, cutoff)
        scaled = build_sequence_features(scaled_df, cutoff)
        assert np.isfinite(base["X_seq"]).all()
        assert np.isfinite(base["X_flat"]).all()
        np.testing.assert_allclose(base["X_seq"], scaled["X_seq"], rtol=1e-6, atol=1e-6)
        np.testing.assert_allclose(base["X_flat"], scaled["X_flat"], rtol=1e-6, atol=1e-6)
        assert base["X_seq"].shape[2] == len(SEQUENCE_FEATURE_NAMES)


@pytest.mark.skipif(not RAW_XLS_PATH.exists(), reason="Raw UCI XLS not present")
def test_full_dataset_features_have_no_nan_or_inf():
    """Verify all 30,000 rows produce finite currency-free features for every cutoff."""
    df = load_raw_dataframe()
    for cutoff in ["june", "july", "august"]:
        built = build_sequence_features(df, cutoff)
        assert np.isfinite(built["X_seq"]).all()
        assert np.isfinite(built["X_flat"]).all()


def test_no_previous_bill_and_mom_skipping():
    """Verify no_previous_bill flags and that MoM drop skips months marked no_previous_bill."""
    df = _make_sample_df()
    aug = build_sequence_features(df, "august")
    # Row 0: April(no_prev=1), May(no_prev=0, ratio=0.5), June(no_prev=0, ratio=0.5),
    # July(no_prev=1, ratio=0), Aug(no_prev=0, ratio=0.25).
    # Only valid consecutive pair is May->June: 0.5 - 0.5 = 0.0 (July->Aug skipped because July has no_prev=1!)
    np.testing.assert_allclose(aug["X_seq"][0, :, 2], [1.0, 0.0, 0.0, 1.0, 0.0])
    assert float(aug["min_mom_repay_drop"][0]) == pytest.approx(0.0)

    # Row 1: April(no_prev=1), May(no_prev=1, neg prev bill), June(no_prev=0, ratio=0.5),
    # July(no_prev=0, ratio=0.1), Aug(no_prev=0, ratio=1.0).
    # Valid pairs: June->July (-0.4), July->Aug (+0.9) => min_mom_repay_drop = -0.4
    np.testing.assert_allclose(aug["X_seq"][1, :, 2], [1.0, 1.0, 0.0, 0.0, 0.0])
    assert float(aug["min_mom_repay_drop"][1]) == pytest.approx(-0.4, abs=1e-6)


def test_not_yet_late_respects_cutoff_only():
    """A borrower late only in August must still be 'not_yet_late == 1' at the June cutoff."""
    df = _make_sample_df()
    june = build_sequence_features(df, "june")
    aug = build_sequence_features(df, "august")
    assert int(june["not_yet_late"][0]) == 1
    assert int(aug["not_yet_late"][0]) == 0


def test_splits_disjoint_and_stratified():
    """Verify 70/15/15 borrower splits are disjoint and cover all 30,000 IDs."""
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
