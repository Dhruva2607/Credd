"""Keras 3 (TensorFlow backend) GRU with Temporal Attention for CreditPulse."""

import json
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import joblib
import keras
import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.preprocessing import StandardScaler
import tensorflow as tf

from ml.config import DATA_PROCESSED_DIR, ID_COL, ROOT_DIR, SEED, TARGET_COL
from ml.data_audit import load_raw_dataframe
from ml.features import build_sequence_features
from ml.splits import load_splits
from ml.train_baselines import recall_at_alert_rate

MODELS_W2_DIR = ROOT_DIR / "models" / "week2"
GRU_SEEDS = [42, 43, 44]
MAX_STEPS = 5
N_FEATURES = 6


@keras.saving.register_keras_serializable(package="creditpulse")
class TemporalAttention(keras.layers.Layer):
    """Masked temporal attention layer that assigns 0.0 weight to padded timesteps."""

    def __init__(self, units: int = 32, **kwargs):
        super().__init__(**kwargs)
        self.units = units
        self.proj_dense = keras.layers.Dense(units, activation="tanh", name="attn_proj")
        self.score_dense = keras.layers.Dense(1, use_bias=False, name="attn_score")

    def call(self, hidden_states, mask=None):
        # hidden_states: (batch, T, D), mask: (batch, T) bool
        scores = keras.ops.squeeze(self.score_dense(self.proj_dense(hidden_states)), axis=-1)
        if mask is not None:
            mask_bool = keras.ops.cast(mask, "bool")
            scores = keras.ops.where(mask_bool, scores, -1e9)
            attn_weights = keras.ops.softmax(scores, axis=1)
            attn_weights = keras.ops.where(mask_bool, attn_weights, 0.0)
        else:
            attn_weights = keras.ops.softmax(scores, axis=1)

        context = keras.ops.sum(
            hidden_states * keras.ops.expand_dims(attn_weights, axis=-1), axis=1
        )
        return context, attn_weights

    def get_config(self):
        cfg = super().get_config()
        cfg.update({"units": self.units})
        return cfg


def build_gru_attention_model(seed: int = SEED) -> keras.Model:
    """Build and compile the masked GRU + TemporalAttention model."""
    keras.utils.set_random_seed(seed)

    seq_input = keras.Input(shape=(MAX_STEPS, N_FEATURES), name="seq_input")
    mask_input = keras.Input(shape=(MAX_STEPS,), dtype="bool", name="mask_input")

    x = keras.layers.GRU(64, return_sequences=True, dropout=0.2, name="gru")(
        seq_input, mask=mask_input
    )
    x = keras.layers.Dropout(0.3, name="gru_dropout")(x)
    context, _ = TemporalAttention(units=32, name="temporal_attention")(x, mask_input)
    h = keras.layers.Dense(32, activation="relu", name="head_dense")(context)
    h = keras.layers.Dropout(0.2, name="head_dropout")(h)
    prob = keras.layers.Dense(1, activation="sigmoid", name="risk_score")(h)

    model = keras.Model(inputs=[seq_input, mask_input], outputs=prob, name="gru_temporal_attention")
    model.compile(
        optimizer=keras.optimizers.AdamW(learning_rate=1e-3, weight_decay=1e-4),
        loss="binary_crossentropy",
        metrics=[keras.metrics.AUC(curve="PR", name="pr_auc")],
    )
    return model


def make_attention_extractor(model: keras.Model) -> keras.Model:
    """Return a Model that outputs [risk_score, attention_weights] from a loaded GRU model."""
    attn_layer = model.get_layer("temporal_attention")
    return keras.Model(inputs=model.inputs, outputs=[model.output, attn_layer.output[1]])


def scale_and_pad_sequences(X_seq: np.ndarray, scaler: StandardScaler) -> tuple[np.ndarray, np.ndarray]:
    """Scale real timesteps using `scaler` (fit on train real months only), then zero-pad to 5 steps."""
    n_rows, t_steps, n_feat = X_seq.shape
    if t_steps > MAX_STEPS or n_feat != N_FEATURES:
        raise ValueError(f"Expected shape (N, <=5, 6), got {X_seq.shape}")

    scaled_real = scaler.transform(X_seq.reshape(-1, n_feat)).reshape(n_rows, t_steps, n_feat)
    X_padded = np.zeros((n_rows, MAX_STEPS, n_feat), dtype=np.float32)
    mask = np.zeros((n_rows, MAX_STEPS), dtype=bool)
    X_padded[:, :t_steps, :] = scaled_real
    mask[:, :t_steps] = True
    return X_padded, mask


