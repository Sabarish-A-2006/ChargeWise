"""Evidence-backed charging recommendation engine.

STRICT RULE: Every generated recommendation MUST cite actual recorded session
statistics. Never make unsupported claims about electricity savings, battery
lifespan percentages, or hardware wear reductions.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.charging_session import ChargingSession
from app.models.device import Device
from app.models.recommendation import Recommendation
from app.services.prediction_service import ensure_utc


def generate_recommendations(db: Session, user_id: str) -> List[Recommendation]:
    devices = list(db.scalars(select(Device).where(Device.user_id == user_id, Device.is_demo.is_(False))).all())
    if not devices:
        return []

    dev_map = {d.id: d for d in devices}
    sessions = list(
        db.scalars(
            select(ChargingSession)
            .where(ChargingSession.device_id.in_(list(dev_map.keys())))
            .order_by(ChargingSession.started_at.desc())
        ).all()
    )

    existing = list(
        db.scalars(select(Recommendation).where(Recommendation.user_id == user_id)).all()
    )
    existing_by_key: Dict[str, Recommendation] = {r.rule_key: r for r in existing}

    candidates: List[Dict] = []

    if not sessions:
        candidates.append(
            {
                "rule_key": "onboarding:no_sessions",
                "device_id": None,
                "category": "setup",
                "priority": "low",
                "title": "Collect charging sessions to unlock insights",
                "message": "No charging sessions have been recorded yet. Connect this device or run the ChargeWise desktop agent, then plug in to begin capturing genuine charging patterns.",
                "evidence": {"recorded_sessions": 0},
                "suggested_action": "Open Devices and click Connect This Device.",
                "is_demo": False,
            }
        )
    else:
        by_device: Dict[str, List[ChargingSession]] = defaultdict(list)
        for s in sessions:
            by_device[s.device_id].append(s)

        for dev_id, ds in by_device.items():
            dev = dev_map[dev_id]
            n = len(ds)
            if n < 2:
                continue

            # Rule 1: Frequent overnight charging
            overnight_count = sum(1 for s in ds if s.is_overnight)
            overnight_ratio = overnight_count / n
            if overnight_count >= 2 and overnight_ratio >= 0.30:
                candidates.append(
                    {
                        "rule_key": f"overnight:{dev_id}",
                        "device_id": dev_id,
                        "category": "habit",
                        "priority": "high" if overnight_ratio >= 0.5 else "medium",
                        "title": f"Frequent overnight charging on {dev.name}",
                        "message": f"{overnight_count} of {n} recorded sessions ({overnight_ratio * 100:.0f}%) on {dev.name} overlapped the overnight window (22:00–06:00). Consider scheduling an earlier completion reminder.",
                        "evidence": {
                            "overnight_sessions": overnight_count,
                            "total_sessions": n,
                            "overnight_pct": round(overnight_ratio * 100.0, 1),
                        },
                        "suggested_action": "Set a scheduled reminder or enable the audible completion alarm.",
                        "is_demo": dev.is_demo,
                    }
                )

            # Rule 2: Often reaches target before midnight
            pre_midnight_count = sum(
                1 for s in ds if s.reached_target_at and 20 <= ensure_utc(s.reached_target_at).hour <= 23
            )
            if pre_midnight_count >= 2:
                candidates.append(
                    {
                        "rule_key": f"pre_midnight:{dev_id}",
                        "device_id": dev_id,
                        "category": "timing",
                        "priority": "medium",
                        "title": f"{dev.name} frequently finishes before midnight",
                        "message": f"In {pre_midnight_count} recent sessions, {dev.name} reached its {dev.target_percentage}% target between 20:00 and 23:59. An earlier reminder can help you unplug before sleeping.",
                        "evidence": {"pre_midnight_completions": pre_midnight_count, "target_percentage": dev.target_percentage},
                        "suggested_action": "Configure an earlier lead-time alarm in Notifications.",
                        "is_demo": dev.is_demo,
                    }
                )

            # Rule 3: Significant time plugged in after reaching target
            after_vals = [s.plugged_after_target_minutes or 0.0 for s in ds]
            avg_after = sum(after_vals) / n
            if avg_after >= 25.0:
                candidates.append(
                    {
                        "rule_key": f"overplug:{dev_id}",
                        "device_id": dev_id,
                        "category": "reminder",
                        "priority": "high" if avg_after >= 60.0 else "medium",
                        "title": f"Extended post-target plug-in on {dev.name}",
                        "message": f"{dev.name} stayed plugged in for an average of {avg_after:.0f} minutes after reaching its target across {n} sessions. Enabling an almost-complete alert may shorten unattended plug-in time.",
                        "evidence": {"avg_plugged_after_target_minutes": round(avg_after, 1), "sessions_analyzed": n},
                        "suggested_action": "Lower your alarm lead window or enable repeat reminder intervals.",
                        "is_demo": dev.is_demo,
                    }
                )

            # Rule 4: Recent charging duration noticeably longer than historical average
            with_dur = [s for s in ds if s.duration_minutes and s.duration_minutes >= 8]
            if len(with_dur) >= 4:
                recent = with_dur[:2]
                older = with_dur[2:]
                recent_avg = sum(s.duration_minutes or 0.0 for s in recent) / len(recent)
                hist_avg = sum(s.duration_minutes or 0.0 for s in older) / len(older)
                if hist_avg > 10 and recent_avg > hist_avg * 1.25:
                    diff_pct = ((recent_avg - hist_avg) / hist_avg) * 100.0
                    candidates.append(
                        {
                            "rule_key": f"slower_recent:{dev_id}",
                            "device_id": dev_id,
                            "category": "anomaly",
                            "priority": "medium",
                            "title": f"Longer recent charging durations on {dev.name}",
                            "message": f"The last {len(recent)} sessions averaged {recent_avg:.0f} min compared to your earlier average of {hist_avg:.0f} min (+{diff_pct:.0f}%). Differences in starting level, cable, adapter, or background load can explain this.",
                            "evidence": {
                                "recent_avg_minutes": round(recent_avg, 1),
                                "historical_avg_minutes": round(hist_avg, 1),
                                "increase_pct": round(diff_pct, 1),
                            },
                            "suggested_action": "Compare recent start percentages and charging rates in History.",
                            "is_demo": dev.is_demo,
                        }
                    )

            # Rule 5: Frequent deep discharges (<15%)
            deep_count = sum(1 for s in ds if s.start_percentage < 15.0)
            if deep_count >= 2 and (deep_count / n) >= 0.25:
                candidates.append(
                    {
                        "rule_key": f"deep_drain:{dev_id}",
                        "device_id": dev_id,
                        "category": "habit",
                        "priority": "low",
                        "title": f"Frequent low-battery starts on {dev.name}",
                        "message": f"{deep_count} of {n} charging sessions on {dev.name} began below 15%. Consider adding a scheduled reminder earlier in the day if you prefer keeping a wider buffer.",
                        "evidence": {"sessions_below_15_pct": deep_count, "total_sessions": n},
                        "suggested_action": "Add a daily charging reminder in the Alarm Center.",
                        "is_demo": dev.is_demo,
                    }
                )

            # Rule 6: Elevated charging temperatures observed
            hot_sessions = [s for s in ds if s.peak_temperature_c is not None and s.peak_temperature_c >= 41.0]
            if hot_sessions:
                max_t = max(s.peak_temperature_c or 0.0 for s in hot_sessions)
                candidates.append(
                    {
                        "rule_key": f"elevated_temp:{dev_id}",
                        "device_id": dev_id,
                        "category": "thermal",
                        "priority": "high" if max_t >= 44.0 else "medium",
                        "title": f"Elevated temperature recorded on {dev.name}",
                        "message": f"{len(hot_sessions)} recorded session(s) reported peak battery temperatures at or above 41°C (max {max_t:.1f}°C). Check ventilation and charger load during charging.",
                        "evidence": {"hot_sessions": len(hot_sessions), "max_temperature_c": round(max_t, 1)},
                        "suggested_action": "Inspect Live Monitoring temperature history for affected sessions.",
                        "is_demo": dev.is_demo,
                    }
                )

    active_keys = set()
    for cand in candidates:
        key = cand["rule_key"]
        active_keys.add(key)
        if key in existing_by_key:
            rec = existing_by_key[key]
            rec.priority = cand["priority"]
            rec.title = cand["title"]
            rec.message = cand["message"]
            rec.evidence = cand["evidence"]
            rec.suggested_action = cand["suggested_action"]
            rec.is_demo = cand["is_demo"]
        else:
            rec = Recommendation(
                user_id=user_id,
                device_id=cand["device_id"],
                rule_key=key,
                category=cand["category"],
                priority=cand["priority"],
                title=cand["title"],
                message=cand["message"],
                evidence=cand["evidence"],
                suggested_action=cand["suggested_action"],
                is_demo=cand["is_demo"],
            )
            db.add(rec)

    db.commit()
    return list(
        db.scalars(
            select(Recommendation)
            .where(Recommendation.user_id == user_id)
            .order_by(Recommendation.is_dismissed.asc(), Recommendation.created_at.desc())
        ).all()
    )
