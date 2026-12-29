from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.charging_session import ChargingSession
from app.models.device import Device
from app.services.prediction_service import compute_connection_status, ensure_utc


def _compute_habit_score(sessions: List[ChargingSession]) -> tuple[int, Dict[str, int]]:
    if not sessions:
        return 0, {"unplug_timeliness": 0, "overnight_avoidance": 0, "target_discipline": 0, "consistency": 0}

    n = len(sessions)
    overnight_ratio = sum(1 for s in sessions if s.is_overnight) / n
    overnight_score = round(max(0.0, 100.0 * (1.0 - min(1.0, overnight_ratio * 1.35))))

    avg_overplug = sum(s.plugged_after_target_minutes or 0.0 for s in sessions) / n
    unplug_score = round(max(0.0, 100.0 - min(100.0, avg_overplug * 0.75)))

    healthy_target_ratio = sum(1 for s in sessions if 70 <= (s.target_percentage or 80) <= 90) / n
    target_score = round(60 + 40 * healthy_target_ratio)

    # Start percentage discipline (avoiding deep drains <15%)
    deep_drain_ratio = sum(1 for s in sessions if s.start_percentage < 15.0) / n
    consistency_score = round(max(30.0, 100.0 - deep_drain_ratio * 70.0))

    total = round(
        0.35 * unplug_score
        + 0.30 * overnight_score
        + 0.20 * target_score
        + 0.15 * consistency_score
    )
    return max(0, min(100, total)), {
        "unplug_timeliness": unplug_score,
        "overnight_avoidance": overnight_score,
        "target_discipline": target_score,
        "consistency": consistency_score,
    }


def _filtered_sessions(
    db: Session,
    user_id: str,
    *,
    device_id: Optional[str] = None,
    days: Optional[int] = None,
    include_demo: bool = True,
) -> tuple[List[Device], List[ChargingSession]]:
    dev_stmt = select(Device).where(Device.user_id == user_id, Device.is_demo.is_(False))
    if device_id:
        dev_stmt = dev_stmt.where(Device.id == device_id)
    devices = list(db.scalars(dev_stmt).all())
    if not devices:
        return [], []

    dev_ids = [d.id for d in devices]
    sess_stmt = select(ChargingSession).where(ChargingSession.device_id.in_(dev_ids))
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        sess_stmt = sess_stmt.where(ChargingSession.started_at >= cutoff)
    sess_stmt = sess_stmt.order_by(ChargingSession.started_at.desc())
    sessions = list(db.scalars(sess_stmt).all())
    return devices, sessions


def get_overview_metrics(db: Session, user_id: str, device_id: Optional[str] = None) -> Dict:
    now = datetime.now(timezone.utc)
    devices, sessions = _filtered_sessions(db, user_id, device_id=device_id, days=None)

    live_count = 0
    demo_count = 0
    charging_count = 0
    full_count = 0
    stale_count = 0

    for d in devices:
        status = compute_connection_status(d, now=now)
        if d.is_demo:
            demo_count += 1
        elif status == "live":
            live_count += 1
        if status == "stale":
            stale_count += 1
        if d.last_is_charging:
            charging_count += 1
        if d.last_battery_percentage is not None and d.last_battery_percentage >= d.target_percentage:
            full_count += 1

    completed = [s for s in sessions if s.duration_minutes is not None and s.duration_minutes > 0]
    avg_dur = round(sum(s.duration_minutes or 0.0 for s in completed) / len(completed), 1) if completed else 0.0
    overnight = sum(1 for s in sessions if s.is_overnight)
    overnight_pct = round((overnight / len(sessions)) * 100.0, 1) if sessions else 0.0
    avg_after = round(sum(s.plugged_after_target_minutes or 0.0 for s in sessions) / len(sessions), 1) if sessions else 0.0

    rates = [s.avg_charging_rate_pct_per_min for s in sessions if s.avg_charging_rate_pct_per_min and s.avg_charging_rate_pct_per_min > 0.05]
    avg_rate = round(sum(rates) / len(rates), 3) if rates else 0.0
    habit_score, breakdown = _compute_habit_score(sessions)

    return {
        "total_devices": len(devices),
        "live_devices": live_count,
        "demo_devices": demo_count,
        "charging_devices": charging_count,
        "fully_charged_devices": full_count,
        "stale_devices": stale_count,
        "avg_charging_duration_minutes": avg_dur,
        "total_charging_sessions": len(sessions),
        "overnight_sessions": overnight,
        "overnight_percentage": overnight_pct,
        "avg_plugged_after_target_minutes": avg_after,
        "avg_charging_rate_pct_per_min": avg_rate,
        "charging_habit_score": habit_score,
        "habit_score_breakdown": breakdown,
        "contains_demo_data": any(d.is_demo for d in devices) or any(s.is_demo for s in sessions),
        "active_sessions_count": sum(1 for s in sessions if s.status == "active"),
    }


