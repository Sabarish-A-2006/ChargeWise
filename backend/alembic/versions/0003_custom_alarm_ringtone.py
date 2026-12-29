"""Add custom alarm ringtone metadata columns to user_preferences

Revision ID: 0003_custom_alarm_ringtone
Revises: 0002_real_hardware_metrics
Create Date: 2026-12-29
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_custom_alarm_ringtone"
down_revision: Union[str, None] = "0002_real_hardware_metrics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch:
        batch.add_column(sa.Column("custom_alarm_filename", sa.String(255), nullable=True))
        batch.add_column(sa.Column("custom_alarm_storage_key", sa.String(255), nullable=True))
        batch.add_column(sa.Column("custom_alarm_mime", sa.String(64), nullable=True))
        batch.add_column(sa.Column("custom_alarm_size_bytes", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch:
        batch.drop_column("custom_alarm_size_bytes")
        batch.drop_column("custom_alarm_mime")
        batch.drop_column("custom_alarm_storage_key")
        batch.drop_column("custom_alarm_filename")
