# CreditPulse Progress Log

## Week 1: Data and Baselines

### Built
- `src/config.py`: Pinned `SEED=42`, chronological month mapping (April `PAY_6` -> September `PAY_0`), cutoff definitions (`june`, `july`, `august`), and excluded demographic/September columns.
- `src/data_audit.py`: Audited UCI Default of Credit Card Clients dataset (`30,000` rows, `25` columns, `0` missing values, `22.12%` default rate), verified chronological month mapping, documented undocumented `PAY` codes (`-2`, `0`) and `EDUCATION`/`MARRIAGE` codes, and hand-checked borrower IDs `1`, `2`, and `3`.
- `src/splits.py`: Created deterministic stratified `70/15/15` borrower split (`21,000` train / `4,500` val / `4,500` test) saved to `data/processed/split_ids.json`.
- `src/features.py`: Built leakage-free tabular features for `june` (33 features), `july` (39 features), and `august` (45 features) cutoffs, including repayment ratio with zero/negative previous bill handling, `not_yet_late` indicator, and training-only month-on-month repayment drop threshold (`-1.0`).
- `src/train_baselines.py`: Trained Logistic Regression (`class_weight="balanced"`) and XGBoost (`scale_pos_weight`) for each cutoff on `train` and evaluated on `val` only, saving models and calibration plots.
- `tests/test_week1_leakage_and_data.py`: 7 unit/integration tests covering chronological month ordering, hand-checked borrowers, strict post-cutoff/September leakage guards, zero/negative bill ratio handling, `not_yet_late` cutoff isolation, and split integrity.

### Commands
```powershell
.\.venv\Scripts\python.exe -m src.data_audit
.\.venv\Scripts\python.exe -m src.splits
.\.venv\Scripts\python.exe -m src.features
.\.venv\Scripts\python.exe -m src.train_baselines
.\.venv\Scripts\pytest.exe -v tests/test_week1_leakage_and_data.py
```

### Results (Validation Only — Test Set Untouched)
- **June (33 features):**
  - Logistic Regression: `PR-AUC=0.4244`, `R@10%=0.2643`, `Brier=0.2139` | NYL (`n=3742`): `PR-AUC=0.2354`, `R@10%=0.1510`, `Brier=0.1952`
  - XGBoost: `PR-AUC=0.4561`, `R@10%=0.2653`, `Brier=0.2035` | NYL (`n=3742`): `PR-AUC=0.2614`, `R@10%=0.1741`, `Brier=0.1853`
- **July (39 features):**
  - Logistic Regression: `PR-AUC=0.4414`, `R@10%=0.2764`, `Brier=0.2091` | NYL (`n=3527`): `PR-AUC=0.2218`, `R@10%=0.1426`, `Brier=0.1837`
  - XGBoost: `PR-AUC=0.4808`, `R@10%=0.2603`, `Brier=0.1981` | NYL (`n=3527`): `PR-AUC=0.2558`, `R@10%=0.1866`, `Brier=0.1718`
- **August (45 features):**
  - Logistic Regression: `PR-AUC=0.4688`, `R@10%=0.2824`, `Brier=0.2015` | NYL (`n=3355`): `PR-AUC=0.2190`, `R@10%=0.1477`, `Brier=0.1705`
  - XGBoost: `PR-AUC=0.5106`, `R@10%=0.2864`, `Brier=0.1890` | NYL (`n=3355`): `PR-AUC=0.2686`, `R@10%=0.2236`, `Brier=0.1577`
- **Pytest:** `7 passed in 2.89s`

### Problems & Resolutions
- Default system Python was 3.14.6 (too new for TensorFlow/Keras 3 wheels in Week 2), so created `.venv` with Python 3.11.9.
- Added `pyproject.toml` with `pythonpath = ["."]` so `pytest` resolves `src.*` imports cleanly.

### Open Questions
- None for Week 1. Ready to proceed to Week 2 (GRU with temporal attention, calibration, SHAP, and final test evaluation).


## Week 1 Plan Alignment Update (Currency-Free Features & `ml/` Package)