def get_trends(
    db: Session,
    user_id: str,
    *,
    granularity: str = "daily",
    days: int = 30,
    device_id: Optional[str] = None,
) -> Dict:
    now = datetime.now(timezone.utc)
    devices, sessions = _filtered_sessions(db, user_id, device_id=device_id, days=days)
    dev_map = {d.id: d for d in devices}

    # Bucketing
    buckets: Dict[str, List[ChargingSession]] = defaultdict(list)
    if granularity == "daily":
        for i in range(days - 1, -1, -1):
            day_str = (now - timedelta(days=i)).strftime("%Y-%m-%d")
            buckets[day_str] = []
    elif granularity == "weekly":
        weeks = max(4, (days + 6) // 7)
        for i in range(weeks - 1, -1, -1):
            d = now - timedelta(days=i * 7)
            iso_year, iso_week, _ = d.isocalendar()
            buckets[f"{iso_year}-W{iso_week:02d}"] = []
    else:  # monthly
        for i in range(5, -1, -1):
            dt = (now.replace(day=1) - timedelta(days=i * 28)).replace(day=1)
            buckets[dt.strftime("%Y-%m")] = []

    for s in sessions:
        st = ensure_utc(s.started_at)
        if not st:
            continue
        if granularity == "daily":
            key = st.strftime("%Y-%m-%d")
        elif granularity == "weekly":
            iso_year, iso_week, _ = st.isocalendar()
            key = f"{iso_year}-W{iso_week:02d}"
        else:
            key = st.strftime("%Y-%m")
        buckets[key].append(s)

    series = []
    for key in sorted(buckets.keys()):
        items = buckets[key]
        if granularity == "daily":
            label = key[5:]  # MM-DD
        else:
            label = key
        durs = [s.duration_minutes for s in items if s.duration_minutes is not None]
        series.append(
            {
                "bucket": key,
                "label": label,
                "sessions": len(items),
                "avg_duration_minutes": round(sum(durs) / len(durs), 1) if durs else 0.0,
                "overnight_sessions": sum(1 for s in items if s.is_overnight),
                "avg_plugged_after_target_minutes": round(
                    sum(s.plugged_after_target_minutes or 0.0 for s in items) / len(items), 1
                )
                if items
                else 0.0,
                "avg_start_percentage": round(sum(s.start_percentage for s in items) / len(items), 1)
                if items
                else 0.0,
                "avg_end_percentage": round(
                    sum((s.end_percentage if s.end_percentage is not None else s.start_percentage) for s in items)
                    / len(items),
                    1,
                )
                if items
                else 0.0,
            }
        )

    # Device comparison
    per_dev: Dict[str, List[ChargingSession]] = defaultdict(list)
    for s in sessions:
        per_dev[s.device_id].append(s)

    device_comparison = []
    for d in devices:
        ds = per_dev.get(d.id, [])
        durs = [x.duration_minutes for x in ds if x.duration_minutes]
        rates = [x.avg_charging_rate_pct_per_min for x in ds if x.avg_charging_rate_pct_per_min]
        device_comparison.append(
            {
                "device_id": d.id,
                "device_name": d.name,
                "device_type": d.device_type,
                "is_demo": d.is_demo,
                "sessions_count": len(ds),
                "avg_duration_minutes": round(sum(durs) / len(durs), 1) if durs else 0.0,
                "avg_charging_rate": round(sum(rates) / len(rates), 3) if rates else 0.0,
                "overnight_percentage": round(
                    (sum(1 for x in ds if x.is_overnight) / len(ds)) * 100.0, 1
                )
                if ds
                else 0.0,
                "avg_plugged_after_target_minutes": round(
                    sum(x.plugged_after_target_minutes or 0.0 for x in ds) / len(ds), 1
                )
                if ds
                else 0.0,
                "current_percentage": d.last_battery_percentage,
            }
        )

    # Distributions
    dur_buckets = {"<30m": 0, "30-60m": 0, "60-90m": 0, "90-120m": 0, "120m+": 0}
    start_buckets = {"0-20%": 0, "20-40%": 0, "40-60%": 0, "60-80%": 0, "80-100%": 0}
    hour_buckets = {"Night (0-6)": 0, "Morning (6-12)": 0, "Afternoon (12-18)": 0, "Evening (18-24)": 0}

    for s in sessions:
        dur = s.duration_minutes or 0.0
        if dur < 30:
            dur_buckets["<30m"] += 1
        elif dur < 60:
            dur_buckets["30-60m"] += 1
        elif dur < 90:
            dur_buckets["60-90m"] += 1
        elif dur < 120:
            dur_buckets["90-120m"] += 1
        else:
            dur_buckets["120m+"] += 1

        sp = s.start_percentage
        if sp < 20:
            start_buckets["0-20%"] += 1
        elif sp < 40:
            start_buckets["20-40%"] += 1
        elif sp < 60:
            start_buckets["40-60%"] += 1
        elif sp < 80:
            start_buckets["60-80%"] += 1
        else:
            start_buckets["80-100%"] += 1

        st = ensure_utc(s.started_at)
        if st:
            h = st.hour
            if h < 6:
                hour_buckets["Night (0-6)"] += 1
            elif h < 12:
                hour_buckets["Morning (6-12)"] += 1
            elif h < 18:
                hour_buckets["Afternoon (12-18)"] += 1
            else:
                hour_buckets["Evening (18-24)"] += 1

    # Calendar heatmap (last 84 days = 12 weeks)
    _, cal_sessions = _filtered_sessions(db, user_id, device_id=device_id, days=84)
    cal_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"sessions": 0, "overnight": 0, "dur": 0.0})
    for s in cal_sessions:
        st = ensure_utc(s.started_at)
        if st:
            k = st.strftime("%Y-%m-%d")
            cal_map[k]["sessions"] += 1
            cal_map[k]["overnight"] += 1 if s.is_overnight else 0
            cal_map[k]["dur"] += float(s.duration_minutes or 0.0)

    calendar_heatmap = []
    for i in range(83, -1, -1):
        day_str = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        info = cal_map.get(day_str, {"sessions": 0, "overnight": 0, "dur": 0.0})
        sc = int(info["sessions"])
        intensity = 0 if sc == 0 else (1 if sc == 1 else (2 if sc == 2 else (3 if sc <= 4 else 4)))
        calendar_heatmap.append(
            {
                "date": day_str,
                "sessions": sc,
                "overnight_sessions": int(info["overnight"]),
                "total_duration_minutes": round(float(info["dur"]), 1),
                "intensity": intensity,
            }
        )

    return {
        "granularity": granularity,
        "days": days,
        "series": series,
        "device_comparison": device_comparison,
        "duration_distribution": [{"label": k, "count": v} for k, v in dur_buckets.items()],
        "start_battery_distribution": [{"label": k, "count": v} for k, v in start_buckets.items()],
        "hour_distribution": [{"label": k, "count": v} for k, v in hour_buckets.items()],
        "calendar_heatmap": calendar_heatmap,
        "contains_demo_data": any(d.is_demo for d in devices) or any(s.is_demo for s in sessions),
    }


