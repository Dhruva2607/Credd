"""Currency-free sequence feature builder for CreditPulse (shared by training, seeding, and API)."""

import numpy as np
import pandas as pd

from ml.config import (
    CUTOFF_MONTHS,
    DEMOGRAPHIC_COLS,
    ID_COL,
    LIMIT_COL,
    MONTHS_CHRONOLOGICAL,
    SEQUENCE_FEATURE_NAMES,
    SEPTEMBER_COLS,
    TARGET_COL,
)


def get_allowed_month_specs(cutoff_month: str) -> list[dict]:
    """Return chronological month specs allowed up to and including `cutoff_month`."""
    cutoff = cutoff_month.lower()
    if cutoff not in CUTOFF_MONTHS:
        raise ValueError(f"Unknown cutoff '{cutoff_month}'. Must be one of {list(CUTOFF_MONTHS)}")
    allowed_names = set(CUTOFF_MONTHS[cutoff])
    return [m for m in MONTHS_CHRONOLOGICAL if m["month"] in allowed_names]


def assert_no_leakage_columns(feature_names: list[str], cutoff_month: str) -> None:
    """Fail if any post-cutoff month, September, demographic, or raw currency column appears."""
    cutoff = cutoff_month.lower()
    allowed_names = set(CUTOFF_MONTHS[cutoff])
    disallowed_months = {m["month"] for m in MONTHS_CHRONOLOGICAL if m["month"] not in allowed_names}
    raw_currency_cols = {LIMIT_COL, "BILL_AMT", "PAY_AMT"}
    forbidden_exact = set(SEPTEMBER_COLS) | set(DEMOGRAPHIC_COLS) | {ID_COL, TARGET_COL}
    for m in MONTHS_CHRONOLOGICAL:
        if m["month"] not in allowed_names:
            forbidden_exact.update([m["pay"], m["bill"], m["pay_amt"]])

    for col in feature_names:
        if col in forbidden_exact:
            raise AssertionError(f"Leakage detected for cutoff '{cutoff}': forbidden column '{col}'")
        col_lower = col.lower()
        for dm in disallowed_months:
            if dm in col_lower:
                raise AssertionError(f"Leakage detected for cutoff '{cutoff}': '{col}' references '{dm}'")
        for raw_prefix in raw_currency_cols:
            if raw_prefix.lower() in col_lower:
                raise AssertionError(f"Raw currency column '{col}' is not allowed in model inputs")


def build_sequence_features(df: pd.DataFrame, cutoff_month: str) -> dict:
    """
    Build currency-free sequence features up to `cutoff_month` ('june', 'july', 'august').

    Rejects any row with LIMIT_BAL <= 0.
    Returns dict with:
      - X_seq: float32 array of shape (N, T, 6)
      - X_flat: float32 array of shape (N, T * 6)
      - flat_feature_names: list[str]
      - month_names: list[str]
      - not_yet_late: int array of shape (N,)
      - min_mom_repay_drop: float32 array of shape (N,) (skips months with no_previous_bill == 1)
    """
    if (df[LIMIT_COL] <= 0).any():
        bad_count = int((df[LIMIT_COL] <= 0).sum())
        raise ValueError(f"Rejected {bad_count} row(s) with {LIMIT_COL} <= 0.")

    allowed_specs = get_allowed_month_specs(cutoff_month)
    n_rows = len(df)
    n_steps = len(allowed_specs)
    limit_bal = df[LIMIT_COL].to_numpy(dtype=np.float64)

    X_seq = np.zeros((n_rows, n_steps, len(SEQUENCE_FEATURE_NAMES)), dtype=np.float32)
    flat_feature_names: list[str] = []
    month_names: list[str] = []

    prev_bill = None
    pay_statuses = []

    for t, m in enumerate(allowed_specs):
        m_name = m["month"]
        month_names.append(m_name)
        bill_t = df[m["bill"]].to_numpy(dtype=np.float64)
        pay_amt_t = df[m["pay_amt"]].to_numpy(dtype=np.float64)
        pay_status_t = df[m["pay"]].to_numpy(dtype=np.float64)
        pay_statuses.append(pay_status_t)

        utilization_ratio = np.clip(bill_t / limit_bal, 0.0, 3.0)
        pay_to_limit_ratio = np.clip(pay_amt_t / limit_bal, 0.0, 5.0)

        if t == 0:
            no_previous_bill = np.ones(n_rows, dtype=np.float64)
            pay_to_bill_ratio = np.zeros(n_rows, dtype=np.float64)
            bill_change_pct = np.zeros(n_rows, dtype=np.float64)
        else:
            pos_prev = prev_bill > 0.0
            no_previous_bill = (~pos_prev).astype(np.float64)
            pay_to_bill_ratio = np.zeros(n_rows, dtype=np.float64)
            pay_to_bill_ratio[pos_prev] = np.clip(pay_amt_t[pos_prev] / prev_bill[pos_prev], 0.0, 5.0)
            bill_change_pct = np.clip((bill_t - prev_bill) / limit_bal, -3.0, 3.0)

        X_seq[:, t, 0] = utilization_ratio
        X_seq[:, t, 1] = pay_to_bill_ratio
        X_seq[:, t, 2] = no_previous_bill
        X_seq[:, t, 3] = bill_change_pct
        X_seq[:, t, 4] = pay_to_limit_ratio
        X_seq[:, t, 5] = pay_status_t

        for fname in SEQUENCE_FEATURE_NAMES:
            flat_feature_names.append(f"{m_name}_{fname}")

        prev_bill = bill_t

    assert_no_leakage_columns(flat_feature_names, cutoff_month)

    if not np.isfinite(X_seq).all():
        raise ValueError("Non-finite values (NaN/Inf) found in build_sequence_features output.")

    pay_mat = np.column_stack(pay_statuses)
    not_yet_late = (pay_mat <= 0).all(axis=1).astype(int)

    # Month-on-month change in pay_to_bill_ratio, skipping any month marked no_previous_bill == 1
    ratios = X_seq[:, :, 1]
    no_prev = X_seq[:, :, 2] == 1.0
    min_mom_drop = np.zeros(n_rows, dtype=np.float32)

    if n_steps >= 2:
        valid_diffs = []
        for t in range(1, n_steps):
            valid_pair = (~no_prev[:, t - 1]) & (~no_prev[:, t])
            diff = np.where(valid_pair, ratios[:, t] - ratios[:, t - 1], np.nan)
            valid_diffs.append(diff)
        diff_mat = np.column_stack(valid_diffs)
        has_valid = ~np.isnan(diff_mat).all(axis=1)
        if has_valid.any():
            min_mom_drop[has_valid] = np.nanmin(diff_mat[has_valid], axis=1)

    return {
        "X_seq": X_seq,
        "X_flat": X_seq.reshape(n_rows, n_steps * len(SEQUENCE_FEATURE_NAMES)),
        "flat_feature_names": flat_feature_names,
        "month_names": month_names,
        "not_yet_late": not_yet_late,
        "min_mom_repay_drop": min_mom_drop,
    }


def fit_mom_drop_threshold(min_mom_drops: np.ndarray, train_mask: np.ndarray) -> float:
    """Set sharp-drop threshold on training borrowers' negative MoM drops (10th percentile)."""
    train_neg = min_mom_drops[train_mask & (min_mom_drops < 0)]
    if len(train_neg) == 0:
        return -0.5
    return float(np.percentile(train_neg, 10))
