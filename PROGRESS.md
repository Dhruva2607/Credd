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
