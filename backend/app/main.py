from __future__ import annotations

import asyncio
import logging
import os
import socket
import subprocess
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, select, text
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import analytics, auth, battery, charging_sessions, devices, notifications, predictions, recommendations
from app.api.deps import get_current_user
from app.api.devices import _snapshot_to_reading_in
from app.core.config import get_settings
from app.core.limiter import RateLimitMiddleware
from app.core.logging import setup_logging
from app.core.security import decode_access_token
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.ml.predict import predictor
import app.models  # noqa: F401
from app.models.device import Device
from app.models.user import User
from app.schemas.common import HealthResponse
from app.services.battery_service import ingest_battery_reading
from app.services.host_battery import get_public_host_battery_info, read_connected_host_snapshot
from app.services.notification_service import run_scheduler_tick
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)


def _ensure_sqlite_hardware_columns() -> None:
    """Keep existing local SQLite dev DBs in sync with new hardware telemetry columns."""
    if not get_settings().DATABASE_URL.startswith("sqlite"):
        return
    try:
        insp = inspect(engine)
        if insp.has_table("devices"):
            existing = {c["name"] for c in insp.get_columns("devices")}
            alters = {
                "is_local_host": "BOOLEAN NOT NULL DEFAULT 0",
                "last_fully_charged": "BOOLEAN",
                "battery_chip": "VARCHAR(64)",
                "battery_condition": "VARCHAR(32)",
                "design_capacity_mah": "INTEGER",
                "full_charge_capacity_mah": "INTEGER",
                "nominal_charge_capacity_mah": "INTEGER",
                "current_capacity_mah": "INTEGER",
                "last_voltage_mv": "FLOAT",
                "last_amperage_ma": "FLOAT",
                "last_power_watts": "FLOAT",
                "last_time_remaining_minutes": "INTEGER",
            }
            with engine.begin() as conn:
                for col, ddl in alters.items():
                    if col not in existing:
                        conn.execute(text(f"ALTER TABLE devices ADD COLUMN {col} {ddl}"))
        if insp.has_table("battery_readings"):
            existing_r = {c["name"] for c in insp.get_columns("battery_readings")}
            with engine.begin() as conn:
                if "power_watts" not in existing_r:
                    conn.execute(text("ALTER TABLE battery_readings ADD COLUMN power_watts FLOAT"))
                if "time_remaining_minutes" not in existing_r:
                    conn.execute(text("ALTER TABLE battery_readings ADD COLUMN time_remaining_minutes INTEGER"))
        if insp.has_table("user_preferences"):
            existing_p = {c["name"] for c in insp.get_columns("user_preferences")}
            pref_alters = {
                "desktop_alarm_enabled": "BOOLEAN NOT NULL DEFAULT 1",
                "custom_alarm_filename": "VARCHAR(255)",
                "custom_alarm_storage_key": "VARCHAR(255)",
                "custom_alarm_mime": "VARCHAR(64)",
                "custom_alarm_size_bytes": "INTEGER",
            }
            with engine.begin() as conn:
                for col, ddl in pref_alters.items():
                    if col not in existing_p:
                        conn.execute(text(f"ALTER TABLE user_preferences ADD COLUMN {col} {ddl}"))
        if insp.has_table("scheduled_reminders"):
            existing_s = {c["name"] for c in insp.get_columns("scheduled_reminders")}
            with engine.begin() as conn:
                if "triggered_state" not in existing_s:
                    conn.execute(text("ALTER TABLE scheduled_reminders ADD COLUMN triggered_state JSON"))
    except Exception as exc:
        logger.warning("SQLite schema sync skipped: %s", exc)


def _create_tables_safely() -> None:
    """Create missing tables once when concurrent serverless instances start."""
    if engine.dialect.name != "postgresql":
        Base.metadata.create_all(bind=engine)
        return

    # Vercel can start multiple cold instances against the same database at
    # once. Serialize create_all so each instance checks the schema only after
    # the previous creator has committed its DDL.
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": 0x4348415247455749})
        Base.metadata.create_all(bind=connection)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response


def _poll_local_host_devices(db) -> int:
    local_devs = list(
        db.scalars(
            select(Device).where(
                Device.is_local_host.is_(True),
                Device.is_demo.is_(False),
                Device.monitoring_enabled.is_(True),
            )
        ).all()
    )
    if not local_devs:
        return 0
    now = datetime.now(timezone.utc)
    # Skip polling if the standalone macOS background daemon already wrote a fresh reading
    stale_devs = []
    for dev in local_devs:
        if dev.last_seen_at is not None:
            last = dev.last_seen_at if dev.last_seen_at.tzinfo else dev.last_seen_at.replace(tzinfo=timezone.utc)
            if (now - last).total_seconds() < 25.0:
                continue
        stale_devs.append(dev)
    if not stale_devs:
        return 0
    snap = read_connected_host_snapshot()
    if snap is None:
        return 0
    polled = 0
    for dev in stale_devs:
        ingest_battery_reading(
            db,
            dev,
            _snapshot_to_reading_in(snap),
            data_source="live",
            trigger_notifications=True,
        )
        polled += 1
    return polled