### Built / Updated
- Migrated `src/` to `ml/` (`ml/__init__.py`, `ml/config.py`, `ml/data_audit.py`, `ml/splits.py`, `ml/features.py`, `ml/train_baselines.py`) to match the updated plan (`ml/features.py` -> `build_sequence_features(df, cutoff_month)`).
- `ml/data_audit.py`: Added quantitative check confirming `PAY_AMT_t` pays `BILL_AMT_(t-1)` (`4,066`–`4,616` exact matches/month vs `582`–`671` for same-month bill) and verified `LIMIT_BAL <= 0` count is `0`.
- `ml/features.py`: Implemented `build_sequence_features(df, cutoff_month)` with the exact 6 currency-free features per month (`utilization_ratio` [0..3], `pay_to_bill_ratio` [0..5], `no_previous_bill`, `bill_change_pct` [-3..3], `pay_to_limit_ratio` [0..5], `pay_status`), rejecting `LIMIT_BAL <= 0`, and skipping `no_previous_bill == 1` months in the MoM `pay_to_bill_ratio` drop rule.
- `ml/train_baselines.py`: Re-trained Logistic Regression and XGBoost on the currency-free features (`18`, `24`, `30` features for June, July, August) on `train` and evaluated on `val` only.
- `tests/test_week1_leakage_and_data.py`: Expanded to 9 tests, adding `LIMIT_BAL <= 0` rejection, scale invariance (multiplying `LIMIT_BAL`, `BILL_AMT`, `PAY_AMT` by `7.5` leaves every feature unchanged), finite-value checks across all 30,000 rows, and `no_previous_bill` MoM skipping.

### Commands
```powershell
.\.venv\Scripts\python.exe -m ml.data_audit
.\.venv\Scripts\python.exe -m ml.train_baselines
.\.venv\Scripts\pytest.exe -v tests/test_week1_leakage_and_data.py
```

### Results (Validation Only — Test Set Untouched)
- **June (18 features, train MoM thresh `-0.7664`):**
  - Logistic Regression: `PR-AUC=0.4132`, `R@10%=0.2472`, `Brier=0.2226` | NYL (`n=3742`): `PR-AUC=0.2102`, `R@10%=0.1279`, `Brier=0.2112`
  - XGBoost: `PR-AUC=0.4489`, `R@10%=0.2643`, `Brier=0.2069` | NYL (`n=3742`): `PR-AUC=0.2458`, `R@10%=0.1649`, `Brier=0.1892`
- **July (24 features, train MoM thresh `-0.8612`):**
  - Logistic Regression: `PR-AUC=0.4313`, `R@10%=0.2603`, `Brier=0.2183` | NYL (`n=3527`): `PR-AUC=0.1932`, `R@10%=0.1092`, `Brier=0.2023`
  - XGBoost: `PR-AUC=0.4828`, `R@10%=0.2673`, `Brier=0.1993` | NYL (`n=3527`): `PR-AUC=0.2599`, `R@10%=0.2060`, `Brier=0.1746`
- **August (30 features, train MoM thresh `-0.9292`):**
  - Logistic Regression: `PR-AUC=0.4535`, `R@10%=0.2774`, `Brier=0.2110` | NYL (`n=3355`): `PR-AUC=0.1872`, `R@10%=0.1218`, `Brier=0.1915`
  - XGBoost: `PR-AUC=0.5035`, `R@10%=0.2824`, `Brier=0.1907` | NYL (`n=3355`): `PR-AUC=0.2618`, `R@10%=0.2156`, `Brier=0.1608`
- **Pytest:** `9 passed in 5.15s`

### Open Questions
- Ready for Week 2 (GRU with temporal attention, calibration, SHAP, change rule, and final test evaluation).


## Week 2: GRU, Explanations, Calibration, and Final Test Evaluation

