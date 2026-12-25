"""Idempotent database seed script (safe to run multiple times without duplicates)."""

import json
import bcrypt
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import DEMO_USER_EMAIL, DEMO_USER_PASSWORD
from backend.database import Base, SessionLocal, engine
from backend.model_loader import get_model_registry
from backend.models import Borrower, Case, ModelScore, MonthlySnapshot, User
from ml.config import ID_COL, LIMIT_COL, MONTHS_CHRONOLOGICAL, TARGET_COL
from ml.data_audit import load_raw_dataframe
from ml.explanations import compute_change_flags, explain_xgboost_shap
from ml.features import build_sequence_features
from ml.gru_model import scale_and_pad_sequences
from ml.splits import load_splits


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def seed_database(db: Session | None = None) -> dict:
    """Create tables and idempotently seed demo user, val/test borrowers, snapshots, scores, and cases."""
    Base.metadata.create_all(bind=engine)
    own_session = db is None
    if own_session:
        db = SessionLocal()

    try:
        # 1. Seed demo analyst user idempotently
        demo_user = db.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
        if demo_user is None:
            demo_user = User(
                email=DEMO_USER_EMAIL,
                password_hash=hash_password(DEMO_USER_PASSWORD),
            )
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)

        # Check existing borrower IDs to avoid duplicates on re-run
        existing_borrower_ids = set(db.scalars(select(Borrower.id)).all())

        splits = load_splits()
        val_ids = set(splits["val_ids"])
        test_ids = set(splits["test_ids"])
        target_ids = val_ids | test_ids

        if target_ids.issubset(existing_borrower_ids):
            return {
                "status": "already_seeded",
                "borrowers_added": 0,
                "total_borrowers": len(existing_borrower_ids),
            }

        raw_df = load_raw_dataframe()
        sub_df = raw_df[raw_df[ID_COL].isin(target_ids)].reset_index(drop=True)
        # Filter to borrowers not yet in DB
        new_mask = ~sub_df[ID_COL].isin(existing_borrower_ids)
        sub_df = sub_df.loc[new_mask].reset_index(drop=True)

        registry = get_model_registry()
        mom_thresholds = registry.frozen_config["mom_drop_thresholds"]
        version = registry.primary_model_version

        # Build sequence features for June, July, August
        built = {c: build_sequence_features(sub_df, c) for c in ("june", "july", "august")}

        # Compute calibrated scores, attention weights, change flags, and SHAP (test only for SHAP speed)
        is_test_arr = sub_df[ID_COL].isin(test_ids).to_numpy()
        xgb_scores = {}
        gru_scores = {}
        gru_attn = {}
        change_flags_by_cutoff = {}
        xgb_shap_test = {}

        for cutoff in ("june", "july", "august"):
            b = built[cutoff]
            X_flat = b["X_flat"]
            X_pad, M_pad = scale_and_pad_sequences(b["X_seq"], registry.scaler)

            xgb_raw = registry.xgb_models[cutoff].predict_proba(X_flat)[:, 1]
            xgb_scores[cutoff] = registry.calibrators[cutoff]["xgboost"].predict_proba(xgb_raw)

            gru_raw, attn_w = registry.gru_extractor.predict([X_pad, M_pad], batch_size=512, verbose=0)
            gru_scores[cutoff] = registry.calibrators[cutoff]["gru"].predict_proba(gru_raw.ravel())
            gru_attn[cutoff] = attn_w

            change_flags_by_cutoff[cutoff] = compute_change_flags(
                b["min_mom_repay_drop"], mom_thresholds[cutoff]
            )

            # Compute SHAP for test borrowers (and leave None for val to keep seeding fast)
            test_indices = np.where(is_test_arr)[0]
            if len(test_indices) > 0:
                shap_list = explain_xgboost_shap(
                    registry.xgb_models[cutoff],
                    X_flat[test_indices],
                    b["flat_feature_names"],
                    top_k=3,
                )
                xgb_shap_test[cutoff] = {int(idx): shap_list[pos] for pos, idx in enumerate(test_indices)}
            else:
                xgb_shap_test[cutoff] = {}

        # Insert borrowers, monthly snapshots (April..Sept), model_scores, and default cases
        aug_seq = built["august"]["X_seq"]  # shape (N, 5, 6) for April..August ratios

        borrower_objs = []
        snapshot_objs = []
        score_objs = []
        case_objs = []

        for i in range(len(sub_df)):
            row = sub_df.iloc[i]
            bid = int(row[ID_COL])
            split_name = "test" if bid in test_ids else "val"

            borrower_objs.append(
                Borrower(
                    id=bid,
                    split=split_name,
                    limit_bal_ntd=float(row[LIMIT_COL]),
                    default_label=int(row[TARGET_COL]),
                    not_yet_late_june=bool(built["june"]["not_yet_late"][i]),
                    not_yet_late_july=bool(built["july"]["not_yet_late"][i]),
                    not_yet_late_august=bool(built["august"]["not_yet_late"][i]),
                )
            )

            for m_idx, m in enumerate(MONTHS_CHRONOLOGICAL):
                has_ratios = m_idx < 5  # April..August have model ratios; Sept is display-only
                snapshot_objs.append(
                    MonthlySnapshot(
                        borrower_id=bid,
                        month_index=m_idx,
                        month_name=m["month"],
                        pay_status=int(row[m["pay"]]),
                        bill_amt_ntd=float(row[m["bill"]]),
                        pay_amt_ntd=float(row[m["pay_amt"]]),
                        utilization_ratio=float(aug_seq[i, m_idx, 0]) if has_ratios else None,
                        pay_to_bill_ratio=float(aug_seq[i, m_idx, 1]) if has_ratios else None,
                        no_previous_bill=bool(aug_seq[i, m_idx, 2] >= 0.5) if has_ratios else None,
                        bill_change_pct=float(aug_seq[i, m_idx, 3]) if has_ratios else None,
                        pay_to_limit_ratio=float(aug_seq[i, m_idx, 4]) if has_ratios else None,
                    )
                )

            for cutoff in ("june", "july", "august"):
                cf = bool(change_flags_by_cutoff[cutoff][i])
                shap_factors = xgb_shap_test[cutoff].get(i)
                score_objs.append(
                    ModelScore(
                        borrower_id=bid,
                        model_name="xgboost",
                        model_version=version,
                        cutoff_month=cutoff,
                        score=float(xgb_scores[cutoff][i]),
                        change_flag=cf,
                        attention_weights_json=None,
                        shap_factors_json=json.dumps(shap_factors) if shap_factors is not None else None,
                    )
                )
                score_objs.append(
                    ModelScore(
                        borrower_id=bid,
                        model_name="gru",
                        model_version=version,
                        cutoff_month=cutoff,
                        score=float(gru_scores[cutoff][i]),
                        change_flag=cf,
                        attention_weights_json=json.dumps([round(float(x), 6) for x in gru_attn[cutoff][i]]),
                        shap_factors_json=None,
                    )
                )

            if split_name == "test":
                case_objs.append(
                    Case(
                        borrower_id=bid,
                        status="open",
                        note="",
                        analyst_id=None,
                    )
                )

        db.bulk_save_objects(borrower_objs)
        db.bulk_save_objects(snapshot_objs)
        db.bulk_save_objects(score_objs)
        db.bulk_save_objects(case_objs)
        db.commit()

        return {
            "status": "seeded",
            "borrowers_added": len(borrower_objs),
            "total_borrowers": len(existing_borrower_ids) + len(borrower_objs),
        }
    finally:
        if own_session:
            db.close()


if __name__ == "__main__":
    res = seed_database()
    print("Seed result:", res)
