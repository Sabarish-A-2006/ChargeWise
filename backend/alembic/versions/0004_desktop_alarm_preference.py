"""Add desktop_alarm_enabled preference column

Revision ID: 0004_desktop_alarm_preference
Revises: 0003_custom_alarm_ringtone
Create Date: 2026-12-29
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_desktop_alarm_preference"
down_revision: Union[str, None] = "0003_custom_alarm_ringtone"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch:
        batch.add_column(sa.Column("desktop_alarm_enabled", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch:
        batch.drop_column("desktop_alarm_enabled")