async def _scheduler_loop(interval_seconds: int) -> None:
    logger.info("Starting backend notification & local-telemetry loop (interval=%ds)", interval_seconds)
    tick_count = 0
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            tick_count += 1
            db = SessionLocal()
            try:
                # Poll real connected local hardware every ~30s
                if tick_count % 2 == 0:
                    await asyncio.to_thread(_poll_local_host_devices, db)
                stats = run_scheduler_tick(db)
                if any(stats.values()):
                    logger.info("Scheduler tick: %s", stats)
            finally:
                db.close()
        except asyncio.CancelledError:
            logger.info("Notification scheduler loop stopped.")
            break
        except Exception as exc:
            logger.exception("Scheduler loop error: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    setup_logging(debug=settings.DEBUG)
    ws_manager.set_event_loop(asyncio.get_running_loop())

    # Ensure tables exist for zero-config SQLite local dev; PostgreSQL uses Alembic in production.
    _create_tables_safely()
    _ensure_sqlite_hardware_columns()
    predictor.is_loaded  # Warm up real-data ML artifact if present

    scheduler_task = None
    # Vercel Functions are request-driven. A lifespan task is not a durable worker.
    if settings.ENABLE_BACKGROUND_SCHEDULER and os.getenv("VERCEL") != "1":
        scheduler_task = asyncio.create_task(_scheduler_loop(settings.SCHEDULER_INTERVAL_SECONDS))
    elif settings.ENABLE_BACKGROUND_SCHEDULER:
        logger.info("Background scheduler skipped on Vercel; configure a scheduled worker for reminders.")

    yield

    if scheduler_task is not None:
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "ChargeWise AI — Intelligent Battery Monitoring, ML Charging Time Prediction, "
            "Smart Alarms, and Personalized Charging Analytics API."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware, max_requests=settings.RATE_LIMIT_PER_MINUTE, window_seconds=60)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    # Register REST routers
    app.include_router(auth.router)
    app.include_router(devices.router)
    app.include_router(battery.router)
    app.include_router(charging_sessions.router)
    app.include_router(predictions.router)
    app.include_router(notifications.router)
    app.include_router(analytics.router)
    app.include_router(recommendations.rec_router)
    app.include_router(recommendations.assistant_router)

    @app.get("/api/system/host-battery", tags=["System"])
    def host_battery():
        """Return genuine battery telemetry for the connected host device (no serial/PII)."""
        return get_public_host_battery_info()

    @app.get("/api/system/network-info", tags=["System"])
    def network_info(_user: User = Depends(get_current_user)):
        """Return local Wi-Fi IP and endpoint URLs for pairing iPhone/Android on the same network."""
        lan_ip = None
        for iface in ("en0", "en1"):
            try:
                proc = subprocess.run(
                    ["ipconfig", "getifaddr", iface],
                    capture_output=True,
                    text=True,
                    timeout=2,
                    check=False,
                )
                candidate = (proc.stdout or "").strip()
                if proc.returncode == 0 and candidate:
                    lan_ip = candidate
                    break
            except Exception:
                continue
        if not lan_ip:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.connect(("192.0.2.1", 80))
                    ip = s.getsockname()[0]
                    if ip and not ip.startswith("127."):
                        lan_ip = ip
            except Exception:
                lan_ip = None

        hostname = socket.gethostname()
        mdns_host = hostname if hostname.endswith(".local") else f"{hostname}.local"
        host = lan_ip or mdns_host
        return {
            "lan_ip": lan_ip,
            "mdns_hostname": mdns_host,
            "api_url": f"http://{host}:8000",
            "readings_endpoint": f"http://{host}:8000/api/battery/readings",
            "web_url": f"http://{host}:5173",
            "mdns_api_url": f"http://{mdns_host}:8000",
        }

    @app.get("/api/health", response_model=HealthResponse, tags=["System"])
    def health_check():
        db_status = "ok"
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as exc:
            db_status = f"error: {exc}"

        meta = predictor.metadata
        host_info = get_public_host_battery_info()
        return HealthResponse(
            status="ok" if db_status == "ok" else "degraded",
            app=settings.APP_NAME,
            version=settings.APP_VERSION,
            database=db_status,
            ml_model_loaded=bool(predictor.is_loaded and meta and not meta.get("is_synthetic_data", False)),
            ml_model_name=meta.get("selected_model") if (meta and not meta.get("is_synthetic_data", False)) else None,
            ml_is_synthetic=False,
            host_battery_available=bool(host_info.get("available")),
            smtp_configured=settings.smtp_configured,
            telegram_configured=settings.telegram_configured,
            web_push_configured=settings.web_push_configured,
            timestamp=datetime.now(timezone.utc),
            metadata={"environment": settings.ENVIRONMENT},
        )

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket, token: str = Query(default="")):
        payload = decode_access_token(token)
        if payload is None:
            await websocket.close(code=4401)
            return
        user_id = str(payload["sub"])
        await ws_manager.connect(user_id, websocket)
        try:
            await websocket.send_json({"type": "connected", "timestamp": datetime.now(timezone.utc).isoformat()})
            while True:
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
        except WebSocketDisconnect:
            await ws_manager.disconnect(user_id, websocket)
        except Exception:
            await ws_manager.disconnect(user_id, websocket)

    return app


app = create_app()
