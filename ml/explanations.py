"""SHAP model factors (XGBoost) and MoM repayment-drop change flags."""

import numpy as np
import shap


def _format_factor_sentence(feature_name: str, value: float, shap_val: float) -> str:
    """Format a human-readable SHAP sentence using the exact feature value."""
    direction = "increased" if shap_val > 0 else "decreased"
    parts = feature_name.split("_", 1)
    month_label = parts[0].title()
    metric = parts[1] if len(parts) > 1 else feature_name

    if metric == "pay_status":
        return f"{month_label} repayment status is {int(round(value))} ({direction} risk, SHAP {shap_val:+.3f})"
    if metric == "utilization_ratio":
        return f"{month_label} utilization ratio is {value:.2f} ({direction} risk, SHAP {shap_val:+.3f})"
    if metric == "pay_to_bill_ratio":
        return f"{month_label} pay-to-bill ratio is {value:.2f} ({direction} risk, SHAP {shap_val:+.3f})"
    if metric == "pay_to_limit_ratio":
        return f"{month_label} pay-to-limit ratio is {value:.2f} ({direction} risk, SHAP {shap_val:+.3f})"
    if metric == "bill_change_pct":
        return f"{month_label} bill change is {value:+.2f}x limit ({direction} risk, SHAP {shap_val:+.3f})"
    if metric == "no_previous_bill":
        flag_str = "yes" if value >= 0.5 else "no"
        return f"{month_label} had no positive prior bill ({flag_str}) ({direction} risk, SHAP {shap_val:+.3f})"
    return f"{feature_name} = {value:.3f} ({direction} risk, SHAP {shap_val:+.3f})"


def explain_xgboost_shap(
    xgb_model,
    X_flat: np.ndarray,
    feature_names: list[str],
    top_k: int = 3,
) -> list[list[dict]]:
    """Compute top-k SHAP factors for each row in X_flat."""
    explainer = shap.TreeExplainer(xgb_model)
    shap_values = explainer.shap_values(X_flat)
    if isinstance(shap_values, list):
        shap_values = shap_values[1]

    explanations = []
    for i in range(X_flat.shape[0]):
        row_shap = shap_values[i]
        row_x = X_flat[i]
        top_idx = np.argsort(-np.abs(row_shap), kind="mergesort")[:top_k]
        factors = []
        for idx in top_idx:
            fname = feature_names[idx]
            val = float(row_x[idx])
            sv = float(row_shap[idx])
            factors.append({
                "feature": fname,
                "value": round(val, 6),
                "shap_value": round(sv, 6),
                "sentence": _format_factor_sentence(fname, val, sv),
            })
        explanations.append(factors)
    return explanations


def compute_change_flags(
    min_mom_repay_drop: np.ndarray,
    threshold: float,
) -> np.ndarray:
    """Return boolean/int array (1 = sharp drop in pay_to_bill_ratio, 0 = normal)."""
    return (min_mom_repay_drop <= threshold).astype(int)