def fit_sequence_scaler(X_seq_aug_train: np.ndarray) -> StandardScaler:
    """Fit StandardScaler on training borrowers' real months only (before padding)."""
    scaler = StandardScaler()
    scaler.fit(X_seq_aug_train.reshape(-1, N_FEATURES))
    return scaler


def train_gru_3_seeds() -> dict:
    """Train GRU on combined 3, 4, 5-month cuts across 3 seeds; evaluate on validation only."""
    raw_df = load_raw_dataframe()
    splits = load_splits()
    train_ids = set(splits["train_ids"])
    val_ids = set(splits["val_ids"])

    train_mask = raw_df[ID_COL].isin(train_ids).to_numpy()
    val_mask = raw_df[ID_COL].isin(val_ids).to_numpy()
    y_all = raw_df[TARGET_COL].to_numpy(dtype=np.float32)

    # Build sequence features per cutoff
    built_by_cutoff = {c: build_sequence_features(raw_df, c) for c in ["june", "july", "august"]}

    # Fit scaler on training borrowers' real months only (August has all 5 real months)
    scaler = fit_sequence_scaler(built_by_cutoff["august"]["X_seq"][train_mask])
    MODELS_W2_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(scaler, MODELS_W2_DIR / "scaler.pkl")

    # Prepare padded train & val sets combining all 3 cuts (keeping each borrower in same split)
    X_train_list, M_train_list, y_train_list = [], [], []
    val_data = {}
    for cutoff in ["june", "july", "august"]:
        X_pad, m_pad = scale_and_pad_sequences(built_by_cutoff[cutoff]["X_seq"], scaler)
        X_train_list.append(X_pad[train_mask])
        M_train_list.append(m_pad[train_mask])
        y_train_list.append(y_all[train_mask])
        val_data[cutoff] = (
            X_pad[val_mask],
            m_pad[val_mask],
            y_all[val_mask],
            built_by_cutoff[cutoff]["not_yet_late"][val_mask] == 1,
        )

    X_tr = np.concatenate(X_train_list, axis=0)
    M_tr = np.concatenate(M_train_list, axis=0)
    y_tr = np.concatenate(y_train_list, axis=0)

    X_va = np.concatenate([val_data[c][0] for c in ["june", "july", "august"]], axis=0)
    M_va = np.concatenate([val_data[c][1] for c in ["june", "july", "august"]], axis=0)
    y_va = np.concatenate([val_data[c][2] for c in ["june", "july", "august"]], axis=0)

    # Class weights for ~22.12% imbalance
    neg = float((y_tr == 0).sum())
    pos = float((y_tr == 1).sum())
    total = neg + pos
    class_weight = {0: total / (2.0 * neg), 1: total / (2.0 * pos)}

    seed_results = []
    best_seed = None
    best_headline_prauc = -1.0
    best_model = None

    for seed in GRU_SEEDS:
        tf.keras.backend.clear_session()
        model = build_gru_attention_model(seed=seed)
        # Shuffle training samples deterministically per seed
        rng = np.random.default_rng(seed)
        perm = rng.permutation(len(y_tr))

        callbacks = [
            keras.callbacks.EarlyStopping(
                monitor="val_pr_auc", mode="max", patience=6, restore_best_weights=True
            ),
            keras.callbacks.ReduceLROnPlateau(
                monitor="val_pr_auc", mode="max", factor=0.5, patience=3, min_lr=1e-5
            ),
        ]

        history = model.fit(
            [X_tr[perm], M_tr[perm]],
            y_tr[perm],
            validation_data=([X_va, M_va], y_va),
            epochs=35,
            batch_size=256,
            class_weight=class_weight,
            callbacks=callbacks,
            verbose=0,
        )

        # Evaluate per cutoff on validation
        per_cutoff = {}
        for cutoff in ["june", "july", "august"]:
            Xc, Mc, yc, nyl_c = val_data[cutoff]
            probs = model.predict([Xc, Mc], batch_size=512, verbose=0).ravel()
            per_cutoff[cutoff] = {
                "all_val": {
                    "pr_auc": round(float(average_precision_score(yc, probs)), 6),
                    "recall_at_10pct": round(recall_at_alert_rate(yc, probs, 0.10), 6),
                    "brier_score": round(float(brier_score_loss(yc, probs)), 6),
                },
                "not_yet_late_val": {
                    "pr_auc": round(float(average_precision_score(yc[nyl_c], probs[nyl_c])), 6),
                    "recall_at_10pct": round(recall_at_alert_rate(yc[nyl_c], probs[nyl_c], 0.10), 6),
                    "brier_score": round(float(brier_score_loss(yc[nyl_c], probs[nyl_c])), 6),
                },
            }

        headline_avg = 0.5 * (
            per_cutoff["july"]["all_val"]["pr_auc"] + per_cutoff["august"]["all_val"]["pr_auc"]
        )
        seed_results.append({
            "seed": seed,
            "epochs_trained": len(history.history["loss"]),
            "headline_val_prauc": round(headline_avg, 6),
            "per_cutoff": per_cutoff,
        })

        if headline_avg > best_headline_prauc:
            best_headline_prauc = headline_avg
            best_seed = seed
            best_model = model

    # Save best GRU model in .keras format
    best_model.save(MODELS_W2_DIR / "gru_attention.keras")

    # Compute 3-seed spread summary on validation
    spread = {}
    for cutoff in ["june", "july", "august"]:
        praucs = [s["per_cutoff"][cutoff]["all_val"]["pr_auc"] for s in seed_results]
        recalls = [s["per_cutoff"][cutoff]["all_val"]["recall_at_10pct"] for s in seed_results]
        spread[cutoff] = {
            "pr_auc_mean": round(float(np.mean(praucs)), 6),
            "pr_auc_std": round(float(np.std(praucs)), 6),
            "recall_at_10pct_mean": round(float(np.mean(recalls)), 6),
            "recall_at_10pct_std": round(float(np.std(recalls)), 6),
        }

    # Save validation attention weights for the chosen GRU model
    extractor = make_attention_extractor(best_model)
    attn_summary = {}
    val_ids_arr = raw_df.loc[val_mask, ID_COL].to_numpy(dtype=int)
    attn_records = {}
    for cutoff in ["june", "july", "august"]:
        Xc, Mc, _, _ = val_data[cutoff]
        _, attn_w = extractor.predict([Xc, Mc], batch_size=512, verbose=0)
        attn_records[cutoff] = attn_w
        attn_summary[cutoff] = {
            "mean_weights": [round(float(x), 6) for x in attn_w.mean(axis=0)],
            "max_padded_weight": float(attn_w[:, Mc[0].sum():].max()) if Mc[0].sum() < MAX_STEPS else 0.0,
        }

    np.savez_compressed(
        DATA_PROCESSED_DIR / "val_gru_attention.npz",
        borrower_ids=val_ids_arr,
        june=attn_records["june"],
        july=attn_records["july"],
        august=attn_records["august"],
    )

    out = {
        "best_seed": best_seed,
        "best_headline_val_prauc": round(best_headline_prauc, 6),
        "seeds": seed_results,
        "spread": spread,
        "attention_summary": attn_summary,
    }
    (MODELS_W2_DIR / "gru_val_seeds.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    summary = train_gru_3_seeds()
    print(f"Best GRU seed: {summary['best_seed']} (headline val PR-AUC={summary['best_headline_val_prauc']:.4f})")
    for c, sp in summary["spread"].items():
        print(
            f"  {c.upper():6s} | PR-AUC={sp['pr_auc_mean']:.4f} +/- {sp['pr_auc_std']:.4f} "
            f"| R@10%={sp['recall_at_10pct_mean']:.4f} +/- {sp['recall_at_10pct_std']:.4f}"
        )
    print("Attention summary:", summary["attention_summary"])
