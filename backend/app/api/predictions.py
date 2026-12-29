from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_device
from app.database.session import get_db
from app.ml.predict import predictor
from app.ml.train import MIN_REAL_SESSIONS, train_and_evaluate_real
from app.models.charging_session import ChargingSession
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import ModelInfoResponse, PredictionOut, PredictionRequest
from app.services.prediction_service import generate_prediction_for_device

router = APIRouter(prefix="/api/predictions", tags=["AI Predictions"])


@router.get("/model/info", response_model=ModelInfoResponse)
def get_model_info(db: Session = Depends(get_db)):
    completed = int(
        db.scalar(
            select(func.count(ChargingSession.id)).where(
                ChargingSession.is_demo.is_(False),
                ChargingSession.status.in_(["completed", "unplugged"]),
                ChargingSession.duration_minutes.is_not(None),
                ChargingSession.duration_minutes >= 2.0,
            )
        )
        or 0
    )
    meta = predictor.metadata
    if not meta or meta.get("is_synthetic_data", False):
        return ModelInfoResponse(
            trained=False,
            completed_sessions_available=completed,
            min_sessions_required=MIN_REAL_SESSIONS,
            is_synthetic_data=False,
            data_disclaimer=(
                "No random/synthetic training data is used. Predictions currently use genuine OS battery "
                f"estimates and live measured charging rates. Complete {MIN_REAL_SESSIONS} real charging sessions "
                f"({completed}/{MIN_REAL_SESSIONS} collected) to train the personalized Random Forest / Gradient Boosting model."
            ),
        )
    return ModelInfoResponse(
        trained=True,
        completed_sessions_available=completed,
        min_sessions_required=MIN_REAL_SESSIONS,
        selected_model=meta["selected_model"],
        model_version=meta["model_version"],
        trained_at=meta["trained_at"],
        is_synthetic_data=False,
        data_disclaimer=meta["data_disclaimer"],
        dataset_rows=meta["dataset_rows"],
        dataset_sessions=meta["dataset_sessions"],
        train_rows=meta["train_rows"],
        test_rows=meta["test_rows"],
        split_strategy=meta["split_strategy"],
        features=meta["features"],
        comparisons=meta["comparisons"],
        feature_importances=meta["feature_importances"],
        slice_metrics=meta["slice_metrics"],
        residual_summary=meta["residual_summary"],
    )


@router.post("/model/train", response_model=ModelInfoResponse)
def train_real_model(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        train_and_evaluate_real(db)
        predictor.reload()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return get_model_info(db)


@router.post("/{device_id}", response_model=PredictionOut)
def create_prediction(
    device_id: str,
    payload: Optional[PredictionRequest] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    target_override = payload.target_percentage if payload else None
    prediction = generate_prediction_for_device(db, device, target_override=target_override)
    db.commit()
    db.refresh(prediction)
    return PredictionOut.model_validate(prediction)


@router.get("/{device_id}/latest", response_model=Optional[PredictionOut])
def get_latest_prediction(
    device_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    prediction = db.scalar(
        select(Prediction)
        .where(Prediction.device_id == device.id)
        .order_by(Prediction.created_at.desc())
        .limit(1)
    )
    return PredictionOut.model_validate(prediction) if prediction else None


@router.get("/{device_id}/history", response_model=List[PredictionOut])
def get_prediction_history(
    device_id: str,
    limit: int = Query(default=25, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = get_owned_device(device_id, user, db)
    rows = list(
        db.scalars(
            select(Prediction)
            .where(Prediction.device_id == device.id)
            .order_by(Prediction.created_at.desc())
            .limit(limit)
        ).all()
    )
    return [PredictionOut.model_validate(r) for r in rows]
