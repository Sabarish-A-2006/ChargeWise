from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_device
from app.database.session import get_db
from app.models.user import User
from app.schemas.analytics import OverviewMetrics, TrendsResponse, WeeklyReport
from app.services.analytics_service import get_overview_metrics, get_trends, get_weekly_report

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Reports"])


@router.get("/overview", response_model=OverviewMetrics)
def analytics_overview(
    device_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if device_id:
        get_owned_device(device_id, user, db)
    return OverviewMetrics(**get_overview_metrics(db, user.id, device_id=device_id))


@router.get("/trends", response_model=TrendsResponse)
def analytics_trends(
    granularity: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    days: int = Query(default=30, ge=7, le=180),
    device_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if device_id:
        get_owned_device(device_id, user, db)
    return TrendsResponse(**get_trends(db, user.id, granularity=granularity, days=days, device_id=device_id))


@router.get("/weekly-report", response_model=WeeklyReport)
def analytics_weekly_report(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return WeeklyReport(**get_weekly_report(db, user.id))
