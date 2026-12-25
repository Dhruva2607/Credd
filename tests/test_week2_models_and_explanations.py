"""Week 2 tests: GRU attention masking, .keras load, SHAP value matching, and comparison artifacts."""

import json
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import joblib
import keras
import numpy as np
import pytest

from ml.config import DATA_PROCESSED_DIR, MODELS_DIR as MODELS_W1_DIR, REPORTS_DIR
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


def test_gru_keras_loads_and_padded_months_get_zero_attention():
    """Verify .keras model loads cleanly, real months sum to 1.0, and padded months get 0.0."""
    model_path = MODELS_W2_DIR / "gru_attention.keras"
    scaler_path = MODELS_W2_DIR / "scaler.pkl"
    assert model_path.exists()
    assert scaler_path.exists()

    model = keras.models.load_model(
        model_path,
        custom_objects={"TemporalAttention": TemporalAttention},
    )
    extractor = make_attention_extractor(model)
    scaler = joblib.load(scaler_path)

    raw_df = load_raw_dataframe().head(10)
    for cutoff, expected_real_steps in [("june", 3), ("july", 4), ("august", 5)]:
        built = build_sequence_features(raw_df, cutoff)
        X_pad, M_pad = scale_and_pad_sequences(built["X_seq"], scaler)
        probs, attn = extractor.predict([X_pad, M_pad], verbose=0)

        assert probs.shape == (10, 1)
        assert attn.shape == (10, 5)
        assert np.isfinite(probs).all()
        assert np.isfinite(attn).all()

        # Real months must sum to 1.0
        real_sums = attn[:, :expected_real_steps].sum(axis=1)
        np.testing.assert_allclose(real_sums, np.ones(10), atol=1e-5)

        # Padded months must be exact 0.0
        if expected_real_steps < 5:
            padded_vals = attn[:, expected_real_steps:]
            np.testing.assert_allclose(padded_vals, np.zeros_like(padded_vals), atol=1e-7)


def test_saved_test_attention_npz_sums_to_one_and_zero_padded():
    """Verify saved test_gru_attention.npz has exact 1.0 sum on real months and 0.0 on padded."""
    npz_path = DATA_PROCESSED_DIR / "test_gru_attention.npz"
    assert npz_path.exists()
    data = np.load(npz_path)
    for cutoff, steps in [("june", 3), ("july", 4), ("august", 5)]:
        attn = data[cutoff]
        assert attn.shape[0] == 4500
        np.testing.assert_allclose(attn[:, :steps].sum(axis=1), np.ones(4500), atol=1e-5)
        if steps < 5:
            np.testing.assert_allclose(attn[:, steps:], 0.0, atol=1e-7)


def test_shap_sentences_match_actual_values():
    """Verify SHAP explanations cite the exact feature values from X_flat."""
    raw_df = load_raw_dataframe()
    splits = load_splits()
    test_ids = set(splits["test_ids"][:5])
    sample_df = raw_df[raw_df["ID"].isin(test_ids)].reset_index(drop=True)

    built = build_sequence_features(sample_df, "august")
    xgb = joblib.load(MODELS_W1_DIR / "xgb_august.joblib")
    explanations = explain_xgboost_shap(xgb, built["X_flat"], built["flat_feature_names"], top_k=3)

    assert len(explanations) == len(sample_df)
    for row_idx, factors in enumerate(explanations):
        assert len(factors) == 3
        for f in factors:
            feat_idx = built["flat_feature_names"].index(f["feature"])
            actual_val = float(built["X_flat"][row_idx, feat_idx])
            assert f["value"] == pytest.approx(actual_val, abs=1e-5)
            # Check sentence contains the formatted value
            if f["feature"].endswith("pay_status"):
                assert str(int(round(actual_val))) in f["sentence"]
            elif f["feature"].endswith("no_previous_bill"):
                expected_word = "yes" if actual_val >= 0.5 else "no"
                assert expected_word in f["sentence"]
            else:
                assert f"{actual_val:.2f}" in f["sentence"] or f"{actual_val:+.2f}" in f["sentence"]


def test_change_flags_and_comparison_artifacts_exist():
    """Verify frozen config, comparison table, and group error-rate artifacts exist and are valid."""
    assert (MODELS_W2_DIR / "frozen_config.json").exists()
    assert (MODELS_W2_DIR / "calibrators.pkl").exists()
    assert (REPORTS_DIR / "week2_test_comparison.json").exists()
    assert (REPORTS_DIR / "week2_test_comparison.md").exists()
    assert (REPORTS_DIR / "week2_group_error_rates.json").exists()

    comp = json.loads((REPORTS_DIR / "week2_test_comparison.json").read_text(encoding="utf-8"))
    assert comp["frozen"]["primary_model"] in ("xgboost", "gru")
    for cutoff in ["june", "july", "august"]:
        for mname in ["logistic_regression", "xgboost", "gru", "ensemble"]:
            m = comp["test"][cutoff]["models"][mname]["all_test"]
            assert 0.0 < m["pr_auc"] < 1.0
            assert 0.0 < m["brier_score"] < 1.0

    # Verify change flag helper
    flags = compute_change_flags(np.array([-1.2, -0.5, 0.2]), threshold=-0.9292)
    assert list(flags) == [1, 0, 0]
