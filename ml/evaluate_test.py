"""One-time final test set evaluation and demographic group error-rate check (using frozen choices)."""

import json
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import joblib
import keras
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve

from ml.calibrator import PlattCalibrator  # noqa: F401
from ml.config import DATA_PROCESSED_DIR, ID_COL, MODELS_DIR as MODELS_W1_DIR, REPORTS_DIR, TARGET_COL
from ml.data_audit import load_raw_dataframe
from ml.explanations import compute_change_flags, explain_xgboost_shap
from ml.features import build_sequence_features
from ml.gru_model import (
    MODELS_W2_DIR,
    TemporalAttention,
    make_attention_extractor,
    scale_and_pad_sequences,
)
from ml.splits import load_splits
from ml.train_baselines import compute_metrics


def _save_test_calibration_plot(
    y_test: np.ndarray,
    probs_by_model: dict[str, np.ndarray],
    cutoff: str,
    out_path,
) -> None:
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot([0, 1], [0, 1], "k--", label="Perfectly calibrated")
    for name, probs in probs_by_model.items():
        frac_pos, mean_pred = calibration_curve(y_test, probs, n_bins=10, strategy="quantile")
        ax.plot(mean_pred, frac_pos, marker="o", label=name)
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Fraction of positives")
    ax.set_title(f"Test Set Calibration Plot ({cutoff.title()} Cutoff)")
    ax.legend(loc="best")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _group_error_rates(y_true: np.ndarray, y_prob: np.ndarray, group_series: pd.Series) -> list[dict]:
    """Compute FPR, FNR, Brier, and alert rate per demographic subgroup at top-10% alert threshold."""
    k = max(1, int(np.floor(len(y_true) * 0.10)))
    thresh = float(np.sort(y_prob)[-k])
    y_pred = (y_prob >= thresh).astype(int)

    rows = []
    for gval, idx in group_series.groupby(group_series).groups.items():
        mask = np.asarray(list(idx), dtype=int)
        yt = y_true[mask]
        yp = y_pred[mask]
        ypr = y_prob[mask]
        neg = (yt == 0).sum()
        pos = (yt == 1).sum()
        fpr = float(((yp == 1) & (yt == 0)).sum() / neg) if neg > 0 else 0.0
        fnr = float(((yp == 0) & (yt == 1)).sum() / pos) if pos > 0 else 0.0
        rows.append({
            "group": str(gval),
            "n": int(len(mask)),
            "default_rate": round(float(yt.mean()), 4),
            "alert_rate": round(float(yp.mean()), 4),
            "fpr": round(fpr, 4),
            "fnr": round(fnr, 4),
            "brier": round(float(np.mean((ypr - yt) ** 2)), 4),
        })
    return rows