### Built
- `ml/gru_model.py`: Built Keras 3 (TensorFlow backend) GRU with custom serializable `TemporalAttention` layer, masking padded timesteps in both GRU and attention softmax (`0.0` weight on padded steps), `AdamW`, `Dropout`, `EarlyStopping`, `ReduceLROnPlateau`, and `class_weight`. Fitted `StandardScaler` on training borrowers' real months only (`models/week2/scaler.pkl`). Trained across 3 seeds (`42`, `43`, `44`) and saved `models/week2/gru_attention.keras` (best seed `44`) and validation attention weights (`data/processed/val_gru_attention.npz`).
- `ml/calibrator.py` & `ml/calibrate_and_select.py`: Fitted Platt calibrators (`models/week2/calibrators.pkl`) on validation data for Logistic Regression, XGBoost, and GRU at each cutoff. Selected primary model (`xgboost`, headline val PR-AUC `0.4932` vs GRU `0.4862`) and optional ensemble (`0.3 * GRU + 0.7 * XGBoost`, headline val PR-AUC `0.4975`), freezing all choices in `models/week2/frozen_config.json`.
- `ml/explanations.py`: Implemented `explain_xgboost_shap` (`shap.TreeExplainer`) producing top-3 "model factors" sentences matching actual feature values, and `compute_change_flags` for sharp MoM `pay_to_bill_ratio` drops.
- `ml/evaluate_test.py`: Executed the one-time final evaluation on the held-out test set (`n=4,500`, `996` defaults / `22.13%`), generating `reports/week2_test_comparison.md`, `reports/week2_test_comparison.json`, test calibration plots (`reports/figures/week2_test_calibration_*.png`), `data/processed/test_gru_attention.npz`, and demographic group error-rate checks (`reports/week2_group_error_rates.json`).
- `tests/test_week2_models_and_explanations.py`: 4 tests verifying `.keras` load, real-month attention sum `1.0` & padded-month `0.0`, `test_gru_attention.npz` invariants, SHAP sentence value matching, and frozen comparison artifacts.

### Commands
```powershell
.\.venv\Scripts\python.exe -m ml.gru_model
.\.venv\Scripts\python.exe -m ml.calibrate_and_select
.\.venv\Scripts\python.exe -m ml.evaluate_test
.\.venv\Scripts\pytest.exe -v
```

### Results
- **GRU 3-Seed Validation Spread:** June `0.4472 +/- 0.0020`, July `0.4710 +/- 0.0016`, August `0.4984 +/- 0.0018` PR-AUC.
- **One-Time Test Set Comparison (PR-AUC / Recall@10% / Brier):**
  - **June:** LogReg `0.3911 / 0.2319 / 0.1597`, XGBoost `0.4198 / 0.2390 / 0.1559`, GRU `0.4152 / 0.2450 / 0.1561`, Ensemble `0.4220 / 0.2400 / 0.1553`
  - **July (headline):** LogReg `0.4155 / 0.2460 / 0.1569`, XGBoost `0.4338 / 0.2500 / 0.1536`, GRU `0.4342 / 0.2570 / 0.1530`, Ensemble `0.4393 / 0.2490 / 0.1528`
  - **August (headline):** LogReg `0.4389 / 0.2641 / 0.1532`, XGBoost `0.4715 / 0.2751 / 0.1470`, GRU `0.4639 / 0.2631 / 0.1486`, Ensemble `0.4783 / 0.2721 / 0.1466`
- **Pytest:** `13 passed in 18.98s`

### Problems & Resolutions
- `keras==3.16.0` raised `ValueError: NoneType copy mode not allowed` with `numpy==1.26.4` in `Variable.__array__`; upgraded `numpy` to `2.0.2` in `.venv` and `requirements.txt`.
- `PlattCalibrator` initially pickled under `__main__`; moved to `ml/calibrator.py` for clean cross-module loading.

