"""Singleton ML artifact loader for FastAPI startup and seeding."""

import json
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from functools import lru_cache
import joblib
import keras

from ml.calibrator import PlattCalibrator  # noqa: F401
from ml.config import MODELS_DIR as MODELS_W1_DIR, REPORTS_DIR
from ml.features import build_sequence_features  # noqa: F401 (shared builder)
from ml.gru_model import MODELS_W2_DIR, TemporalAttention, make_attention_extractor


class ModelRegistry:
    """Holds all frozen ML models, scaler, calibrators, and comparison metrics in memory."""

    def __init__(self):
        self.frozen_config = json.loads(
            (MODELS_W2_DIR / "frozen_config.json").read_text(encoding="utf-8")
        )
        self.test_comparison = json.loads(
            (REPORTS_DIR / "week2_test_comparison.json").read_text(encoding="utf-8")
        )
        self.scaler = joblib.load(MODELS_W2_DIR / "scaler.pkl")
        self.calibrators = joblib.load(MODELS_W2_DIR / "calibrators.pkl")
        self.gru_model = keras.models.load_model(
            MODELS_W2_DIR / "gru_attention.keras",
            custom_objects={"TemporalAttention": TemporalAttention},
        )
        self.gru_extractor = make_attention_extractor(self.gru_model)
        self.xgb_models = {
            c: joblib.load(MODELS_W1_DIR / f"xgb_{c}.joblib")
            for c in ("june", "july", "august")
        }
        self.logreg_models = {
            c: joblib.load(MODELS_W1_DIR / f"logreg_{c}.joblib")
            for c in ("june", "july", "august")
        }

    @property
    def primary_model(self) -> str:
        return self.frozen_config["primary_model"]

    @property
    def primary_model_version(self) -> str:
        return self.frozen_config["primary_model_version"]


@lru_cache(maxsize=1)
def get_model_registry() -> ModelRegistry:
    """Load ML artifacts once per process."""
    return ModelRegistry()
