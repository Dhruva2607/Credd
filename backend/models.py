"""SQLAlchemy ORM models for users, borrowers, monthly_snapshots, model_scores, and cases."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Borrower(Base):
    __tablename__ = "borrowers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # UCI borrower ID or manual ID
    split: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # val | test
    limit_bal_ntd: Mapped[float] = mapped_column(Float, nullable=False)
    default_label: Mapped[int] = mapped_column(Integer, nullable=False)
    is_watched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="uci")
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="TWD")
    not_yet_late_june: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    not_yet_late_july: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    not_yet_late_august: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    snapshots: Mapped[list["MonthlySnapshot"]] = relationship(
        back_populates="borrower", cascade="all, delete-orphan"
    )
    scores: Mapped[list["ModelScore"]] = relationship(
        back_populates="borrower", cascade="all, delete-orphan"
    )
    case: Mapped["Case | None"] = relationship(
        back_populates="borrower", uselist=False, cascade="all, delete-orphan"
    )


class MonthlySnapshot(Base):
    __tablename__ = "monthly_snapshots"
    __table_args__ = (UniqueConstraint("borrower_id", "month_name", name="uq_snapshot_borrower_month"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    borrower_id: Mapped[int] = mapped_column(ForeignKey("borrowers.id"), nullable=False, index=True)
    month_index: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=april .. 5=september
    month_name: Mapped[str] = mapped_column(String(16), nullable=False)
    pay_status: Mapped[int] = mapped_column(Integer, nullable=False)
    bill_amt_ntd: Mapped[float] = mapped_column(Float, nullable=False)
    pay_amt_ntd: Mapped[float] = mapped_column(Float, nullable=False)
    utilization_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    pay_to_bill_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    no_previous_bill: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    bill_change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    pay_to_limit_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)

    borrower: Mapped["Borrower"] = relationship(back_populates="snapshots")


class ModelScore(Base):
    __tablename__ = "model_scores"
    __table_args__ = (
        UniqueConstraint(
            "borrower_id", "model_name", "model_version", "cutoff_month",
            name="uq_score_borrower_model_cutoff",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    borrower_id: Mapped[int] = mapped_column(ForeignKey("borrowers.id"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    cutoff_month: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    change_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    attention_weights_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    shap_factors_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    borrower: Mapped["Borrower"] = relationship(back_populates="scores")


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    borrower_id: Mapped[int] = mapped_column(
        ForeignKey("borrowers.id"), unique=True, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    analyst_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    borrower: Mapped["Borrower"] = relationship(back_populates="case")