def get_weekly_report(db: Session, user_id: str) -> Dict:
    now = datetime.now(timezone.utc)
    week_start = now - timedelta(days=7)
    prev_start = now - timedelta(days=14)
    devices, sessions = _filtered_sessions(db, user_id, days=14)
    dev_map = {d.id: d.name for d in devices}

    this_week = [s for s in sessions if (ensure_utc(s.started_at) or now) >= week_start]
    last_week = [s for s in sessions if prev_start <= (ensure_utc(s.started_at) or now) < week_start]

    delta_pct = None
    if last_week:
        delta_pct = round(((len(this_week) - len(last_week)) / len(last_week)) * 100.0, 1)

    durs = [s.duration_minutes for s in this_week if s.duration_minutes]
    avg_dur = round(sum(durs) / len(durs), 1) if durs else 0.0
    overnight = sum(1 for s in this_week if s.is_overnight)
    total_overplug = round(sum(s.plugged_after_target_minutes or 0.0 for s in this_week), 1)

    most_charged = None
    if this_week:
        counts: Dict[str, int] = defaultdict(int)
        for s in this_week:
            counts[s.device_id] += 1
        top_id = max(counts.items(), key=lambda kv: kv[1])[0]
        most_charged = dev_map.get(top_id)

    habit_score, _ = _compute_habit_score(this_week)

    highlights: List[str] = []
    if not this_week:
        highlights.append("No charging sessions recorded in the past 7 days. Connect this device or a remote agent to begin tracking real charging sessions.")
    else:
        highlights.append(f"Recorded {len(this_week)} charging sessions averaging {avg_dur:.0f} min each.")
        if overnight > 0:
            highlights.append(f"{overnight} session(s) overlapped the overnight window (22:00–06:00).")
        else:
            highlights.append("Zero overnight charging sessions were recorded this week.")
        if total_overplug >= 30:
            highlights.append(f"Devices remained plugged in for {total_overplug:.0f} total minutes after reaching their target level.")
        if most_charged:
            highlights.append(f"Most frequently charged device: {most_charged}.")

    return {
        "period_start": week_start,
        "period_end": now,
        "sessions_this_week": len(this_week),
        "sessions_last_week": len(last_week),
        "sessions_delta_pct": delta_pct,
        "avg_duration_minutes": avg_dur,
        "overnight_sessions": overnight,
        "total_plugged_after_target_minutes": total_overplug,
        "most_charged_device": most_charged,
        "habit_score": habit_score,
        "highlights": highlights,
        "contains_demo_data": any(d.is_demo for d in devices) or any(s.is_demo for s in sessions),
    }


