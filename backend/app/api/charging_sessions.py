from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.charging_session import ChargingSession
from app.models.device import Device
from app.models.user import User
from app.schemas.battery import ChargingSessionOut
from app.schemas.common import PaginatedResponse
from app.services.analytics_service import export_sessions_csv

router = APIRouter(prefix="/api/charging-sessions", tags=["Charging History"])


@router.get("", response_model=PaginatedResponse[ChargingSessionOut])
def list_charging_sessions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    device_id: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    overnight: Optional[bool] = None,
    data_origin: Optional[str] = Query(default=None),  # live | simulated
    search: Optional[str] = None,
    sort_by: str = Query(default="started_at"),
    sort_dir: str = Query(default="desc"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    devices = list(db.scalars(select(Device).where(Device.user_id == user.id, Device.is_demo.is_(False))).all())
    if not devices:
        return PaginatedResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)

    dev_map = {d.id: d for d in devices}
    allowed_ids = list(dev_map.keys())
    if device_id:
        if device_id not in dev_map:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)
        allowed_ids = [device_id]

    conditions = [ChargingSession.device_id.in_(allowed_ids), ChargingSession.is_demo.is_(False)]
    if status_filter and status_filter != "all":
        conditions.append(ChargingSession.status == status_filter)
    if overnight is not None:
        conditions.append(ChargingSession.is_overnight.is_(overnight))
    if search and search.strip():
        needle = search.strip().lower()
        matching_ids = [d.id for d in devices if d.id in allowed_ids and needle in d.name.lower()]
        if not matching_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)
        conditions.append(ChargingSession.device_id.in_(matching_ids))

    total = int(db.scalar(select(func.count(ChargingSession.id)).where(*conditions)) or 0)

    sort_col_map = {
        "started_at": ChargingSession.started_at,
        "duration_minutes": ChargingSession.duration_minutes,
        "start_percentage": ChargingSession.start_percentage,
        "end_percentage": ChargingSession.end_percentage,
        "avg_charging_rate_pct_per_min": ChargingSession.avg_charging_rate_pct_per_min,
        "plugged_after_target_minutes": ChargingSession.plugged_after_target_minutes,
    }
    col = sort_col_map.get(sort_by, ChargingSession.started_at)
    order_expr = asc(col) if sort_dir.lower() == "asc" else desc(col)

    rows = list(
        db.scalars(
            select(ChargingSession)
            .where(*conditions)
            .order_by(order_expr)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )

    items = []
    for s in rows:
        dev = dev_map.get(s.device_id)
        out = ChargingSessionOut.model_validate(s)
        out.device_name = dev.name if dev else None
        out.device_type = dev.device_type if dev else None
        items.append(out)

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/export")
def export_sessions(
    device_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    devices = list(db.scalars(select(Device).where(Device.user_id == user.id, Device.is_demo.is_(False))).all())
    dev_map = {d.id: d for d in devices}
    allowed_ids = [device_id] if (device_id and device_id in dev_map) else list(dev_map.keys())
    if not allowed_ids:
        csv_text = export_sessions_csv([], {})
    else:
        rows = list(
            db.scalars(
                select(ChargingSession)
                .where(ChargingSession.device_id.in_(allowed_ids))
                .order_by(ChargingSession.started_at.desc())
            ).all()
        )
        csv_text = export_sessions_csv(rows, dev_map)

    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="chargewise_charging_sessions.csv"'},
    )
