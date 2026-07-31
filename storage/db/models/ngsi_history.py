from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class NgsiObservationHistory(Base):
    """Time-series store for NGSI-LD observation payloads (Timescale hypertable)."""

    __tablename__ = "ngsi_observation_history"
    __table_args__ = (
        UniqueConstraint(
            "entity_id",
            "observed_at",
            name="uq_ngsi_observation_history_entity_observed",
        ),
    )

    # Timescale hypertables require the partition column in the primary key.
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        primary_key=True,
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_id: Mapped[str] = mapped_column(String(512), index=True)
    entity_type: Mapped[str] = mapped_column(String(128), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(String(64), default="notification")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
