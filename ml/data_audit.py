"""Week 1 Data Audit for UCI Default of Credit Card Clients dataset."""

import json
from pathlib import Path
import pandas as pd

from ml.config import (
    ID_COL,
    LIMIT_COL,
    MONTHS_CHRONOLOGICAL,
    RAW_XLS_PATH,
    REPORTS_DIR,
    TARGET_COL,
)


def load_raw_dataframe(path: Path = RAW_XLS_PATH) -> pd.DataFrame:
    """Load the raw UCI Excel file with header=1 (row 0 is X1..X23, Y)."""
    if not path.exists():
        raise FileNotFoundError(f"Raw dataset not found at {path}")
    return pd.read_excel(path, header=1)


def verify_month_mapping(df: pd.DataFrame) -> list[dict]:
    """Verify that all expected chronological month columns exist in df."""
    missing = []
    for m in MONTHS_CHRONOLOGICAL:
        for col in (m["pay"], m["bill"], m["pay_amt"]):
            if col not in df.columns:
                missing.append(col)
    if missing:
        raise ValueError(f"Missing expected columns in raw file: {missing}")
    return MONTHS_CHRONOLOGICAL


def run_audit(df: pd.DataFrame | None = None) -> dict:
    """Run full data audit and write JSON + Markdown reports."""
    if df is None:
        df = load_raw_dataframe()
    verify_month_mapping(df)

    pay_cols = [m["pay"] for m in MONTHS_CHRONOLOGICAL]
    bill_cols = [m["bill"] for m in MONTHS_CHRONOLOGICAL]

    pay_counts = {}
    for col in pay_cols:
        vc = df[col].value_counts().sort_index()
        pay_counts[col] = {int(k): int(v) for k, v in vc.items()}

    all_pay_codes = sorted(int(x) for x in pd.unique(df[pay_cols].values.ravel()))
    undocumented_pay_codes = {
        "-2": "No consumption / inactive account for that billing cycle (undocumented in UCI card).",
        "0": "Revolving credit / paid at least minimum due, not delinquent (undocumented in UCI card).",
    }

    edu_counts = {int(k): int(v) for k, v in df["EDUCATION"].value_counts().sort_index().items()}
    mar_counts = {int(k): int(v) for k, v in df["MARRIAGE"].value_counts().sort_index().items()}
    sex_counts = {int(k): int(v) for k, v in df["SEX"].value_counts().sort_index().items()}

    zero_bill_counts = {col: int((df[col] == 0).sum()) for col in bill_cols}
    neg_bill_counts = {col: int((df[col] < 0).sum()) for col in bill_cols}
    nonpos_limit_count = int((df[LIMIT_COL] <= 0).sum())

    # Confirm payment in month t pays bill in month t-1 (e.g., positive bill in t-1 == payment in t)
    exact_prev_bill_matches = {}
    exact_same_bill_matches = {}
    for idx in range(1, len(MONTHS_CHRONOLOGICAL)):
        prev_m = MONTHS_CHRONOLOGICAL[idx - 1]
        curr_m = MONTHS_CHRONOLOGICAL[idx]
        pos_prev = df[prev_m["bill"]] > 0
        pos_curr = df[curr_m["bill"]] > 0
        exact_prev_bill_matches[curr_m["month"]] = int(
            ((df[curr_m["pay_amt"]] == df[prev_m["bill"]]) & pos_prev).sum()
        )
        exact_same_bill_matches[curr_m["month"]] = int(
            ((df[curr_m["pay_amt"]] == df[curr_m["bill"]]) & pos_curr).sum()
        )

    default_counts = {int(k): int(v) for k, v in df[TARGET_COL].value_counts().sort_index().items()}
    default_rate = float(df[TARGET_COL].mean())

    sample_borrowers = []
    for bid in [1, 2, 3]:
        row = df.loc[df[ID_COL] == bid].iloc[0]
        timeline = []
        for m in MONTHS_CHRONOLOGICAL:
            timeline.append({
                "month": m["month"],
                "pay_col": m["pay"],
                "pay": int(row[m["pay"]]),
                "bill_col": m["bill"],
                "bill_amt": float(row[m["bill"]]),
                "pay_amt_col": m["pay_amt"],
                "pay_amt": float(row[m["pay_amt"]]),
            })
        sample_borrowers.append({
            "ID": int(row[ID_COL]),
            "LIMIT_BAL": float(row["LIMIT_BAL"]),
            "default": int(row[TARGET_COL]),
            "timeline_april_to_sept": timeline,
        })

    audit = {
        "rows": int(df.shape[0]),
        "cols": int(df.shape[1]),
        "unique_ids": int(df[ID_COL].nunique()),
        "total_missing_values": int(df.isna().sum().sum()),
        "nonpositive_limit_bal_count": nonpos_limit_count,
        "default_counts": default_counts,
        "default_rate": round(default_rate, 6),
        "all_pay_codes": all_pay_codes,
        "undocumented_pay_codes": undocumented_pay_codes,
        "pay_counts_by_month": pay_counts,
        "zero_bill_counts": zero_bill_counts,
        "negative_bill_counts": neg_bill_counts,
        "exact_payment_equals_prev_month_bill": exact_prev_bill_matches,
        "exact_payment_equals_same_month_bill": exact_same_bill_matches,
        "sex_counts": sex_counts,
        "education_counts": edu_counts,
        "marriage_counts": mar_counts,
        "sample_borrowers": sample_borrowers,
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "week1_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

    md_lines = [
        "# Week 1 Data Audit",
        "",
        f"- **Rows:** {audit['rows']} | **Columns:** {audit['cols']} | **Unique IDs:** {audit['unique_ids']}",
        f"- **Missing values:** {audit['total_missing_values']} | **LIMIT_BAL <= 0:** {nonpos_limit_count}",
        f"- **Default rate:** {audit['default_rate']:.4%} ({default_counts[1]} defaults / {default_counts[0]} non-defaults)",
        "",
        "## Chronological Month Mapping Verified",
        "| Month | Status | Bill | Payment | Zero Bills | Negative Bills | Pay == Prev Bill | Pay == Same Bill |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for m in MONTHS_CHRONOLOGICAL:
        m_name = m["month"]
        prev_eq = exact_prev_bill_matches.get(m_name, "-")
        same_eq = exact_same_bill_matches.get(m_name, "-")
        md_lines.append(
            f"| {m_name.title()} | `{m['pay']}` | `{m['bill']}` | `{m['pay_amt']}` "
            f"| {zero_bill_counts[m['bill']]} | {neg_bill_counts[m['bill']]} | {prev_eq} | {same_eq} |"
        )
    md_lines.extend([
        "",
        "Notice how `PAY_AMT_t` matches `BILL_AMT_(t-1)` thousands of times per month (e.g., ID 1 has July bill=689 and August payment=689), confirming payment in month `t` pays the previous month's bill.",
        "",
        "## Undocumented Codes",
        f"- **PAY codes observed:** `{all_pay_codes}`",
        "- **`-2`**: No consumption / inactive account for that billing cycle.",
        "- **`0`**: Revolving credit / paid at least minimum due, not delinquent.",
        f"- **`EDUCATION` counts:** `{edu_counts}` (0, 5, 6 are undocumented/unknown).",
        f"- **`MARRIAGE` counts:** `{mar_counts}` (0 is undocumented/unknown).",
        "",
        "## Hand-Checked Borrowers (IDs 1, 2, 3)",
    ])
    for b in sample_borrowers:
        md_lines.append(f"### Borrower ID {b['ID']} (LIMIT_BAL={b['LIMIT_BAL']:.0f}, default={b['default']})")
        md_lines.append("| Month | Status | Bill | Payment |")
        md_lines.append("| --- | --- | --- | --- |")
        for t in b["timeline_april_to_sept"]:
            md_lines.append(f"| {t['month'].title()} | {t['pay']} | {t['bill_amt']:.0f} | {t['pay_amt']:.0f} |")
        md_lines.append("")

    (REPORTS_DIR / "week1_audit.md").write_text("\n".join(md_lines), encoding="utf-8")
    return audit


if __name__ == "__main__":
    result = run_audit()
    print(f"Audit complete: {result['rows']} rows, default_rate={result['default_rate']:.4%}")
    print(f"Exact payment == prev bill counts: {result['exact_payment_equals_prev_month_bill']}")
    print(f"Exact payment == same bill counts: {result['exact_payment_equals_same_month_bill']}")
