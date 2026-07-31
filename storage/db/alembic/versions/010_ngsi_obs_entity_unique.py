"""Purge duplicate ngsi_observation_history rows; unique (entity_id, observed_at)."""

from typing import Sequence, Union

from alembic import op

# alembic_version.version_num is VARCHAR(32) — keep revision ids <= 32 chars.
revision: str = "010_ngsi_obs_entity_unique"
down_revision: Union[str, None] = "009_federation_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Keep the earliest row per (entity_id, observed_at); drop the rest.
    op.execute(
        """
        DELETE FROM ngsi_observation_history AS dup
        USING ngsi_observation_history AS keep
        WHERE dup.entity_id = keep.entity_id
          AND dup.observed_at = keep.observed_at
          AND dup.id > keep.id
        """,
    )
    # Timescale requires unique indexes to include the partition column (observed_at).
    op.create_index(
        "uq_ngsi_observation_history_entity_observed",
        "ngsi_observation_history",
        ["entity_id", "observed_at"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_ngsi_observation_history_entity_observed",
        table_name="ngsi_observation_history",
    )
