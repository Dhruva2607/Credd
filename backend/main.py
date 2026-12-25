"""FastAPI application for CreditPulse."""

from contextlib import asynccontextmanager
import json
import math
from typing import Literal
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend import config as cfg
from backend.auth import (
    check_login_rate_limit,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.copilot import check_chat_rate_limit, generate_copilot_reply
from backend.database import Base, engine, ensure_borrower_columns, get_db
from backend.model_loader import build_sequence_features, get_model_registry
from backend.models import Borrower, Case, ModelScore, MonthlySnapshot, User
from backend.schemas import (
    AuthRequest,
    BorrowerDetailResponse,
    CaseOut,
    CaseUpdateRequest,
    ChatRequest,
    ChatResponse,
    CreateBorrowerRequest,
    ScoreDetailOut,
    SnapshotOut,
    ThresholdCurvePoint,
    ThresholdSimulatorResponse,
    TokenResponse,
    UserOut,
    WatchlistItem,
    WatchlistResponse,
    WatchToggleRequest,
    WatchToggleResponse,
)
from ml.config import MONTHS_CHRONOLOGICAL
from ml.explanations import compute_change_flags, explain_xgboost_shap
from ml.gru_model import scale_and_pad_sequences


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_borrower_columns()
    get_model_registry()
    yield


app = FastAPI(title="CreditPulse API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: AuthRequest, db: Session = Depends(get_db)):
    if not cfg.ALLOW_SIGNUP:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sign-up is disabled on this environment.",
        )
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return TokenResponse(access_token=token, user=UserOut(id=user.id, email=user.email))


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: AuthRequest, request: Request, db: Session = Depends(get_db)):
    check_login_rate_limit(request, payload.email)
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user.id, user.email)
    return TokenResponse(access_token=token, user=UserOut(id=user.id, email=user.email))


def _query_borrowers_list(
    db: Session,
    cutoff: Literal["june", "july", "august"],
    search: str | None,
    case_status: Literal["open", "contacted", "closed"] | None,
    not_yet_late: bool | None,
    change_flag: bool | None,
    min_score: float | None,
    watched_only: bool,
    sort_by: Literal["score", "borrower_id", "limit_bal_ntd"],
    sort_dir: Literal["asc", "desc"],
    page: int,
    page_size: int,
) -> WatchlistResponse:
    registry = get_model_registry()
    primary_model = registry.primary_model
    primary_version = registry.primary_model_version

    nyl_col = {
        "june": Borrower.not_yet_late_june,
        "july": Borrower.not_yet_late_july,
        "august": Borrower.not_yet_late_august,
    }[cutoff]

    # Manual 4-month accounts have june & july scores; when august is selected, show their july score.
    score_cutoff_cond = (
        or_(
            ModelScore.cutoff_month == "august",
            (Borrower.source == "manual") & (ModelScore.cutoff_month == "july"),
        )
        if cutoff == "august"
        else (ModelScore.cutoff_month == cutoff)
    )

    stmt = (
        select(Borrower, ModelScore, Case)
        .join(
            ModelScore,
            (ModelScore.borrower_id == Borrower.id)
            & (ModelScore.model_name == primary_model)
            & (ModelScore.model_version == primary_version)
            & score_cutoff_cond,
        )
        .outerjoin(Case, Case.borrower_id == Borrower.id)
        .where(Borrower.split == "test")
    )

    if watched_only:
        stmt = stmt.where(Borrower.is_watched.is_(True))

    if search:
        search_clean = search.strip()
        if search_clean.isdigit():
            stmt = stmt.where(Borrower.id == int(search_clean))
        else:
            stmt = stmt.where(Borrower.id == -1)

    if case_status is not None:
        if case_status == "open":
            stmt = stmt.where((Case.status == "open") | (Case.status.is_(None)))
        else:
            stmt = stmt.where(Case.status == case_status)

    if not_yet_late is not None:
        stmt = stmt.where(nyl_col == not_yet_late)

    if change_flag is not None:
        stmt = stmt.where(ModelScore.change_flag == change_flag)

    if min_score is not None:
        stmt = stmt.where(ModelScore.score >= min_score)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = max(1, math.ceil(total / page_size))

    sort_col = {
        "score": ModelScore.score,
        "borrower_id": Borrower.id,
        "limit_bal_ntd": Borrower.limit_bal_ntd,
    }[sort_by]
    order_expr = sort_col.asc() if sort_dir == "asc" else sort_col.desc()
    stmt = stmt.order_by(order_expr, Borrower.id.asc()).offset((page - 1) * page_size).limit(page_size)

    rows = db.execute(stmt).all()
    items = []
    for borrower, mscore, case in rows:
        nyl_val = getattr(borrower, f"not_yet_late_{cutoff}")
        items.append(
            WatchlistItem(
                borrower_id=borrower.id,
                limit_bal_ntd=borrower.limit_bal_ntd,
                currency=borrower.currency,
                is_watched=borrower.is_watched,
                source=borrower.source,
                model_name=mscore.model_name,
                model_version=mscore.model_version,
                cutoff_month=mscore.cutoff_month,
                score=round(mscore.score, 6),
                not_yet_late=nyl_val,
                change_flag=mscore.change_flag,
                case_status=case.status if case else "open",
            )
        )

    return WatchlistResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/watchlist", response_model=WatchlistResponse)