def export_sessions_csv(sessions: List[ChargingSession], dev_map: Dict[str, Device]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "session_id",
            "device_name",
            "device_type",
            "data_origin",
            "started_at",
            "ended_at",
            "start_percentage",
            "end_percentage",
            "target_percentage",
            "duration_minutes",
            "plugged_after_target_minutes",
            "avg_charging_rate_pct_per_min",
            "peak_temperature_c",
            "is_overnight",
            "status",
        ]
    )
    for s in sessions:
        dev = dev_map.get(s.device_id)
        writer.writerow(
            [
                s.id,
                dev.name if dev else s.device_id,
                dev.device_type if dev else "",
                "simulated" if s.is_demo else "live",
                ensure_utc(s.started_at).isoformat() if s.started_at else "",
                ensure_utc(s.ended_at).isoformat() if s.ended_at else "",
                s.start_percentage,
                s.end_percentage if s.end_percentage is not None else "",
                s.target_percentage,
                s.duration_minutes if s.duration_minutes is not None else "",
                s.plugged_after_target_minutes,
                s.avg_charging_rate_pct_per_min if s.avg_charging_rate_pct_per_min is not None else "",
                s.peak_temperature_c if s.peak_temperature_c is not None else "",
                s.is_overnight,
                s.status,
            ]
        )
    return buf.getvalue()
