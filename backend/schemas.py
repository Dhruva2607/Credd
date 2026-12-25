"""Pydantic request and response schemas for CreditPulse API."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class AuthRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    id: int
    email: EmailStr


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class WatchlistItem(BaseModel):
    borrower_id: int
    limit_bal_ntd: float
    currency: str = "TWD"
    is_watched: bool = False
    source: str = "uci"
    model_name: str
    model_version: str
    cutoff_month: str
    score: float
    not_yet_late: bool
    change_flag: bool
    case_status: str


class WatchlistResponse(BaseModel):
    items: list[WatchlistItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class SnapshotOut(BaseModel):
    month_index: int
    month_name: str
    pay_status: int
    bill_amt_ntd: float
    pay_amt_ntd: float
    utilization_ratio: float | None
    pay_to_bill_ratio: float | None
    no_previous_bill: bool | None
    bill_change_pct: float | None
    pay_to_limit_ratio: float | None


class ScoreDetailOut(BaseModel):
    model_name: str
    model_version: str
    cutoff_month: str
    score: float
    change_flag: bool
    attention_weights: list[float] | None = None
    attention_label: str | None = None
    shap_factors: list[dict] | None = None
    shap_label: str | None = None


class CaseOut(BaseModel):
    status: Literal["open", "contacted", "closed"]
    note: str
    analyst_id: int | None
    updated_at: datetime


class CaseUpdateRequest(BaseModel):
    status: Literal["open", "contacted", "closed"]
    note: str = Field(default="", max_length=2000)


class BorrowerDetailResponse(BaseModel):
    borrower_id: int
    limit_bal_ntd: float
    currency: str = "TWD"
    is_watched: bool = False
    source: str = "uci"
    primary_model: str
    primary_model_version: str
    not_yet_late_june: bool
    not_yet_late_july: bool
    not_yet_late_august: bool
    snapshots: list[SnapshotOut]
    scores: list[ScoreDetailOut]
    case: CaseOut


class ManualMonthInput(BaseModel):
    bill_amt: float
    pay_amt: float = Field(ge=0.0)
    pay_status: int = Field(ge=-2, le=8)


class CreateBorrowerRequest(BaseModel):
    currency: Literal["TWD", "USD", "INR", "EUR", "GBP"] = "TWD"
    limit_bal: float = Field(gt=0.0)
    months: list[ManualMonthInput] = Field(min_length=4, max_length=4)


class WatchToggleRequest(BaseModel):
    is_watched: bool | None = None


class WatchToggleResponse(BaseModel):
    borrower_id: int
    is_watched: bool


class ThresholdCurvePoint(BaseModel):
    threshold: float
    recall: float
    precision: float


class ThresholdSimulatorResponse(BaseModel):
    split: str = "val"
    cutoff_month: str
    model_name: str
    model_version: str
    threshold: float
    outreach_cost_ntd: float
    total_val_borrowers: int
    flagged_count: int
    defaulters_caught: int
    good_borrowers_flagged: int
    missed_defaulters: int
    precision: float
    recall: float
    total_outreach_cost_ntd: float
    curve: list[ThresholdCurvePoint] = []
    note: str = "Uses validation data also used for calibration; numbers may be slightly optimistic."


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class ChatResponse(BaseModel):
    borrower_id: int
    reply: str
