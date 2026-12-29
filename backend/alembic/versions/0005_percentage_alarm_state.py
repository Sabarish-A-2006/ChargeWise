"""Add triggered_state JSON column to scheduled_reminders for percentage alarms

Revision ID: 0005_percentage_alarm_state
Revises: 0004_desktop_alarm_preference
Create Date: 2026-12-29
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_percentage_alarm_state"
down_revision: Union[str, None] = "0004_desktop_alarm_preference"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("scheduled_reminders") as batch:
        batch.add_column(sa.Column("triggered_state", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("scheduled_reminders") as batch:
        batch.drop_column("triggered_state")
