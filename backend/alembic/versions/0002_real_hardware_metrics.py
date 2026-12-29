"""Add real hardware battery metrics columns

Revision ID: 0002_real_hardware_metrics
Revises: 0001_initial_schema
Create Date: 2026-12-29
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_real_hardware_metrics"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("devices") as batch:
        batch.add_column(sa.Column("is_local_host", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("last_fully_charged", sa.Boolean(), nullable=True))
        batch.add_column(sa.Column("battery_chip", sa.String(64), nullable=True))
        batch.add_column(sa.Column("battery_condition", sa.String(32), nullable=True))
        batch.add_column(sa.Column("design_capacity_mah", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("full_charge_capacity_mah", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("nominal_charge_capacity_mah", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("current_capacity_mah", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("last_voltage_mv", sa.Float(), nullable=True))
        batch.add_column(sa.Column("last_amperage_ma", sa.Float(), nullable=True))
        batch.add_column(sa.Column("last_power_watts", sa.Float(), nullable=True))
        batch.add_column(sa.Column("last_time_remaining_minutes", sa.Integer(), nullable=True))

    with op.batch_alter_table("battery_readings") as batch:
        batch.add_column(sa.Column("power_watts", sa.Float(), nullable=True))
        batch.add_column(sa.Column("time_remaining_minutes", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("battery_readings") as batch:
        batch.drop_column("time_remaining_minutes")
        batch.drop_column("power_watts")

    with op.batch_alter_table("devices") as batch:
        batch.drop_column("last_time_remaining_minutes")
        batch.drop_column("last_power_watts")
        batch.drop_column("last_amperage_ma")
        batch.drop_column("last_voltage_mv")
        batch.drop_column("current_capacity_mah")
        batch.drop_column("nominal_charge_capacity_mah")
        batch.drop_column("full_charge_capacity_mah")
        batch.drop_column("design_capacity_mah")
        batch.drop_column("battery_condition")
        batch.drop_column("battery_chip")
        batch.drop_column("last_fully_charged")
        batch.drop_column("is_local_host")
