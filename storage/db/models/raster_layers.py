"""Environmental raster layer catalog and PostGIS raster storage."""

from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry, Raster
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.base import Base


class EnvironmentalRasterLayer(Base):
    """Catalog entry for a composited environmental indicator raster."""

    __tablename__ = "environmental_raster_layers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    indicator: Mapped[str] = mapped_column(String(32), index=True)
    pilot_region: Mapped[str] = mapped_column(String(64), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    composite_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    composite_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    storage_key: Mapped[str] = mapped_column(String(1024))
    public_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    crs: Mapped[str] = mapped_column(String(64))
    bbox: Mapped[Any] = mapped_column(Geometry(geometry_type="POLYGON", srid=4326))
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    source_job_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )

    tiles: Mapped[list["EnvironmentalRasterTile"]] = relationship(
        back_populates="layer",
        cascade="all, delete-orphan",
    )


class EnvironmentalRasterTile(Base):
    """PostGIS raster tile linked to a catalog layer."""

    __tablename__ = "environmental_raster_tiles"

    rid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    layer_id: Mapped[int] = mapped_column(
        ForeignKey("environmental_raster_layers.id", ondelete="CASCADE"),
        index=True,
    )
    rast: Mapped[Any] = mapped_column(Raster)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    layer: Mapped[EnvironmentalRasterLayer] = relationship(back_populates="tiles")
