from __future__ import annotations

import logging
import signal
import time
from typing import Optional

import httpx

from chargewise_agent.battery import (
    BatterySnapshot,
    BatteryUnavailableError,
    UnsupportedPlatformError,
    read_battery_snapshot,
)
from chargewise_agent.client import ChargeWiseClient
from chargewise_agent.config import AgentConfig

logger = logging.getLogger("chargewise_agent")


def run_agent(config: AgentConfig, once: bool = False) -> int:
    if not config.device_key or config.device_key.startswith("cw_replace_"):
        logger.error("Missing valid device API key. Provide --key, CHARGEWISE_DEVICE_KEY, or config.json.")
        return 2

    stop = False

    def _handle_signal(_sig, _frame):
        nonlocal stop
        logger.info("Shutdown signal received; stopping ChargeWise Agent...")
        stop = True

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    client = ChargeWiseClient(config)
    prev_snapshot: Optional[BatterySnapshot] = None
    backoff = config.polling_interval_seconds

    logger.info(
        "ChargeWise Agent started (server=%s, interval=%ds)",
        config.api_url,
        config.polling_interval_seconds,
    )

    try:
        while not stop:
            try:
                snap = read_battery_snapshot()
            except UnsupportedPlatformError as exc:
                logger.error("Platform unsupported: %s", exc)
                return 3
            except BatteryUnavailableError as exc:
                logger.error("Battery unavailable: %s", exc)
                if once:
                    return 4
                time.sleep(config.polling_interval_seconds)
                continue

            # Log charging/discharging transitions clearly
            if prev_snapshot is not None:
                if prev_snapshot.power_plugged != snap.power_plugged:
                    state = "PLUGGED IN" if snap.power_plugged else "UNPLUGGED"
                    logger.info("Power transition: %s at %.1f%%", state, snap.battery_percentage)
                elif prev_snapshot.is_charging != snap.is_charging:
                    state = "CHARGING" if snap.is_charging else "NOT CHARGING"
                    logger.info("Charge state transition: %s at %.1f%%", state, snap.battery_percentage)
            prev_snapshot = snap

            payload = snap.to_payload()
            try:
                result = client.send_reading(payload)
                eta = result.get("prediction_eta_minutes") if result else None
                eta_str = f", ETA={eta:.0f}m" if (eta and eta > 0) else ""
                temp_str = f", temp={snap.temperature_c:.1f}°C" if snap.temperature_c is not None else ""
                logger.info(
                    "Sent: %.1f%% | plugged=%s | charging=%s%s%s",
                    snap.battery_percentage,
                    snap.power_plugged,
                    snap.is_charging,
                    temp_str,
                    eta_str,
                )
                backoff = config.polling_interval_seconds
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code
                logger.error("Backend rejected reading (HTTP %d): %s", code, exc.response.text[:200])
                if code in (401, 403):
                    logger.error("Device API key unauthorized or monitoring disabled. Stopping.")
                    return 5
                client.enqueue(payload)
                backoff = min(config.max_backoff_seconds, max(config.polling_interval_seconds, backoff * 2))
            except httpx.HTTPError as exc:
                client.enqueue(payload)
                logger.warning(
                    "Network error (%s). Buffered=%d. Retrying in %ds.",
                    exc.__class__.__name__,
                    client.buffered_count,
                    backoff,
                )
                backoff = min(config.max_backoff_seconds, max(config.polling_interval_seconds, backoff * 2))

            if once:
                return 0

            # Sleep in 1s slices for responsive Ctrl+C shutdown and low CPU usage
            elapsed = 0
            while not stop and elapsed < backoff:
                time.sleep(1)
                elapsed += 1
    finally:
        client.close()
    return 0
