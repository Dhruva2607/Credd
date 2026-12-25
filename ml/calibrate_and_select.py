"""Calibrate all models on validation data, select primary model & ensemble weight, and freeze."""

import json
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import joblib
import keras
import numpy as np

from ml.calibrator import PlattCalibrator
from ml.config import DATA_PROCESSED_DIR, ID_COL, MODELS_DIR as MODELS_W1_DIR, TARGET_COL
from ml.data_audit import load_raw_dataframe
from ml.features import build_sequence_features
from ml.gru_model import MODELS_W2_DIR, TemporalAttention, scale_and_pad_sequences
from ml.splits import load_splits
from ml.train_baselines import compute_metrics


def calibrate_and_freeze() -> dict:
    """Calibrate LogReg, XGBoost, and GRU on validation data; choose primary model & ensemble weight."""
    raw_df = load_raw_dataframe()
    splits = load_splits()
    val_ids = set(splits["val_ids"])
    val_mask = raw_df[ID_COL].isin(val_ids).to_numpy()
    y_val = raw_df.loc[val_mask, TARGET_COL].to_numpy(dtype=int)

    scaler = joblib.load(MODELS_W2_DIR / "scaler.pkl")
    gru_model = keras.models.load_model(
        MODELS_W2_DIR / "gru_attention.keras",
        custom_objects={"TemporalAttention": TemporalAttention},
    )
    mom_thresholds = json.loads((DATA_PROCESSED_DIR / "mom_drop_thresholds.json").read_text(encoding="utf-8"))

    calibrators = {}
    val_cal_probs = {}
    val_summary = {}

    for cutoff in ["june", "july", "august"]:
        built = build_sequence_features(raw_df, cutoff)
        X_val_flat = built["X_flat"][val_mask]
        X_val_pad, M_val_pad = scale_and_pad_sequences(built["X_seq"][val_mask], scaler)
        nyl_val = built["not_yet_late"][val_mask] == 1

        logreg = joblib.load(MODELS_W1_DIR / f"logreg_{cutoff}.joblib")
        xgb = joblib.load(MODELS_W1_DIR / f"xgb_{cutoff}.joblib")

        raw_probs = {
            "logistic_regression": logreg.predict_proba(X_val_flat)[:, 1],
            "xgboost": xgb.predict_proba(X_val_flat)[:, 1],
            "gru": gru_model.predict([X_val_pad, M_val_pad], batch_size=512, verbose=0).ravel(),
        }

        calibrators[cutoff] = {}
        val_cal_probs[cutoff] = {}
        val_summary[cutoff] = {}

        for mname, p_raw in raw_probs.items():
            cal = PlattCalibrator().fit(p_raw, y_val)
            p_cal = cal.predict_proba(p_raw)
            calibrators[cutoff][mname] = cal
            val_cal_probs[cutoff][mname] = p_cal
            val_summary[cutoff][mname] = {
                "all_val": compute_metrics(y_val, p_cal),
                "not_yet_late_val": compute_metrics(y_val[nyl_val], p_cal[nyl_val]),
            }

    # Choose primary model between XGBoost and GRU using headline (July + August) validation PR-AUC
    xgb_headline = 0.5 * (
        val_summary["july"]["xgboost"]["all_val"]["pr_auc"]
        + val_summary["august"]["xgboost"]["all_val"]["pr_auc"]
    )
    gru_headline = 0.5 * (
        val_summary["july"]["gru"]["all_val"]["pr_auc"]
        + val_summary["august"]["gru"]["all_val"]["pr_auc"]
    )
    primary_model = "xgboost" if xgb_headline >= gru_headline else "gru"

    # Choose optional ensemble weight w_gru on validation headline PR-AUC
    best_w_gru = 0.5
    best_ens_headline = -1.0
    for w in np.linspace(0.0, 1.0, 11):
        w_f = round(float(w), 2)
        ens_july = w_f * val_cal_probs["july"]["gru"] + (1.0 - w_f) * val_cal_probs["july"]["xgboost"]
        ens_aug = w_f * val_cal_probs["august"]["gru"] + (1.0 - w_f) * val_cal_probs["august"]["xgboost"]
        score = 0.5 * (
            compute_metrics(y_val, ens_july)["pr_auc"]
            + compute_metrics(y_val, ens_aug)["pr_auc"]
        )
        if score > best_ens_headline:
            best_ens_headline = score
            best_w_gru = w_f

    for cutoff in ["june", "july", "august"]:
        built = build_sequence_features(raw_df, cutoff)
        nyl_val = built["not_yet_late"][val_mask] == 1
        ens_p = (
            best_w_gru * val_cal_probs[cutoff]["gru"]
            + (1.0 - best_w_gru) * val_cal_probs[cutoff]["xgboost"]
        )
        val_summary[cutoff]["ensemble"] = {
            "all_val": compute_metrics(y_val, ens_p),
            "not_yet_late_val": compute_metrics(y_val[nyl_val], ens_p[nyl_val]),
        }

    joblib.dump(calibrators, MODELS_W2_DIR / "calibrators.pkl")

    gru_seeds_info = json.loads((MODELS_W2_DIR / "gru_val_seeds.json").read_text(encoding="utf-8"))

    frozen_config = {
        "primary_model": primary_model,
        "primary_model_version": "v1.0",
        "xgboost_headline_val_prauc": round(xgb_headline, 6),
        "gru_headline_val_prauc": round(gru_headline, 6),
        "gru_best_seed": gru_seeds_info["best_seed"],
        "ensemble_w_gru": best_w_gru,
        "ensemble_w_xgb": round(1.0 - best_w_gru, 2),
        "ensemble_headline_val_prauc": round(best_ens_headline, 6),
        "mom_drop_thresholds": mom_thresholds,
        "validation_calibrated_metrics": val_summary,
    }
    (MODELS_W2_DIR / "frozen_config.json").write_text(
        json.dumps(frozen_config, indent=2), encoding="utf-8"
    )
    return frozen_config


if __name__ == "__main__":
    cfg = calibrate_and_freeze()
    print(
        f"Primary model selected on validation: {cfg['primary_model']} "
        f"(XGB headline PR-AUC={cfg['xgboost_headline_val_prauc']:.4f}, "
        f"GRU headline PR-AUC={cfg['gru_headline_val_prauc']:.4f})"
    )
    print(
        f"Ensemble weight chosen on validation: w_gru={cfg['ensemble_w_gru']}, "
        f"w_xgb={cfg['ensemble_w_xgb']} (headline PR-AUC={cfg['ensemble_headline_val_prauc']:.4f})"
    )
    for c in ["june", "july", "august"]:
        print(f"\n--- Calibrated Validation ({c.upper()}) ---")
        for m in ["logistic_regression", "xgboost", "gru", "ensemble"]:
            am = cfg["validation_calibrated_metrics"][c][m]["all_val"]
            print(f"  {m:20s} | PR-AUC={am['pr_auc']:.4f}, R@10%={am['recall_at_10pct']:.4f}, Brier={am['brier_score']:.4f}")
