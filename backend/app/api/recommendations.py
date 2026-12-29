from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.device import Device
from app.models.recommendation import Recommendation
from app.models.user import User
from app.schemas.analytics import AssistantAskRequest, AssistantAskResponse, RecommendationOut
from app.services.assistant_service import answer_question
from app.services.recommendation_service import generate_recommendations

rec_router = APIRouter(prefix="/api/recommendations", tags=["AI Recommendations"])
assistant_router = APIRouter(prefix="/api/assistant", tags=["AI Charging Assistant"])


def _serialize_recs(db: Session, user_id: str, rows: List[Recommendation]) -> List[RecommendationOut]:
    dev_map = {d.id: d.name for d in db.scalars(select(Device).where(Device.user_id == user_id)).all()}
    out = []
    for r in rows:
        item = RecommendationOut.model_validate(r)
        item.device_name = dev_map.get(r.device_id) if r.device_id else None
        out.append(item)
    return out


@rec_router.get("", response_model=List[RecommendationOut])
def list_recommendations(
    include_dismissed: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = generate_recommendations(db, user.id)
    if not include_dismissed:
        rows = [r for r in rows if not r.is_dismissed]
    return _serialize_recs(db, user.id, rows)


@rec_router.post("/refresh", response_model=List[RecommendationOut])
def refresh_recommendations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = generate_recommendations(db, user.id)
    return _serialize_recs(db, user.id, [r for r in rows if not r.is_dismissed])


@rec_router.patch("/{recommendation_id}/dismiss", response_model=RecommendationOut)
def dismiss_recommendation(
    recommendation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.scalar(
        select(Recommendation).where(
            Recommendation.id == recommendation_id,
            Recommendation.user_id == user.id,
        )
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not found.")
    rec.is_dismissed = True
    rec.dismissed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    return _serialize_recs(db, user.id, [rec])[0]


@assistant_router.post("/ask", response_model=AssistantAskResponse)
def ask_assistant(
    payload: AssistantAskRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.question or not payload.question.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a question.")
    return AssistantAskResponse(**answer_question(db, user.id, payload.question))
