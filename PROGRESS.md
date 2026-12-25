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
