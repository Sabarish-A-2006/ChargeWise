"""Real host-device battery telemetry service.

Reads genuine hardware telemetry directly from the machine running the FastAPI
backend by reusing `chargewise_agent.battery.read_battery_snapshot`. Never
fabricates fallback readings if the host lacks a battery or blocks access.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict, Optional

# Allow importing shared reader from ../../agent without duplicating parsing logic
_AGENT_DIR = Path(__file__).resolve().parents[3] / "agent"
if _AGENT_DIR.exists() and str(_AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(_AGENT_DIR))

try:
    from chargewise_agent.battery import (  # noqa: E402
        BatterySnapshot,
        BatteryUnavailableError,
        UnsupportedPlatformError,
        read_battery_snapshot,
    )
except ModuleNotFoundError as exc:
    # The Vercel backend is deployed from backend/ and does not bundle the
    # sibling agent/ package. A serverless function also cannot inspect the
    # user's laptop battery, so keep API startup working and report the host
    # telemetry as unavailable. Local deployments still use the real reader.
    if exc.name != "chargewise_agent":
        raise

    BatterySnapshot = Any

    class BatteryUnavailableError(RuntimeError):
        pass

    class UnsupportedPlatformError(RuntimeError):
        pass

    def read_battery_snapshot() -> BatterySnapshot:
        raise BatteryUnavailableError("Host battery telemetry is unavailable in this serverless deployment.")

logger = logging.getLogger(__name__)


def read_connected_host_snapshot() -> Optional[BatterySnapshot]:
    try:
        return read_battery_snapshot()
    except (BatteryUnavailableError, UnsupportedPlatformError) as exc:
        logger.debug("Host battery unavailable: %s", exc)
        return None
    except Exception as exc:
        logger.warning("Unexpected error reading host battery: %s", exc)
        return None


def get_public_host_battery_info() -> Dict[str, Any]:
    """Return non-sensitive real battery metrics for the connected host device."""
    try:
        snap = read_battery_snapshot()
        return {
            "available": True,
            "model_name": snap.model_name,
            "os_platform": snap.os_platform,
            "battery_percentage": snap.battery_percentage,
            "is_charging": snap.is_charging,
            "power_plugged": snap.power_plugged,
            "fully_charged": snap.fully_charged,
            "battery_condition": snap.battery_condition,
            "battery_health_pct": snap.battery_health_pct,
            "cycle_count": snap.cycle_count,
            "design_capacity_mah": snap.design_capacity_mah,
            "full_charge_capacity_mah": snap.full_charge_capacity_mah,
            "nominal_charge_capacity_mah": snap.nominal_charge_capacity_mah,
            "current_capacity_mah": snap.current_capacity_mah,
            "voltage_mv": snap.voltage_mv,
            "amperage_ma": snap.amperage_ma,
            "power_watts": snap.power_watts,
            "temperature_c": snap.temperature_c,
            "time_remaining_minutes": snap.time_remaining_minutes,
            "recorded_at": snap.recorded_at,
            "reason": None,
        }
    except (BatteryUnavailableError, UnsupportedPlatformError) as exc:
        return {"available": False, "reason": str(exc)}
    except Exception as exc:
        return {"available": False, "reason": str(exc)}
