# CreditPulse

A leakage-free credit default early-warning web application using Keras 3 (TensorFlow backend, GRU with temporal attention), XGBoost, FastAPI, PostgreSQL, and React, with calibrated risk scores, explanations, JWT authentication, and a grounded Gemini copilot.

## Dataset Attribution

This project uses the [UCI Default of Credit Card Clients dataset](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) (Yeh & Lien, 2009), licensed under **CC BY 4.0**.
- 30,000 Taiwanese cardholders, April to September 2005 (`22.12%` default rate).
- Chronological column order verified (raw file is newest-first: `PAY_6`/`BILL_AMT6`/`PAY_AMT6` = April through `PAY_0`/`BILL_AMT1`/`PAY_AMT1` = September).
- Payment in month `t` pays `BILL_AMT_(t-1)` (confirmed quantitatively in `reports/week1_audit.md`: 4,066–4,616 exact matches/month vs 582–671 for same-month bill).
- September is **never** used as a model input; risk trajectories are scored at **June** (4 months before label), **July** (3 months before label), and **August** (2 months before label).
- All models use **currency-free** per-month features (`utilization_ratio`, `pay_to_bill_ratio`, `no_previous_bill`, `bill_change_pct`, `pay_to_limit_ratio`, `pay_status`) built in `ml/features.py` (`build_sequence_features`). Raw NT\$ amounts are for PostgreSQL display only.

## Setup (Python 3.11)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Download the dataset into `data/raw/default of credit card clients.xls` and run the Week 1 pipeline:

```powershell
.\.venv\Scripts\python.exe -m ml.data_audit
.\.venv\Scripts\python.exe -m ml.splits
.\.venv\Scripts\python.exe -m ml.train_baselines
.\.venv\Scripts\pytest.exe -v
```

## Week 1 Baseline Validation Results (Currency-Free Features, Test Set Untouched)

| Cutoff | Model | All Val PR-AUC | All Val Recall@10% | All Val Brier | NYL Val PR-AUC | NYL Val Recall@10% |
| --- | --- | --- | --- | --- | --- | --- |
| June (18 feats) | Logistic Regression | 0.4132 | 0.2472 | 0.2226 | 0.2102 | 0.1279 |
| June (18 feats) | XGBoost | 0.4489 | 0.2643 | 0.2069 | 0.2458 | 0.1649 |
| July (24 feats) | Logistic Regression | 0.4313 | 0.2603 | 0.2183 | 0.1932 | 0.1092 |
| July (24 feats) | XGBoost | 0.4828 | 0.2673 | 0.1993 | 0.2599 | 0.2060 |
| August (30 feats) | Logistic Regression | 0.4535 | 0.2774 | 0.2110 | 0.1872 | 0.1218 |
| August (30 feats) | XGBoost | 0.5035 | 0.2824 | 0.1907 | 0.2618 | 0.2156 |

*(NYL = "Not yet late": borrowers with no repayment status > 0 up to the cutoff month. Brier scores reflect uncalibrated class-weighted outputs prior to Week 2 calibration.)*
