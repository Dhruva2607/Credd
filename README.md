# CreditPulse

A leakage-free credit default early-warning web application using **Keras 3** (TensorFlow backend, GRU with masked temporal attention), **XGBoost**, **FastAPI**, **PostgreSQL**, and **React**, with calibrated risk scores, plain-language explanations, JWT login, live account scoring, and a grounded **Gemini Risk Assistant**.

## Architecture

```mermaid
flowchart LR
  UCI["UCI Dataset (2005, 30,000 rows)"] --> FE["ml/features.py (Currency-Free Sequence Builder)"]
  LIVE["Manual / Current Accounts (/add-account)"] --> FE
  FE --> XGB["XGBoost (June/July/Aug)"]
  FE --> GRU["Keras 3 GRU + TemporalAttention"]
  XGB --> CAL["Platt Calibrators (Val-Fit)"]
  GRU --> CAL
  CAL --> PG["PostgreSQL / SQLite"]
  PG --> API["FastAPI + JWT + Rate Limits"]
  API --> UI["React + Tailwind UI"]
  API --> GEM["Grounded Gemini Risk Assistant"]
```

## Dataset & Timelines

- **Historical Benchmark Data:** Uses the [UCI Default of Credit Card Clients dataset](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) (Yeh & Lien, 2009), licensed under **CC BY 4.0** (`30,000` cardholders, April to September 2005, `22.12%` default rate).
  - Chronological column order verified (`PAY_6`/`BILL_AMT6`/`PAY_AMT6` = April through `PAY_0`/`BILL_AMT1`/`PAY_AMT1` = September).
  - Payment in month `t` pays `BILL_AMT_(t-1)` (confirmed in [reports/week1_audit.md](reports/week1_audit.md): `4,066–4,616` exact matches/month vs `582–671` for same-month bill).
  - September is **never** used as a model input; risk trajectories are scored at **June** (4 months before label), **July** (3 months before label), and **August** (2 months before label).
- **Current / Live Uploaded Accounts (`POST /api/borrowers` & `/add-account`):**
  - Analysts can upload current 4-month billing, payment, and delinquency timelines directly through the website in **TWD, USD, INR, EUR, or GBP**.
  - Because all models use **currency-free ratios** (`utilization_ratio`, `pay_to_bill_ratio`, `no_previous_bill`, `bill_change_pct`, `pay_to_limit_ratio`, `pay_status`) built in [ml/features.py](ml/features.py), newly uploaded accounts are scored in real time with `scaler.pkl`, `gru_attention.keras`, `xgb_*.joblib`, and `calibrators.pkl`, pinned to the Watchlist (`is_watched=True`, `source='manual'`), and immediately available in the Risk Assistant.

## Website Features

1. **Sign In / Sign Up (`/login`):** JWT authentication with `bcrypt`-hashed passwords, token expiry, login rate limiting (`10/min`), and `ALLOW_SIGNUP` toggle.
2. **Risk Watchlist (`/watchlist`):** Monitored accounts with **All Accounts | On Watch** toggle, statement cycle selector (`June`, `July`, `August`), search by ID, filters (Case Status, Payment Standing, Sudden Repayment Drop), sorting, pagination, bookmark/pin buttons, and active **Alert Threshold** filtering.
3. **Account Review (`/borrowers/:id`):** Default risk trend, 6-month Statement Balance vs. Payment Received SVG bar chart, plain-English **Key Risk Drivers** (SHAP), **Monthly Risk Weight** (GRU attention), **Case Management** (`open`, `contacted`, `closed` + notes), and the grounded **Risk Assistant** (`gemini-3.5-flash-lite`).
4. **Alert Thresholds (`/threshold`):** Interactive threshold slider (`10%–90%`), outreach cost calculator, live **Defaulters Caught vs. Alert Accuracy** SVG tradeoff curve, and **Apply to Watchlist**.
5. **Add Account (`/add-account`):** Dedicated tab to enter a new account's currency, credit limit, and 4-month billing/payment history, score it immediately, and keep it on watch.

## Local Setup

### 1. Python ML & Backend (Python 3.11)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Download the UCI Excel file into `data/raw/default of credit card clients.xls`, then run:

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

Start the FastAPI backend:

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. React Frontend

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Demo analyst login: `analyst@creditpulse.dev` / `CreditPulseDemo2026!`

### 3. Docker + PostgreSQL Deployment

Copy `.env.example` to `.env`, set `JWT_SECRET`, `POSTGRES_PASSWORD`, and `GEMINI_API_KEY`, then:

```bash
docker compose up --build
```

For managed PostgreSQL (Neon, Supabase, RDS, Cloud SQL), set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME` and run `python -m backend.seed` once.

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

## Fairness Summary & Limitations

- **Demographics Excluded from Inputs:** `SEX`, `AGE`, `EDUCATION`, and `MARRIAGE` are excluded from all models, PostgreSQL API responses, and the Gemini Risk Assistant. They are audited offline only in [reports/week2_test_comparison.md](reports/week2_test_comparison.md) and [reports/week2_group_error_rates.json](reports/week2_group_error_rates.json).
- **Historical Training Scope vs. Live Uploads:** Models were trained on 2005 Taiwanese credit card data (`UCI #350`). Currency-free ratios enable scoring live/current uploaded accounts across currencies (`TWD`, `USD`, `INR`, `EUR`, `GBP`), but they do **not** prove cross-geography or cross-era accuracy without retraining on local portfolios.
- **Threshold Planner Optimism:** The threshold simulator runs on validation data also used for Platt calibration, so simulated precision/recall may be slightly optimistic.

## Copilot Evaluation Results

- **Fixed Test Set (`tests/test_week4_copilot.py`):** **16 / 16 passed** (100% pass rate), covering DB-grounded values, outreach drafting (email/call scripts/escalation notes), missing-field acknowledgment, other-borrower refusal, portfolio-wide & legal/causal guarantee refusal, score/case mutation refusal, demographic/off-topic refusal, prompt-injection refusal, and per-minute / per-day `429` rate limits.
