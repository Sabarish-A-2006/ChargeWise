"""Initial ChargeWise AI schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-29
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "user_preferences",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("theme", sa.String(16), nullable=False, server_default="dark"),
        sa.Column("default_target_percentage", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("almost_complete_threshold", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("reminder_interval_minutes", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("alert_completion", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alert_almost_complete", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alert_disconnected", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alert_connection_lost", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alert_unusual_behavior", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alert_scheduled_reminder", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("browser_push_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("email_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("telegram_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("telegram_chat_id", sa.String(64), nullable=True),
        sa.Column("alarm_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("alarm_sound", sa.String(32), nullable=False, server_default="pulse_chime"),
        sa.Column("alarm_volume", sa.Float(), nullable=False, server_default="0.75"),
        sa.Column("alarm_lead_minutes", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("data_retention_days", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("share_anonymous_stats", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)

    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False, unique=True),
        sa.Column("p256dh", sa.String(255), nullable=False),
        sa.Column("auth", sa.String(255), nullable=False),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_push_sub_user_active", "push_subscriptions", ["user_id", "is_active"])

    op.create_table(
        "devices",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("device_type", sa.String(32), nullable=False, server_default="laptop"),
        sa.Column("os_platform", sa.String(64), nullable=True),
        sa.Column("model_name", sa.String(120), nullable=True),
        sa.Column("battery_capacity_wh", sa.Float(), nullable=True),
        sa.Column("target_percentage", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("monitoring_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("allow_temperature", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("allow_health_metrics", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("polling_interval_seconds", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("last_battery_percentage", sa.Float(), nullable=True),
        sa.Column("last_is_charging", sa.Boolean(), nullable=True),
        sa.Column("last_power_plugged", sa.Boolean(), nullable=True),
        sa.Column("last_temperature_c", sa.Float(), nullable=True),
        sa.Column("last_battery_health_pct", sa.Float(), nullable=True),
        sa.Column("last_cycle_count", sa.Integer(), nullable=True),
        sa.Column("last_charging_rate_pct_per_min", sa.Float(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_data_source", sa.String(24), nullable=True),
        sa.Column("connection_lost_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("agent_version", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_devices_user_id", "devices", ["user_id"])
    op.create_index("ix_devices_user_type", "devices", ["user_id", "device_type"])

    op.create_table(
        "device_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False),
        sa.Column("label", sa.String(64), nullable=False, server_default="Primary Agent Key"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_device_credentials_device_id", "device_credentials", ["device_id"])
    op.create_index("ix_device_credentials_key_hash", "device_credentials", ["key_hash"], unique=True)
    op.create_index("ix_device_creds_prefix_active", "device_credentials", ["key_prefix", "is_active"])

    op.create_table(
        "pairing_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("suggested_name", sa.String(100), nullable=True),
        sa.Column("suggested_type", sa.String(32), nullable=False, server_default="laptop"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_device_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pairing_tokens_user_id", "pairing_tokens", ["user_id"])
    op.create_index("ix_pairing_tokens_token_hash", "pairing_tokens", ["token_hash"], unique=True)

    op.create_table(
        "charging_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reached_target_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("start_percentage", sa.Float(), nullable=False),
        sa.Column("end_percentage", sa.Float(), nullable=True),
        sa.Column("target_percentage", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("duration_minutes", sa.Float(), nullable=True),
        sa.Column("plugged_after_target_minutes", sa.Float(), nullable=False, server_default="0"),
        sa.Column("avg_charging_rate_pct_per_min", sa.Float(), nullable=True),
        sa.Column("peak_temperature_c", sa.Float(), nullable=True),
        sa.Column("is_overnight", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("readings_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("almost_complete_notified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completion_notified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("anomaly_notified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_charging_sessions_device_started", "charging_sessions", ["device_id", "started_at"])
    op.create_index("ix_charging_sessions_status", "charging_sessions", ["status"])

    op.create_table(
        "battery_readings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("charging_sessions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("battery_percentage", sa.Float(), nullable=False),
        sa.Column("is_charging", sa.Boolean(), nullable=False),
        sa.Column("power_plugged", sa.Boolean(), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=True),
        sa.Column("battery_health_pct", sa.Float(), nullable=True),
        sa.Column("cycle_count", sa.Integer(), nullable=True),
        sa.Column("charging_rate_pct_per_min", sa.Float(), nullable=True),
        sa.Column("voltage_mv", sa.Float(), nullable=True),
        sa.Column("amperage_ma", sa.Float(), nullable=True),
        sa.Column("data_source", sa.String(24), nullable=False, server_default="live"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_battery_readings_device_time", "battery_readings", ["device_id", "recorded_at"])
    op.create_index("ix_battery_readings_session", "battery_readings", ["session_id"])

    op.create_table(
        "predictions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("charging_sessions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("current_percentage", sa.Float(), nullable=False),
        sa.Column("target_percentage", sa.Integer(), nullable=False),
        sa.Column("estimated_remaining_minutes", sa.Float(), nullable=False),
        sa.Column("interval_low_minutes", sa.Float(), nullable=False),
        sa.Column("interval_high_minutes", sa.Float(), nullable=False),
        sa.Column("predicted_completion_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("prediction_state", sa.String(32), nullable=False, server_default="charging"),
        sa.Column("model_name", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("is_synthetic_model", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("features_snapshot", sa.JSON(), nullable=True),
        sa.Column("explanation", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_predictions_device_created", "predictions", ["device_id", "created_at"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("charging_sessions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("notification_type", sa.String(48), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="unread"),
        sa.Column("is_alarm", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("alarm_sound", sa.String(32), nullable=True),
        sa.Column("snoozed_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_channels", sa.JSON(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notifications_user_status", "notifications", ["user_id", "status"])
    op.create_index("ix_notifications_scheduled", "notifications", ["scheduled_for", "dispatched_at"])

    op.create_table(
        "scheduled_reminders",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=True),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("reminder_hour", sa.Integer(), nullable=False),
        sa.Column("reminder_minute", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("days_of_week", sa.JSON(), nullable=False),
        sa.Column("target_percentage", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scheduled_reminders_user_active", "scheduled_reminders", ["user_id", "is_active"])

    op.create_table(
        "recommendations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id", ondelete="CASCADE"), nullable=True),
        sa.Column("rule_key", sa.String(80), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("priority", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=True),
        sa.Column("suggested_action", sa.String(160), nullable=True),
        sa.Column("is_dismissed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recommendations_user_dismissed", "recommendations", ["user_id", "is_dismissed"])
    op.create_index("ix_recommendations_rule_key", "recommendations", ["rule_key"])


def downgrade() -> None:
    op.drop_table("recommendations")
    op.drop_table("scheduled_reminders")
    op.drop_table("notifications")
    op.drop_table("predictions")
    op.drop_table("battery_readings")
    op.drop_table("charging_sessions")
    op.drop_table("pairing_tokens")
    op.drop_table("device_credentials")
    op.drop_table("devices")
    op.drop_table("push_subscriptions")
    op.drop_table("password_reset_tokens")
    op.drop_table("user_preferences")
    op.drop_table("users")
