"""Data-grounded AI Charging Assistant.

Answers user questions strictly from real database records, genuine connected
device hardware telemetry, and real ML training status. Zero fake/demo info.
"""
from __future__ import annotations

from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.predict import predictor
from app.models.device import Device
from app.models.prediction import Prediction
from app.services.analytics_service import get_overview_metrics, get_weekly_report
from app.services.prediction_service import compute_connection_status


def answer_question(db: Session, user_id: str, question: str) -> dict:
    q = question.strip().lower()
    overview = get_overview_metrics(db, user_id)
    weekly = get_weekly_report(db, user_id)
    devices = list(db.scalars(select(Device).where(Device.user_id == user_id, Device.is_demo.is_(False))).all())
    sources: List[str] = ["devices", "analytics_overview"]
    lines: List[str] = []

    if any(k in q for k in ["when", "eta", "ready", "finish", "complete", "done", "left", "time", "remain"]):
        sources.append("predictions")
        if not devices:
            lines.append("No devices are connected yet. Open Devices and click Connect This Device to read real battery data.")
        else:
            for d in devices:
                status = compute_connection_status(d)
                if d.last_is_charging:
                    pred = db.scalar(
                        select(Prediction)
                        .where(Prediction.device_id == d.id)
                        .order_by(Prediction.created_at.desc())
                        .limit(1)
                    )
                    if pred and pred.prediction_state == "charging":
                        lines.append(
                            f"• {d.name} ({status.upper()}): {d.last_battery_percentage:.0f}% → {pred.target_percentage}% target. "
                            f"ETA {pred.estimated_remaining_minutes:.0f} min ({pred.model_name})."
                        )
                    else:
                        lines.append(f"• {d.name} ({status.upper()}): charging at {d.last_battery_percentage or 0:.0f}%, measuring real charge rate.")
                elif d.last_time_remaining_minutes and d.last_time_remaining_minutes > 0:
                    hrs, mins = divmod(d.last_time_remaining_minutes, 60)
                    lines.append(
                        f"• {d.name} (On Battery, {d.last_battery_percentage or 0:.0f}%): OS reports ~{hrs}h {mins}m remaining before empty."
                    )
                else:
                    lines.append(f"• {d.name} ({status.upper()}): currently at {d.last_battery_percentage or 0:.0f}% (not charging).")

    elif any(k in q for k in ["health", "cycle", "condition", "capacity", "volt", "amp", "watt", "power", "temp", "temperature"]):
        sources.append("hardware_telemetry")
        if not devices:
            lines.append("No devices are connected yet. Connect your MacBook or desktop agent to inspect real hardware metrics.")
        else:
            for d in devices:
                parts = [f"{d.name} ({d.model_name or d.device_type}, {d.os_platform or 'OS unknown'})"]
                if d.last_battery_percentage is not None:
                    parts.append(f"Charge: {d.last_battery_percentage:.0f}%")
                if d.last_battery_health_pct is not None:
                    parts.append(f"Health: {d.last_battery_health_pct:.0f}%")
                if d.battery_condition:
                    parts.append(f"Condition: {d.battery_condition}")
                if d.last_cycle_count is not None:
                    parts.append(f"Cycles: {d.last_cycle_count}")
                if d.full_charge_capacity_mah and d.design_capacity_mah:
                    parts.append(f"Capacity: {d.full_charge_capacity_mah}/{d.design_capacity_mah} mAh")
                if d.last_voltage_mv is not None:
                    parts.append(f"Voltage: {d.last_voltage_mv / 1000.0:.2f} V")
                if d.last_amperage_ma is not None:
                    parts.append(f"Current: {d.last_amperage_ma:.0f} mA")
                if d.last_power_watts is not None:
                    parts.append(f"Power: {d.last_power_watts:.2f} W")
                parts.append(f"Temp: {f'{d.last_temperature_c:.1f}°C' if d.last_temperature_c is not None else 'Not reported by OS'}")
                lines.append("• " + " | ".join(parts))

    elif any(k in q for k in ["overnight", "night", "sleep", "plug"]):
        sources.append("charging_sessions")
        if overview["total_charging_sessions"] == 0:
            lines.append("No charging sessions have been recorded yet. Keep this device connected while charging to track overnight habits accurately.")
        else:
            lines.append(
                f"Across {overview['total_charging_sessions']} real session(s), "
                f"{overview['overnight_sessions']} ({overview['overnight_percentage']:.1f}%) overlapped 22:00–06:00."
            )
            lines.append(
                f"Average post-target plug-in time: {overview['avg_plugged_after_target_minutes']:.1f} min."
            )

    elif any(k in q for k in ["model", "ml", "accuracy", "mae", "rmse", "r2", "predict", "algorithm"]):
        sources.append("ml_metadata")
        meta = predictor.metadata
        if meta and not meta.get("is_synthetic_data", False):
            sm = meta.get("selected_metrics", {})
            lines.append(
                f"Active real-data predictor: {meta['selected_model']} v{meta['model_version']} "
                f"(test MAE: {sm.get('mae', 'N/A')} min, RMSE: {sm.get('rmse', 'N/A')} min, R²: {sm.get('r2', 'N/A')})."
            )
        else:
            lines.append(
                "No synthetic model is loaded. Predictions currently rely strictly on live OS battery telemetry and measured charging rates. "
                "Once 5 completed real charging sessions are recorded, you can train the personalized Random Forest / Gradient Boosting model from the AI Prediction page."
            )

    elif any(k in q for k in ["score", "habit", "report", "week", "summary"]):
        sources.append("weekly_report")
        if overview["total_charging_sessions"] == 0:
            lines.append("Your Charging Habit Score will populate once real charging sessions are logged.")
        else:
            lines.append(
                f"Charging Habit Score: {overview['charging_habit_score']}/100 "
                f"(Unplug timeliness: {overview['habit_score_breakdown']['unplug_timeliness']}, "
                f"Overnight avoidance: {overview['habit_score_breakdown']['overnight_avoidance']}, "
                f"Target discipline: {overview['habit_score_breakdown']['target_discipline']})."
            )
            lines.append(
                f"This week: {weekly['sessions_this_week']} session(s), average duration {weekly['avg_duration_minutes']:.0f} min."
            )

    else:
        if not devices:
            lines.append("No connected devices yet. Click Connect This Device on the Devices page to stream genuine readings from this computer.")
        else:
            d = devices[0]
            state_txt = "charging" if d.last_is_charging else ("plugged (idle)" if d.last_power_plugged else "on battery")
            health_txt = f"{d.last_battery_health_pct:.0f}% ({d.battery_condition or 'health reported'})" if d.last_battery_health_pct is not None else "N/A"
            cycles_txt = str(d.last_cycle_count) if d.last_cycle_count is not None else "N/A"
            lines.append(
                f"Connected device: {d.name} ({d.model_name or d.device_type}, {d.os_platform or 'OS'}). "
                f"Battery is at {d.last_battery_percentage or 0:.0f}% ({state_txt}), Health {health_txt}, Cycles {cycles_txt}."
            )
            if overview["total_charging_sessions"] > 0:
                lines.append(f"Recorded {overview['total_charging_sessions']} real session(s) with Habit Score {overview['charging_habit_score']}/100.")

    return {
        "answer": "\n\n".join(lines),
        "data_sources_used": sources,
        "suggested_followups": [
            "Show my battery health, cycles, and voltage",
            "How much time is remaining?",
            "What is the status of the ML model?",
            "How often am I charging overnight?",
        ],
        "contains_demo_data": False,
    }