def get_watchlist(
    cutoff: Literal["june", "july", "august"] = Query(default="august"),
    search: str | None = Query(default=None, description="Search by borrower ID"),
    case_status: Literal["open", "contacted", "closed"] | None = Query(default=None),
    not_yet_late: bool | None = Query(default=None),
    change_flag: bool | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0.0, le=1.0),
    watched_only: bool = Query(default=False),
    sort_by: Literal["score", "borrower_id", "limit_bal_ntd"] = Query(default="score"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _query_borrowers_list(
        db=db,
        cutoff=cutoff,
        search=search,
        case_status=case_status,
        not_yet_late=not_yet_late,
        change_flag=change_flag,
        min_score=min_score,
        watched_only=watched_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@app.get("/api/borrowers", response_model=WatchlistResponse)
def list_borrowers(
    cutoff: Literal["june", "july", "august"] = Query(default="august"),
    search: str | None = Query(default=None, description="Search by borrower ID"),
    case_status: Literal["open", "contacted", "closed"] | None = Query(default=None),
    not_yet_late: bool | None = Query(default=None),
    change_flag: bool | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0.0, le=1.0),
    watched_only: bool = Query(default=False),
    sort_by: Literal["score", "borrower_id", "limit_bal_ntd"] = Query(default="score"),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _query_borrowers_list(
        db=db,
        cutoff=cutoff,
        search=search,
        case_status=case_status,
        not_yet_late=not_yet_late,
        change_flag=change_flag,
        min_score=min_score,
        watched_only=watched_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@app.post("/api/borrowers", response_model=BorrowerDetailResponse, status_code=status.HTTP_201_CREATED)
def create_manual_borrower(
    payload: CreateBorrowerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    registry = get_model_registry()
    mom_thresholds = registry.frozen_config["mom_drop_thresholds"]
    version = registry.primary_model_version

    # Map the 4 input months to April..July (july cutoff)
    max_id = db.scalar(select(func.max(Borrower.id))) or 30000
    new_id = max(30001, int(max_id) + 1)

    row_dict = {
        "ID": new_id,
        "LIMIT_BAL": float(payload.limit_bal),
        "PAY_6": int(payload.months[0].pay_status),
        "BILL_AMT6": float(payload.months[0].bill_amt),
        "PAY_AMT6": float(payload.months[0].pay_amt),
        "PAY_5": int(payload.months[1].pay_status),
        "BILL_AMT5": float(payload.months[1].bill_amt),
        "PAY_AMT5": float(payload.months[1].pay_amt),
        "PAY_4": int(payload.months[2].pay_status),
        "BILL_AMT4": float(payload.months[2].bill_amt),
        "PAY_AMT4": float(payload.months[2].pay_amt),
        "PAY_3": int(payload.months[3].pay_status),
        "BILL_AMT3": float(payload.months[3].bill_amt),
        "PAY_AMT3": float(payload.months[3].pay_amt),
    }
    raw_df = pd.DataFrame([row_dict])

    built_june = build_sequence_features(raw_df, "june")
    built_july = build_sequence_features(raw_df, "july")

    borrower = Borrower(
        id=new_id,
        split="test",
        limit_bal_ntd=float(payload.limit_bal),
        default_label=0,
        is_watched=True,
        source="manual",
        currency=payload.currency,
        not_yet_late_june=bool(built_june["not_yet_late"][0]),
        not_yet_late_july=bool(built_july["not_yet_late"][0]),
        not_yet_late_august=bool(built_july["not_yet_late"][0]),
    )
    db.add(borrower)

    july_seq = built_july["X_seq"]
    for m_idx in range(4):
        m = MONTHS_CHRONOLOGICAL[m_idx]
        db.add(
            MonthlySnapshot(
                borrower_id=new_id,
                month_index=m_idx,
                month_name=m["month"],
                pay_status=int(payload.months[m_idx].pay_status),
                bill_amt_ntd=float(payload.months[m_idx].bill_amt),
                pay_amt_ntd=float(payload.months[m_idx].pay_amt),
                utilization_ratio=float(july_seq[0, m_idx, 0]),
                pay_to_bill_ratio=float(july_seq[0, m_idx, 1]),
                no_previous_bill=bool(july_seq[0, m_idx, 2] >= 0.5),
                bill_change_pct=float(july_seq[0, m_idx, 3]),
                pay_to_limit_ratio=float(july_seq[0, m_idx, 4]),
            )
        )

    for cutoff, b in (("june", built_june), ("july", built_july)):
        X_flat = b["X_flat"]
        X_pad, M_pad = scale_and_pad_sequences(b["X_seq"], registry.scaler)

        xgb_raw = registry.xgb_models[cutoff].predict_proba(X_flat)[:, 1]
        xgb_score = float(registry.calibrators[cutoff]["xgboost"].predict_proba(xgb_raw)[0])
        shap_factors = explain_xgboost_shap(
            registry.xgb_models[cutoff], X_flat, b["flat_feature_names"], top_k=3
        )[0]

        gru_raw, attn_w = registry.gru_extractor.predict([X_pad, M_pad], verbose=0)
        gru_score = float(registry.calibrators[cutoff]["gru"].predict_proba(gru_raw.ravel())[0])

        cf = bool(compute_change_flags(b["min_mom_repay_drop"], mom_thresholds[cutoff])[0])

        db.add(
            ModelScore(
                borrower_id=new_id,
                model_name="xgboost",
                model_version=version,
                cutoff_month=cutoff,
                score=xgb_score,
                change_flag=cf,
                attention_weights_json=None,
                shap_factors_json=json.dumps(shap_factors),
            )
        )
        db.add(
            ModelScore(
                borrower_id=new_id,
                model_name="gru",
                model_version=version,
                cutoff_month=cutoff,
                score=gru_score,
                change_flag=cf,
                attention_weights_json=json.dumps([round(float(x), 6) for x in attn_w[0]]),
                shap_factors_json=None,
            )
        )

    db.add(Case(borrower_id=new_id, status="open", note="", analyst_id=current_user.id))
    db.commit()

    return get_borrower_detail(borrower_id=new_id, current_user=current_user, db=db)


@app.patch("/api/borrowers/{borrower_id}/watch", response_model=WatchToggleResponse)
def toggle_watch_borrower(
    borrower_id: int,
    payload: WatchToggleRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    borrower = db.scalar(
        select(Borrower).where(Borrower.id == borrower_id, Borrower.split == "test")
    )
    if borrower is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower not found")

    if payload is not None and payload.is_watched is not None:
        borrower.is_watched = payload.is_watched
    else:
        borrower.is_watched = not borrower.is_watched

    db.commit()
    db.refresh(borrower)
    return WatchToggleResponse(borrower_id=borrower.id, is_watched=borrower.is_watched)


@app.get("/api/borrowers/{borrower_id}", response_model=BorrowerDetailResponse)
def get_borrower_detail(
    borrower_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    borrower = db.scalar(
        select(Borrower).where(Borrower.id == borrower_id, Borrower.split == "test")
    )
    if borrower is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower not found")

    snapshots = db.scalars(
        select(MonthlySnapshot)
        .where(MonthlySnapshot.borrower_id == borrower_id)
        .order_by(MonthlySnapshot.month_index.asc())
    ).all()

    scores = db.scalars(
        select(ModelScore)
        .where(ModelScore.borrower_id == borrower_id)
        .order_by(ModelScore.cutoff_month.asc(), ModelScore.model_name.asc())
    ).all()

    case = db.scalar(select(Case).where(Case.borrower_id == borrower_id))
    registry = get_model_registry()

    score_outs = []
    for s in scores:
        attn = json.loads(s.attention_weights_json) if s.attention_weights_json else None
        shap_f = json.loads(s.shap_factors_json) if s.shap_factors_json else None
        score_outs.append(
            ScoreDetailOut(
                model_name=s.model_name,
                model_version=s.model_version,
                cutoff_month=s.cutoff_month,
                score=round(s.score, 6),
                change_flag=s.change_flag,
                attention_weights=attn,
                attention_label="model attention" if attn is not None else None,
                shap_factors=shap_f,
                shap_label="model factors" if shap_f is not None else None,
            )
        )

    case_out = (
        CaseOut(
            status=case.status,
            note=case.note,
            analyst_id=case.analyst_id,
            updated_at=case.updated_at,
        )
        if case
        else CaseOut(status="open", note="", analyst_id=None, updated_at=borrower.snapshots[0].borrower.case.updated_at if False else __import__("datetime").datetime.now(__import__("datetime").timezone.utc))
    )

    return BorrowerDetailResponse(
        borrower_id=borrower.id,
        limit_bal_ntd=borrower.limit_bal_ntd,
        currency=borrower.currency,
        is_watched=borrower.is_watched,
        source=borrower.source,
        primary_model=registry.primary_model,
        primary_model_version=registry.primary_model_version,
        not_yet_late_june=borrower.not_yet_late_june,
        not_yet_late_july=borrower.not_yet_late_july,
        not_yet_late_august=borrower.not_yet_late_august,
        snapshots=[
            SnapshotOut(
                month_index=sn.month_index,
                month_name=sn.month_name,
                pay_status=sn.pay_status,
                bill_amt_ntd=sn.bill_amt_ntd,
                pay_amt_ntd=sn.pay_amt_ntd,
                utilization_ratio=sn.utilization_ratio,
                pay_to_bill_ratio=sn.pay_to_bill_ratio,
                no_previous_bill=sn.no_previous_bill,
                bill_change_pct=sn.bill_change_pct,
                pay_to_limit_ratio=sn.pay_to_limit_ratio,
            )
            for sn in snapshots
        ],
        scores=score_outs,
        case=case_out,
    )


@app.patch("/api/borrowers/{borrower_id}/case", response_model=CaseOut)
def update_borrower_case(
    borrower_id: int,
    payload: CaseUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    borrower = db.scalar(
        select(Borrower).where(Borrower.id == borrower_id, Borrower.split == "test")
    )
    if borrower is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower not found")

    case = db.scalar(select(Case).where(Case.borrower_id == borrower_id))
    if case is None:
        case = Case(
            borrower_id=borrower_id,
            status=payload.status,
            note=payload.note,
            analyst_id=current_user.id,
        )
        db.add(case)
    else:
        case.status = payload.status
        case.note = payload.note
        case.analyst_id = current_user.id

    db.commit()
    db.refresh(case)
    return CaseOut(
        status=case.status,
        note=case.note,
        analyst_id=case.analyst_id,
        updated_at=case.updated_at,
    )


@app.get("/api/metrics/threshold", response_model=ThresholdSimulatorResponse)
def simulate_threshold(
    threshold: float = Query(default=0.35, gt=0.0, lt=1.0),
    cutoff: Literal["june", "july", "august"] = Query(default="august"),
    outreach_cost_ntd: float = Query(default=500.0, ge=0.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    registry = get_model_registry()
    primary_model = registry.primary_model
    primary_version = registry.primary_model_version

    rows = db.execute(
        select(Borrower.default_label, ModelScore.score)
        .join(
            ModelScore,
            (ModelScore.borrower_id == Borrower.id)
            & (ModelScore.model_name == primary_model)
            & (ModelScore.model_version == primary_version)
            & (ModelScore.cutoff_month == cutoff),
        )
        .where(Borrower.split == "val")
    ).all()

    total_val = len(rows)
    tp = sum(1 for y, s in rows if s >= threshold and y == 1)
    fp = sum(1 for y, s in rows if s >= threshold and y == 0)
    fn = sum(1 for y, s in rows if s < threshold and y == 1)
    flagged = tp + fp
    precision = (tp / flagged) if flagged > 0 else 0.0
    recall = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0

    curve = []
    for t_pct in range(10, 91, 10):
        t_val = t_pct / 100.0
        c_tp = sum(1 for y, s in rows if s >= t_val and y == 1)
        c_fp = sum(1 for y, s in rows if s >= t_val and y == 0)
        c_fn = sum(1 for y, s in rows if s < t_val and y == 1)
        c_flag = c_tp + c_fp
        curve.append(
            ThresholdCurvePoint(
                threshold=t_val,
                recall=round((c_tp / (c_tp + c_fn)) if (c_tp + c_fn) > 0 else 0.0, 4),
                precision=round((c_tp / c_flag) if c_flag > 0 else 0.0, 4),
            )
        )

    return ThresholdSimulatorResponse(
        cutoff_month=cutoff,
        model_name=primary_model,
        model_version=primary_version,
        threshold=round(threshold, 4),
        outreach_cost_ntd=outreach_cost_ntd,
        total_val_borrowers=total_val,
        flagged_count=flagged,
        defaulters_caught=tp,
        good_borrowers_flagged=fp,
        missed_defaulters=fn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        total_outreach_cost_ntd=round(flagged * outreach_cost_ntd, 2),
        curve=curve,
    )


@app.get("/api/metrics/models")
def get_model_comparison(current_user: User = Depends(get_current_user)):
    registry = get_model_registry()
    return registry.test_comparison


@app.post("/api/borrowers/{borrower_id}/chat", response_model=ChatResponse)
def chat_with_copilot(
    borrower_id: int,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_chat_rate_limit(current_user.id)
    detail = get_borrower_detail(borrower_id=borrower_id, current_user=current_user, db=db)
    reply = generate_copilot_reply(payload.message, detail.model_dump())
    return ChatResponse(borrower_id=borrower_id, reply=reply)
