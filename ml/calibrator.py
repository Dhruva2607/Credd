"""Platt calibrator for CreditPulse models."""

import numpy as np
from sklearn.linear_model import LogisticRegression


class PlattCalibrator:
    """Platt scaling on clipped log-odds of uncalibrated probabilities."""

    def __init__(self):
        self.lr = LogisticRegression(C=1e6, max_iter=1000)

    @staticmethod
    def _to_logits(probs: np.ndarray) -> np.ndarray:
        p = np.clip(np.asarray(probs, dtype=np.float64), 1e-6, 1.0 - 1e-6)
        return np.log(p / (1.0 - p)).reshape(-1, 1)

    def fit(self, probs: np.ndarray, y: np.ndarray) -> "PlattCalibrator":
        self.lr.fit(self._to_logits(probs), y)
        return self

    def predict_proba(self, probs: np.ndarray) -> np.ndarray:
        return self.lr.predict_proba(self._to_logits(probs))[:, 1]
