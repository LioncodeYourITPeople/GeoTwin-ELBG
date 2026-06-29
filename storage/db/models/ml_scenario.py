"""ML scenario run history."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class MlScenarioRun(Base):
    """Track what-if scenario simulation executions."""

    __tablename__ = "ml_scenario_runs"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scenario_name: Mapped[str] = mapped_column(String(255), index=True)
    scenario_definition: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    impacts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    baseline_metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    scenario_metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    model_versions: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    errors: Mapped[list[str]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