def run_final_test_evaluation() -> dict:
    """Evaluate all frozen models once on the held-out test set (n=4,500)."""
    raw_df = load_raw_dataframe()
    splits = load_splits()
    test_ids = set(splits["test_ids"])
    test_mask = raw_df[ID_COL].isin(test_ids).to_numpy()
    test_df = raw_df.loc[test_mask].reset_index(drop=True)
    y_test = test_df[TARGET_COL].to_numpy(dtype=int)

    frozen_cfg = json.loads((MODELS_W2_DIR / "frozen_config.json").read_text(encoding="utf-8"))
    gru_seeds = json.loads((MODELS_W2_DIR / "gru_val_seeds.json").read_text(encoding="utf-8"))
    calibrators = joblib.load(MODELS_W2_DIR / "calibrators.pkl")
    scaler = joblib.load(MODELS_W2_DIR / "scaler.pkl")
    gru_model = keras.models.load_model(
        MODELS_W2_DIR / "gru_attention.keras",
        custom_objects={"TemporalAttention": TemporalAttention},
    )
    extractor = make_attention_extractor(gru_model)

    w_gru = frozen_cfg["ensemble_w_gru"]
    w_xgb = frozen_cfg["ensemble_w_xgb"]
    primary_model = frozen_cfg["primary_model"]
    mom_thresholds = frozen_cfg["mom_drop_thresholds"]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "figures").mkdir(parents=True, exist_ok=True)

    comparison = {}
    attn_test_records = {}
    primary_aug_probs = None

    for cutoff in ["june", "july", "august"]:
        built = build_sequence_features(test_df, cutoff)
        X_flat = built["X_flat"]
        X_pad, M_pad = scale_and_pad_sequences(built["X_seq"], scaler)
        nyl = built["not_yet_late"] == 1
        change_flags = compute_change_flags(built["min_mom_repay_drop"], mom_thresholds[cutoff])

        logreg = joblib.load(MODELS_W1_DIR / f"logreg_{cutoff}.joblib")
        xgb = joblib.load(MODELS_W1_DIR / f"xgb_{cutoff}.joblib")

        gru_raw_prob, attn_w = extractor.predict([X_pad, M_pad], batch_size=512, verbose=0)
        attn_test_records[cutoff] = attn_w

        raw_probs = {
            "logistic_regression": logreg.predict_proba(X_flat)[:, 1],
            "xgboost": xgb.predict_proba(X_flat)[:, 1],
            "gru": gru_raw_prob.ravel(),
        }

        cal_probs = {
            m: calibrators[cutoff][m].predict_proba(p) for m, p in raw_probs.items()
        }
        cal_probs["ensemble"] = w_gru * cal_probs["gru"] + w_xgb * cal_probs["xgboost"]

        if cutoff == "august":
            primary_aug_probs = cal_probs[primary_model]
            # Verify SHAP on first 5 test borrowers
            sample_shap = explain_xgboost_shap(xgb, X_flat[:5], built["flat_feature_names"], top_k=3)
            (REPORTS_DIR / "week2_shap_sample.json").write_text(
                json.dumps(sample_shap, indent=2), encoding="utf-8"
            )

        _save_test_calibration_plot(
            y_test,
            {
                "LogisticRegression": cal_probs["logistic_regression"],
                "XGBoost": cal_probs["xgboost"],
                "GRU+Attention": cal_probs["gru"],
                "Ensemble": cal_probs["ensemble"],
            },
            cutoff,
            REPORTS_DIR / "figures" / f"week2_test_calibration_{cutoff}.png",
        )

        comparison[cutoff] = {
            "change_flag_rate": round(float(change_flags.mean()), 4),
            "models": {},
        }
        for mname in ["logistic_regression", "xgboost", "gru", "ensemble"]:
            p = cal_probs[mname]
            comparison[cutoff]["models"][mname] = {
                "all_test": compute_metrics(y_test, p),
                "not_yet_late_test": compute_metrics(y_test[nyl], p[nyl]),
            }

    np.savez_compressed(
        DATA_PROCESSED_DIR / "test_gru_attention.npz",
        borrower_ids=test_df[ID_COL].to_numpy(dtype=int),
        june=attn_test_records["june"],
        july=attn_test_records["july"],
        august=attn_test_records["august"],
    )

    # Group error-rate check on test set (demographics excluded from inputs, audit only)
    age_bins = pd.cut(test_df["AGE"], bins=[0, 29, 44, 120], labels=["<30", "30-44", "45+"])
    group_checks = {
        "primary_model": primary_model,
        "cutoff": "august",
        "alert_rate_target": 0.10,
        "sex": _group_error_rates(y_test, primary_aug_probs, test_df["SEX"]),
        "age_group": _group_error_rates(y_test, primary_aug_probs, age_bins),
        "education": _group_error_rates(y_test, primary_aug_probs, test_df["EDUCATION"]),
        "marriage": _group_error_rates(y_test, primary_aug_probs, test_df["MARRIAGE"]),
    }

    (REPORTS_DIR / "week2_test_comparison.json").write_text(
        json.dumps({"frozen": frozen_cfg, "gru_3seed_val_spread": gru_seeds["spread"], "test": comparison}, indent=2),
        encoding="utf-8",
    )
    (REPORTS_DIR / "week2_group_error_rates.json").write_text(
        json.dumps(group_checks, indent=2), encoding="utf-8"
    )

    # Write Markdown comparison table
    md = [
        "# Week 2 Final Test Comparison (Frozen Models)",
        "",
        f"- **Primary model (chosen on validation):** `{primary_model}` ({frozen_cfg['primary_model_version']})",
        f"- **Ensemble weights (chosen on validation):** `{w_gru}` GRU + `{w_xgb}` XGBoost",
        f"- **Test set size:** `{len(y_test)}` borrowers (`{y_test.sum()}` defaults, `{y_test.mean():.2%}`)",
        "",
        "## Test Set Comparison Table",
        "| Cutoff | Model | All PR-AUC | All Recall@10% | All Brier | NYL PR-AUC | NYL Recall@10% | NYL Brier |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for cutoff in ["june", "july", "august"]:
        tag = f"**{cutoff.title()}** (headline)" if cutoff in ("july", "august") else cutoff.title()
        for mname in ["logistic_regression", "xgboost", "gru", "ensemble"]:
            a = comparison[cutoff]["models"][mname]["all_test"]
            nyl_m = comparison[cutoff]["models"][mname]["not_yet_late_test"]
            md.append(
                f"| {tag} | {mname} | {a['pr_auc']:.4f} | {a['recall_at_10pct']:.4f} | {a['brier_score']:.4f} "
                f"| {nyl_m['pr_auc']:.4f} | {nyl_m['recall_at_10pct']:.4f} | {nyl_m['brier_score']:.4f} |"
            )

    md.extend([
        "",
        "## GRU 3-Seed Spread (Validation)",
        "| Cutoff | PR-AUC (mean ± std) | Recall@10% (mean ± std) |",
        "| --- | --- | --- |",
    ])
    for cutoff in ["june", "july", "august"]:
        sp = gru_seeds["spread"][cutoff]
        md.append(
            f"| {cutoff.title()} | {sp['pr_auc_mean']:.4f} ± {sp['pr_auc_std']:.4f} "
            f"| {sp['recall_at_10pct_mean']:.4f} ± {sp['recall_at_10pct_std']:.4f} |"
        )

    md.extend([
        "",
        "## Group Error-Rate Check (August Primary Model, Top-10% Alert Threshold, Test Set)",
    ])
    for dim in ["sex", "age_group", "education", "marriage"]:
        md.append(f"### {dim}")
        md.append("| Group | N | Default Rate | Alert Rate | FPR | FNR | Brier |")
        md.append("| --- | --- | --- | --- | --- | --- | --- |")
        for r in group_checks[dim]:
            md.append(
                f"| {r['group']} | {r['n']} | {r['default_rate']:.4f} | {r['alert_rate']:.4f} "
                f"| {r['fpr']:.4f} | {r['fnr']:.4f} | {r['brier']:.4f} |"
            )
        md.append("")

    (REPORTS_DIR / "week2_test_comparison.md").write_text("\n".join(md), encoding="utf-8")
    return comparison


if __name__ == "__main__":
    comp = run_final_test_evaluation()
    for c in ["june", "july", "august"]:
        print(f"\n=== TEST SET ({c.upper()}) ===")
        for m in ["logistic_regression", "xgboost", "gru", "ensemble"]:
            am = comp[c]["models"][m]["all_test"]
            nm = comp[c]["models"][m]["not_yet_late_test"]
            print(
                f"  {m:20s} | ALL: PR-AUC={am['pr_auc']:.4f}, R@10%={am['recall_at_10pct']:.4f}, Brier={am['brier_score']:.4f} "
                f"| NYL: PR-AUC={nm['pr_auc']:.4f}, R@10%={nm['recall_at_10pct']:.4f}"
            )
