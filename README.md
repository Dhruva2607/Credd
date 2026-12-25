# CreditPulse

A leakage-free credit default early-warning web application using Keras 3 (TensorFlow backend, GRU with temporal attention), XGBoost, FastAPI, PostgreSQL, and React, with calibrated risk scores, explanations, JWT authentication, and a grounded Gemini copilot.

## Dataset Attribution

This project uses the [UCI Default of Credit Card Clients dataset](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) (Yeh & Lien, 2009), licensed under **CC BY 4.0**.
- 30,000 Taiwanese cardholders, April to September 2005 (`22.12%` default rate).
- Chronological column order verified (raw file is newest-first: `PAY_6`/`BILL_AMT6`/`PAY_AMT6` = April through `PAY_0`/`BILL_AMT1`/`PAY_AMT1` = September).
- September is **never** used as a model input; risk trajectories are scored at **June** (4 months before label), **July** (3 months before label), and **August** (2 months before label).

## Setup (Python 3.11)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Download the dataset into `data/raw/default of credit card clients.xls` and run the Week 1 pipeline:

```powershell
.\.venv\Scripts\python.exe -m src.data_audit
.\.venv\Scripts\python.exe -m src.splits
.\.venv\Scripts\python.exe -m src.features
.\.venv\Scripts\python.exe -m src.train_baselines
.\.venv\Scripts\pytest.exe -v
```

## Week 1 Baseline Validation Results (Test Set Untouched)

| Cutoff | Model | All Val PR-AUC | All Val Recall@10% | All Val Brier | NYL Val PR-AUC | NYL Val Recall@10% |
| --- | --- | --- | --- | --- | --- | --- |
| June | Logistic Regression | 0.4244 | 0.2643 | 0.2139 | 0.2354 | 0.1510 |
| June | XGBoost | 0.4561 | 0.2653 | 0.2035 | 0.2614 | 0.1741 |
| July | Logistic Regression | 0.4414 | 0.2764 | 0.2091 | 0.2218 | 0.1426 |
| July | XGBoost | 0.4808 | 0.2603 | 0.1981 | 0.2558 | 0.1866 |
| August | Logistic Regression | 0.4688 | 0.2824 | 0.2015 | 0.2190 | 0.1477 |
| August | XGBoost | 0.5106 | 0.2864 | 0.1890 | 0.2686 | 0.2236 |

*(NYL = "Not yet late": borrowers with no repayment status > 0 up to the cutoff month. Brier scores reflect uncalibrated class-weighted outputs prior to Week 2 calibration.)*
