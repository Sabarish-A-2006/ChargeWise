#!/usr/bin/env python3
"""ChargeWise AI — Lightweight Android Battery Agent (Termux:API).

Uses ONLY the Python standard library (zero pip dependencies required) so it runs
straight out of the box in Termux on Android:

  pkg install python termux-api
  python chargewise_android.py --api-url http://192.168.1.5:8000 --key cw_YOUR_KEY

Strictly honest: only sends fields actually returned by `termux-battery-status`.
Buffers readings locally when away from home Wi-Fi and flushes on reconnect.
"""
from __future__ import annotations

import argparse
import json
import logging
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, Optional

logger = logging.getLogger("chargewise_android")

AGENT_VERSION = "android-termux-1.0"


def parse_termux_battery(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Convert `termux-battery-status` JSON into ChargeWise `/api/battery/readings` payload."""
    pct_raw = raw.get("percentage")
    if pct_raw is None:
        raise ValueError("termux-battery-status output missing 'percentage' field.")
    pct = max(0.0, min(100.0, float(pct_raw)))

    plugged_raw = str(raw.get("plugged") or "").upper()
    power_plugged = plugged_raw.startswith("PLUGGED_")

    status_raw = str(raw.get("status") or "").upper()
    is_charging = status_raw == "CHARGING"
    fully_charged = status_raw == "FULL"

    payload: Dict[str, Any] = {
        "battery_percentage": round(pct, 1),
        "is_charging": is_charging,
        "power_plugged": power_plugged,
        "fully_charged": fully_charged,
        "os_platform": "Android (Termux)",
        "agent_version": AGENT_VERSION,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }

    temp_raw = raw.get("temperature")
    if isinstance(temp_raw, (int, float)) and -20.0 <= float(temp_raw) <= 100.0:
        payload["temperature_c"] = round(float(temp_raw), 1)

    health_raw = raw.get("health")
    if isinstance(health_raw, str) and health_raw.strip() and health_raw.upper() != "UNKNOWN":
        payload["battery_condition"] = health_raw.strip().title()

    # Termux reports current in microamperes (uA) on supported Android devices
    current_ua = raw.get("current")
    if isinstance(current_ua, (int, float)) and abs(float(current_ua)) < 50_000_000:
        payload["amperage_ma"] = round(float(current_ua) / 1000.0, 1)

    return payload


def read_termux_battery() -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            ["termux-battery-status"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Command 'termux-battery-status' not found. Install the Termux:API app from F-Droid/Play Store "
            "and run: pkg install termux-api"
        ) from exc
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"termux-battery-status failed: {proc.stderr.strip() or 'empty output'}")
    raw = json.loads(proc.stdout)
    return parse_termux_battery(raw)


def post_reading(api_url: str, device_key: str, payload: Dict[str, Any], timeout: float = 10.0) -> Dict[str, Any]:
    url = f"{api_url.rstrip('/')}/api/battery/readings"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Device-Key": device_key,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_android_agent(api_url: str, device_key: str, interval_seconds: int = 30, once: bool = False) -> int:
    if not device_key or not device_key.startswith("cw_"):
        logger.error("Provide a valid ChargeWise device key (--key cw_...).")
        return 2

    stop = False

    def _handle_stop(_sig, _frame):
        nonlocal stop
        logger.info("Stopping ChargeWise Android agent...")
        stop = True

    signal.signal(signal.SIGINT, _handle_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_stop)

    interval = max(10, min(600, interval_seconds))
    backoff = interval
    queue: Deque[Dict[str, Any]] = deque(maxlen=120)

    logger.info("ChargeWise Android agent started (server=%s, interval=%ds)", api_url, interval)
    while not stop:
        try:
            payload = read_termux_battery()
        except Exception as exc:
            logger.error("Battery read failed: %s", exc)
            if once:
                return 1
            time.sleep(interval)
            continue

        # Flush any buffered readings once home Wi-Fi returns
        while queue:
            try:
                post_reading(api_url, device_key, queue[0])
                queue.popleft()
            except Exception:
                break

        try:
            res = post_reading(api_url, device_key, payload)
            temp = f", temp={payload['temperature_c']}°C" if "temperature_c" in payload else ""
            eta = res.get("prediction_eta_minutes")
            eta_str = f", ETA={eta:.0f}m" if (eta and eta > 0) else ""
            logger.info(
                "Sent: %.1f%% | plugged=%s | charging=%s%s%s",
                payload["battery_percentage"],
                payload["power_plugged"],
                payload["is_charging"],
                temp,
                eta_str,
            )
            backoff = interval
        except urllib.error.HTTPError as exc:
            logger.error("Server rejected reading (HTTP %d)", exc.code)
            if exc.code in (401, 403):
                return 5
            queue.append(payload)
            backoff = min(300, max(interval, backoff * 2))
        except Exception as exc:
            queue.append(payload)
            logger.warning("Network unreachable (%s). Buffered=%d. Retrying in %ds.", exc.__class__.__name__, len(queue), backoff)
            backoff = min(300, max(interval, backoff * 2))

        if once:
            return 0

        elapsed = 0
        while not stop and elapsed < backoff:
            time.sleep(1)
            elapsed += 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="ChargeWise AI Android Battery Agent (Termux:API)")
    parser.add_argument("--api-url", required=False, help="Mac LAN API URL (e.g. http://192.168.1.5:8000)")
    parser.add_argument("--key", required=False, help="Device API key (cw_...)")
    parser.add_argument("--interval", type=int, default=30, help="Polling interval in seconds (default: 30)")
    parser.add_argument("--once", action="store_true", help="Send a single reading and exit")
    parser.add_argument("--inspect", action="store_true", help="Print real Android battery JSON without sending")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s")

    if args.inspect:
        try:
            print(json.dumps(read_termux_battery(), indent=2))
            sys.exit(0)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)

    if not args.api_url or not args.key:
        parser.error("--api-url and --key are required unless using --inspect")

    sys.exit(run_android_agent(args.api_url, args.key, interval_seconds=args.interval, once=args.once))


if __name__ == "__main__":
    main()
