# CreditPulse

A leakage-free credit default early-warning web application using Keras 3 (TensorFlow backend, GRU with temporal attention), XGBoost, FastAPI, PostgreSQL, and React, with calibrated risk scores, explanations, JWT authentication, and a grounded Gemini copilot.

## Dataset Attribution

This project uses the [UCI Default of Credit Card Clients dataset](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) (Yeh & Lien, 2009), licensed under **CC BY 4.0**.
- 30,000 Taiwanese cardholders, April to September 2005 (`22.12%` default rate).
- Chronological column order verified (raw file is newest-first: `PAY_6`/`BILL_AMT6`/`PAY_AMT6` = April through `PAY_0`/`BILL_AMT1`/`PAY_AMT1` = September).
- Payment in month `t` pays `BILL_AMT_(t-1)` (confirmed in `reports/week1_audit.md`: 4,066–4,616 exact matches/month vs 582–671 for same-month bill).
- September is **never** used as a model input; risk trajectories are scored at **June** (4 months before label), **July** (3 months before label), and **August** (2 months before label).
- All models use **currency-free** per-month features (`utilization_ratio`, `pay_to_bill_ratio`, `no_previous_bill`, `bill_change_pct`, `pay_to_limit_ratio`, `pay_status`) built in `ml/features.py` (`build_sequence_features`). Raw NT\$ amounts are for PostgreSQL display only.

## Setup (Python 3.11)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Download the dataset into `data/raw/default of credit card clients.xls` and run the ML pipeline & tests:

```powershell
.\.venv\Scripts\python.exe -m ml.data_audit
.\.venv\Scripts\python.exe -m ml.splits
.\.venv\Scripts\python.exe -m ml.train_baselines
.\.venv\Scripts\python.exe -m ml.gru_model
.\.venv\Scripts\python.exe -m ml.calibrate_and_select
.\.venv\Scripts\python.exe -m ml.evaluate_test
.\.venv\Scripts\python.exe -m backend.seed
.\.venv\Scripts\pytest.exe -v
```

### Run the Backend API

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --port 8000
```

- Demo analyst credentials (local default): `analyst@creditpulse.dev` / `CreditPulseDemo2026!`
- Set `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/creditpulse` for PostgreSQL; defaults to `sqlite:///./data/creditpulse.db` locally.
- Set `ALLOW_SIGNUP=false` for live demos.

## Final Test Set Comparison (`n = 4,500`, `22.13%` default rate)

- **Primary model (chosen on validation):** `xgboost` (`v1.0`) — headline validation PR-AUC `0.4932` vs GRU `0.4862`
- **Ensemble (comparison table only, chosen on validation):** `0.3 * GRU + 0.7 * XGBoost`
- **Does deep learning help?** On standalone PR-AUC, GRU matches XGBoost at July (`0.4342` vs `0.4338`) and trails slightly at August (`0.4639` vs `0.4715`), while combining GRU + XGBoost yields the best PR-AUC and lowest Brier score across all cutoffs.

| Cutoff | Model | All PR-AUC | All Recall@10% | All Brier | NYL PR-AUC | NYL Recall@10% | NYL Brier |
| --- | --- | --- | --- | --- | --- | --- | --- |
| June | Logistic Regression | 0.3911 | 0.2319 | 0.1597 | 0.2019 | 0.1041 | 0.1439 |
| June | XGBoost | 0.4198 | 0.2390 | 0.1559 | 0.2488 | 0.1669 | 0.1405 |
| June | GRU + Attention | 0.4152 | 0.2450 | 0.1561 | 0.2339 | 0.1562 | 0.1412 |
| June | Ensemble (0.3/0.7) | 0.4220 | 0.2400 | 0.1553 | 0.2497 | 0.1685 | 0.1403 |
| **July** (headline) | Logistic Regression | 0.4155 | 0.2460 | 0.1569 | 0.1950 | 0.1311 | 0.1352 |
| **July** (headline) | XGBoost | 0.4338 | 0.2500 | 0.1536 | 0.2339 | 0.1661 | 0.1324 |
| **July** (headline) | GRU + Attention | 0.4342 | 0.2570 | 0.1530 | 0.2268 | 0.1731 | 0.1322 |
| **July** (headline) | Ensemble (0.3/0.7) | 0.4393 | 0.2490 | 0.1528 | 0.2346 | 0.1713 | 0.1320 |
| **August** (headline) | Logistic Regression | 0.4389 | 0.2641 | 0.1532 | 0.1845 | 0.1212 | 0.1255 |
| **August** (headline) | XGBoost | 0.4715 | 0.2751 | 0.1470 | 0.2373 | 0.1919 | 0.1212 |
| **August** (headline) | GRU + Attention | 0.4639 | 0.2631 | 0.1486 | 0.2198 | 0.1758 | 0.1222 |
| **August** (headline) | Ensemble (0.3/0.7) | 0.4783 | 0.2721 | 0.1466 | 0.2349 | 0.1960 | 0.1211 |

- **GRU 3-Seed Validation Spread (`seeds 42, 43, 44`):** June `0.4472 ± 0.0020`, July `0.4710 ± 0.0016`, August `0.4984 ± 0.0018` PR-AUC.
- **Fairness / Group Error-Rate Summary:** Demographics (`SEX`, `AGE`, `EDUCATION`, `MARRIAGE`) are excluded from all model inputs and audited only in [reports/week2_test_comparison.md](reports/week2_test_comparison.md) and [reports/week2_group_error_rates.json](reports/week2_group_error_rates.json).
- **Limitations:** Trained on 2005 Taiwanese credit card data (`UCI #350`); currency-free ratios remove NT\$ units but do **not** establish cross-geography generalization without local retraining/testing.
