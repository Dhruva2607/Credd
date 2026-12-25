"""Leakage-free feature engineering for June, July, and August cutoffs."""

import json
import numpy as np
import pandas as pd

from src.config import (
    CUTOFF_MONTHS,
    DATA_PROCESSED_DIR,
    DEMOGRAPHIC_COLS,
    ID_COL,
    LIMIT_COL,
    MONTHS_CHRONOLOGICAL,
    SEPTEMBER_COLS,
    TARGET_COL,
)


def compute_repayment_ratio(payment: np.ndarray, prev_bill: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Compute repayment ratio = this month's payment / previous month's bill.

    Handling of zero and negative previous bills:
    - If prev_bill > 0: ratio = clip(payment / prev_bill, 0.0, 5.0) and nonpos_flag = 0.
    - If prev_bill <= 0: ratio = 0.0 (no positive prior balance owed) and nonpos_flag = 1.
    """
    payment = np.asarray(payment, dtype=float)
    prev_bill = np.asarray(prev_bill, dtype=float)

    nonpos_flag = (prev_bill <= 0).astype(float)
    ratio = np.zeros_like(payment, dtype=float)
    pos_mask = prev_bill > 0
    ratio[pos_mask] = np.clip(payment[pos_mask] / prev_bill[pos_mask], 0.0, 5.0)
    return ratio, nonpos_flag


def get_allowed_month_specs(cutoff: str) -> list[dict]:
    """Return chronological month specs allowed up to and including `cutoff`."""
    if cutoff not in CUTOFF_MONTHS:
        raise ValueError(f"Unknown cutoff '{cutoff}'. Must be one of {list(CUTOFF_MONTHS)}")
    allowed_names = set(CUTOFF_MONTHS[cutoff])
    return [m for m in MONTHS_CHRONOLOGICAL if m["month"] in allowed_names]


def assert_no_leakage_columns(df_cols: list[str], cutoff: str) -> None:
    """Fail loudly if any post-cutoff, September, or demographic column is in feature columns."""
    allowed_names = set(CUTOFF_MONTHS[cutoff])
    forbidden = set(SEPTEMBER_COLS) | set(DEMOGRAPHIC_COLS) | {ID_COL, TARGET_COL}
    for m in MONTHS_CHRONOLOGICAL:
        if m["month"] not in allowed_names:
            forbidden.update([m["pay"], m["bill"], m["pay_amt"]])

    leaked = [c for c in df_cols if c in forbidden]
    if leaked:
        raise AssertionError(f"Leakage detected for cutoff '{cutoff}': forbidden columns {leaked}")

    # Also check derived column prefixes/suffixes for post-cutoff months
    disallowed_months = {m["month"] for m in MONTHS_CHRONOLOGICAL if m["month"] not in allowed_names}
    for col in df_cols:
        for dm in disallowed_months:
            if dm in col.lower():
                raise AssertionError(f"Leakage detected for cutoff '{cutoff}': '{col}' references '{dm}'")


def build_cutoff_features(
    raw_df: pd.DataFrame,
    cutoff: str,
    mom_drop_threshold: float | None = None,
    train_ids: set[int] | None = None,
) -> tuple[pd.DataFrame, float]:
    """
    Build tabular features for a given cutoff ('june', 'july', 'august').

    Returns (features_df, mom_drop_threshold_used).
    `features_df` contains ID, target, `not_yet_late` metadata, and model input features.
    """
    allowed_specs = get_allowed_month_specs(cutoff)
    feat = pd.DataFrame(index=raw_df.index)
    feat[ID_COL] = raw_df[ID_COL].astype(int)
    feat[TARGET_COL] = raw_df[TARGET_COL].astype(int)

    # Credit limit (log-scaled + raw)
    limit_bal = raw_df[LIMIT_COL].astype(float).clip(lower=1.0)
    feat["limit_bal"] = limit_bal
    feat["log_limit_bal"] = np.log1p(limit_bal)

    # Per-month features in chronological order
    pay_arrays = []
    bill_arrays = []
    pay_amt_arrays = []
    util_arrays = []
    ratio_arrays = []
    nonpos_arrays = []

    for i, m in enumerate(allowed_specs):
        m_name = m["month"]
        pay_val = raw_df[m["pay"]].astype(float).values
        bill_val = raw_df[m["bill"]].astype(float).values
        pay_amt_val = raw_df[m["pay_amt"]].astype(float).values
        util_val = bill_val / limit_bal.values

        feat[f"pay_status_{m_name}"] = pay_val
        feat[f"bill_amt_{m_name}"] = bill_val
        feat[f"pay_amt_{m_name}"] = pay_amt_val
        feat[f"util_{m_name}"] = util_val

        pay_arrays.append(pay_val)
        bill_arrays.append(bill_val)
        pay_amt_arrays.append(pay_amt_val)
        util_arrays.append(util_val)

        if i > 0:
            prev_bill = bill_arrays[i - 1]
            ratio, nonpos = compute_repayment_ratio(pay_amt_val, prev_bill)
            feat[f"repay_ratio_{m_name}"] = ratio
            feat[f"prev_bill_nonpos_{m_name}"] = nonpos
            ratio_arrays.append(ratio)
            nonpos_arrays.append(nonpos)

    pay_mat = np.column_stack(pay_arrays)
    bill_mat = np.column_stack(bill_arrays)
    pay_amt_mat = np.column_stack(pay_amt_arrays)
    util_mat = np.column_stack(util_arrays)
    ratio_mat = np.column_stack(ratio_arrays)

    # Aggregated trajectory features up to cutoff
    feat["max_pay_status"] = pay_mat.max(axis=1)
    feat["last_pay_status"] = pay_mat[:, -1]
    feat["num_months_late"] = (pay_mat > 0).sum(axis=1).astype(float)
    feat["not_yet_late"] = (pay_mat <= 0).all(axis=1).astype(int)

    feat["mean_util"] = util_mat.mean(axis=1)
    feat["max_util"] = util_mat.max(axis=1)
    feat["last_util"] = util_mat[:, -1]
    feat["util_change_first_to_last"] = util_mat[:, -1] - util_mat[:, 0]

    feat["mean_repay_ratio"] = ratio_mat.mean(axis=1)
    feat["min_repay_ratio"] = ratio_mat.min(axis=1)
    feat["last_repay_ratio"] = ratio_mat[:, -1]

    # Month-on-month repayment ratio change (available from June onwards since May is first ratio)
    mom_diffs = np.diff(ratio_mat, axis=1)  # shape (N, len(ratio_arrays) - 1)
    min_mom_diff = mom_diffs.min(axis=1)
    last_mom_diff = mom_diffs[:, -1]
    feat["min_mom_repay_ratio_change"] = min_mom_diff
    feat["last_mom_repay_ratio_change"] = last_mom_diff

    # Determine threshold on training data only if not provided
    if mom_drop_threshold is None:
        if train_ids is not None:
            train_mask = feat[ID_COL].isin(train_ids).values
            train_neg_diffs = min_mom_diff[train_mask & (min_mom_diff < 0)]
        else:
            train_neg_diffs = min_mom_diff[min_mom_diff < 0]
        if len(train_neg_diffs) > 0:
            # 10th percentile of negative month-on-month drops on training data
            mom_drop_threshold = float(np.percentile(train_neg_diffs, 10))
        else:
            mom_drop_threshold = -0.5

    feat["sharp_repay_drop_flag"] = (min_mom_diff <= mom_drop_threshold).astype(float)

    # Bill and payment totals
    feat["total_bill_up_to_cutoff"] = bill_mat.sum(axis=1)
    feat["total_pay_up_to_cutoff"] = pay_amt_mat.sum(axis=1)

    feature_cols = get_feature_columns(feat)
    assert_no_leakage_columns(feature_cols, cutoff)
    return feat, mom_drop_threshold


def get_feature_columns(feat_df: pd.DataFrame) -> list[str]:
    """Return model input feature column names (excluding ID, target, and metadata)."""
    exclude = {ID_COL, TARGET_COL, "not_yet_late"}
    return [c for c in feat_df.columns if c not in exclude]


def build_and_save_all_cutoffs(raw_df: pd.DataFrame, split_data: dict) -> dict:
    """Build and save feature CSVs and metadata for june, july, and august."""
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    train_ids = set(split_data["train_ids"])
    thresholds = {}
    for cutoff in ["june", "july", "august"]:
        feat_df, thresh = build_cutoff_features(raw_df, cutoff, train_ids=train_ids)
        feat_df.to_csv(DATA_PROCESSED_DIR / f"features_{cutoff}.csv", index=False)
        thresholds[cutoff] = thresh

    (DATA_PROCESSED_DIR / "mom_drop_thresholds.json").write_text(
        json.dumps(thresholds, indent=2), encoding="utf-8"
    )
    return thresholds


if __name__ == "__main__":
    from src.data_audit import load_raw_dataframe
    from src.splits import load_splits

    raw = load_raw_dataframe()
    splits = load_splits()
    thresholds = build_and_save_all_cutoffs(raw, splits)
    print("Built features for all cutoffs. MoM drop thresholds (train-only):", thresholds)