### Open Questions
- Ready for Week 3 (PostgreSQL schema, idempotent seed script, FastAPI endpoints, and backend API tests; React frontend will wait for user's design template).


## Week 3 (Backend): PostgreSQL Schema, Seed Script, FastAPI Endpoints, and API Tests

### Built
- `backend/config.py`, `backend/database.py`, `backend/models.py`: Defined SQLAlchemy 2.0 ORM tables (`users`, `borrowers` with `split`, `monthly_snapshots`, `model_scores` with `model_name`, `model_version`, `cutoff_month`, and `cases`). Supports PostgreSQL via `DATABASE_URL` and defaults locally to SQLite (`data/creditpulse.db`).
- `backend/model_loader.py`: Singleton `ModelRegistry` loading `.keras` GRU model, `scaler.pkl`, `calibrators.pkl`, `xgb_*.joblib`, `logreg_*.joblib`, `frozen_config.json`, and `week2_test_comparison.json` once at API startup; imports `build_sequence_features` from `ml.features`.
- `backend/seed.py`: Idempotent seed script seeding the demo analyst (`analyst@creditpulse.dev`), `9,000` borrowers (`4,500` `val` + `4,500` `test`), `54,000` monthly snapshots (NT$ amounts + currency-free ratios), `54,000` calibrated model scores (`xgboost` + `gru` across `june`, `july`, `august` with SHAP factors & attention weights), and `4,500` initial `open` cases for test borrowers.
- `backend/auth.py` & `backend/schemas.py` & `backend/main.py`: Implemented JWT auth (`bcrypt`, token expiry, login rate limiting, `ALLOW_SIGNUP` toggle) and endpoints:
  - `POST /api/auth/signup`, `POST /api/auth/login`
  - `GET /api/watchlist` (test borrowers only, search, filter, sort, pagination)
  - `GET /api/borrowers/{id}` (`404` for unknown or non-test borrowers)
  - `PATCH /api/borrowers/{id}/case` (`open`/`contacted`/`closed`, note, `analyst_id`)
  - `GET /api/metrics/threshold` (validation borrowers only, optimism disclaimer)
  - `GET /api/metrics/models` (read-only final test comparison)
- `tests/test_week3_api.py`: 8 API tests covering `401` on missing/bad tokens, disabled sign-up (`403`), login rate limit (`429`), test-only watchlist + pagination, `404` for unknown/non-test borrowers, invalid threshold/case `422`, and idempotent reseeding.

### Commands
```powershell
.\.venv\Scripts\python.exe -m backend.seed
.\.venv\Scripts\pytest.exe -v
```

### Results
- `backend.seed` first run: `{'status': 'seeded', 'borrowers_added': 9000, 'total_borrowers': 9000}`
- `backend.seed` second run: `{'status': 'already_seeded', 'borrowers_added': 0, 'total_borrowers': 9000}`
- **Pytest:** `21 passed in 32.41s`

### Problems & Resolutions
- `email-validator` rejected `.local` TLD (`analyst@creditpulse.local`); updated default demo email to `analyst@creditpulse.dev`.
- Updated `backend/auth.py` to read `cfg.LOGIN_RATE_LIMIT_PER_MIN` dynamically so runtime/test overrides take effect.

### Open Questions
- Waiting for the user's React design template before building the frontend (Week 3 UI & Week 4 UI).


## Week 4: Borrower Detail UI, Copilot, Threshold Simulator, Model Comparison, and Docker

### Built
- `backend/copilot.py` & `POST /api/borrowers/{id}/chat`: Grounded Gemini copilot with deterministic guardrails (refuses other borrowers, score/case mutations, email sending, demographics, off-topic queries, and prompt-injection overrides; reports missing dataset fields), per-user (`10/min`, `50/day`) and total daily (`500/day`) rate limits, and zero demographic/user-detail leakage.
- `frontend/`: React + TypeScript + Vite + Tailwind CSS app styled to `design_ref/` (`LoginPage.tsx`, `WatchlistPage.tsx`, `BorrowerDetailPage.tsx`, `ThresholdPage.tsx`, `ModelsPage.tsx`, `Navbar.tsx`).
- `Dockerfile.backend`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`: Full-stack PostgreSQL 16 + FastAPI + React container setup.
- `tests/test_week4_copilot.py`: 16 fixed copilot questions + auth + rate-limit tests.
- `README.md`: Updated with Mermaid architecture diagram, local & Docker setup, final test comparison, fairness summary, copilot results (`16/16`), and limitations.

### Commands
```powershell
cd frontend; npm run build
.\.venv\Scripts\pytest.exe -v
```

### Results
- Frontend production build (`tsc -b && vite build`): succeeded (`dist/` built in `778ms`).
- Full `pytest` suite (Weeks 1–4): `24 passed`.
