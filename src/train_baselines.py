"""Week 1 baseline training (Logistic Regression and XGBoost) and validation evaluation."""

import json
from pathlib import Path
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from src.config import DATA_PROCESSED_DIR, ID_COL, MODELS_DIR, REPORTS_DIR, SEED, TARGET_COL
from src.features import assert_no_leakage_columns, get_feature_columns
from src.splits import load_splits


def recall_at_alert_rate(y_true: np.ndarray, y_prob: np.ndarray, alert_rate: float = 0.10) -> float:
    """Compute recall when flagging the top `alert_rate` fraction of borrowers by predicted risk."""
    n = len(y_true)
    if n == 0 or y_true.sum() == 0:
        return 0.0
    k = max(1, int(np.floor(n * alert_rate)))
    top_idx = np.argsort(-y_prob, kind="mergesort")[:k]
    return float(y_true[top_idx].sum() / y_true.sum())


def compute_metrics(y_true: np.ndarray, y_prob: np.ndarray) -> dict:
    """Compute PR-AUC, recall@10%, and Brier score."""
    return {
        "n": int(len(y_true)),
        "positives": int(y_true.sum()),
        "positive_rate": round(float(y_true.mean()), 6) if len(y_true) > 0 else 0.0,
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 6),
        "recall_at_10pct": round(recall_at_alert_rate(y_true, y_prob, 0.10), 6),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 6),
    }


def save_calibration_plot(
    y_val: np.ndarray,
    probs_by_model: dict[str, np.ndarray],
    cutoff: str,
    out_path: Path,
) -> None:
    """Save validation calibration curve comparing baseline models for a cutoff."""
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot([0, 1], [0, 1], "k--", label="Perfectly calibrated")
    for name, probs in probs_by_model.items():
        frac_pos, mean_pred = calibration_curve(y_val, probs, n_bins=10, strategy="quantile")
        ax.plot(mean_pred, frac_pos, marker="o", label=name)
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Fraction of positives")
    ax.set_title(f"Validation Calibration Plot ({cutoff.title()} Cutoff)")
    ax.legend(loc="best")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def train_and_evaluate_week1() -> dict:
    """Train LogReg and XGBoost on train split for June, July, August; evaluate on val split only."""
    splits = load_splits()
    train_ids = set(splits["train_ids"])
    val_ids = set(splits["val_ids"])

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "figures").mkdir(parents=True, exist_ok=True)

    results = {}

    for cutoff in ["june", "july", "august"]:
        df = pd.read_csv(DATA_PROCESSED_DIR / f"features_{cutoff}.csv")
        feature_cols = get_feature_columns(df)
        assert_no_leakage_columns(feature_cols, cutoff)

        # Strictly use train and val ONLY (never touch test in Week 1)
        train_df = df[df[ID_COL].isin(train_ids)].reset_index(drop=True)
        val_df = df[df[ID_COL].isin(val_ids)].reset_index(drop=True)

        X_train = train_df[feature_cols].values
        y_train = train_df[TARGET_COL].values
        X_val = val_df[feature_cols].values
        y_val = val_df[TARGET_COL].values
        not_yet_late_val = val_df["not_yet_late"].values == 1

        # Class imbalance ratio for XGBoost
        neg_count = (y_train == 0).sum()
        pos_count = (y_train == 1).sum()
        scale_pos_weight = float(neg_count / pos_count)

        # 1. Logistic Regression (balanced class_weight)
        logreg = Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED)),
        ])
        logreg.fit(X_train, y_train)
        logreg_val_prob = logreg.predict_proba(X_val)[:, 1]
        joblib.dump(logreg, MODELS_DIR / f"logreg_{cutoff}.joblib")

        # 2. XGBoost
        xgb = XGBClassifier(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            scale_pos_weight=scale_pos_weight,
            eval_metric="aucpr",
            random_state=SEED,
            n_jobs=4,
        )
        xgb.fit(X_train, y_train)
        xgb_val_prob = xgb.predict_proba(X_val)[:, 1]
        joblib.dump(xgb, MODELS_DIR / f"xgb_{cutoff}.joblib")

        save_calibration_plot(
            y_val,
            {"LogisticRegression": logreg_val_prob, "XGBoost": xgb_val_prob},
            cutoff,
            REPORTS_DIR / "figures" / f"week1_val_calibration_{cutoff}.png",
        )

        results[cutoff] = {
            "n_features": len(feature_cols),
            "logistic_regression": {
                "all_val": compute_metrics(y_val, logreg_val_prob),
                "not_yet_late_val": compute_metrics(y_val[not_yet_late_val], logreg_val_prob[not_yet_late_val]),
            },
            "xgboost": {
                "all_val": compute_metrics(y_val, xgb_val_prob),
                "not_yet_late_val": compute_metrics(y_val[not_yet_late_val], xgb_val_prob[not_yet_late_val]),
            },
        }

    (REPORTS_DIR / "week1_val_metrics.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    res = train_and_evaluate_week1()
    for cutoff, models in res.items():
        print(f"\n=== Cutoff: {cutoff.upper()} (features={models['n_features']}) ===")
        for mname in ["logistic_regression", "xgboost"]:
            all_m = models[mname]["all_val"]
            nyl_m = models[mname]["not_yet_late_val"]
            print(
                f"  {mname:20s} | ALL: PR-AUC={all_m['pr_auc']:.4f}, R@10%={all_m['recall_at_10pct']:.4f}, Brier={all_m['brier_score']:.4f} "
                f"| NYL (n={nyl_m['n']}): PR-AUC={nyl_m['pr_auc']:.4f}, R@10%={nyl_m['recall_at_10pct']:.4f}, Brier={nyl_m['brier_score']:.4f}"
            )
