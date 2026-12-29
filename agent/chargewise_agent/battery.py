"""Cross-platform battery telemetry reader.

STRICT HONESTY RULE: Never fabricate battery percentage, health, cycle count,
condition, wattage, ETA, or temperature values. Return `None` for any metric
not genuinely exposed by the operating system.
"""
from __future__ import annotations

import json
import platform
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from chargewise_agent import __version__

_SP_CACHE: Dict[str, Any] = {"ts": 0.0, "data": {}}
_SP_CACHE_TTL_SEC = 60.0


def _signed_int64(val: Optional[int]) -> Optional[int]:
    """Convert AppleSmartBattery unsigned 64-bit two's-complement ints (e.g. Amperage) to signed ints."""
    if val is None:
        return None
    if val >= (1 << 63):
        return val - (1 << 64)
    return val


@dataclass
class BatterySnapshot:
    battery_percentage: float
    is_charging: bool
    power_plugged: bool
    recorded_at: str
    os_platform: str
    agent_version: str = __version__
    device_name: Optional[str] = None
    model_name: Optional[str] = None
    battery_chip: Optional[str] = None
    battery_condition: Optional[str] = None
    fully_charged: Optional[bool] = None
    temperature_c: Optional[float] = None
    battery_health_pct: Optional[float] = None
    cycle_count: Optional[int] = None
    design_capacity_mah: Optional[int] = None
    full_charge_capacity_mah: Optional[int] = None
    nominal_charge_capacity_mah: Optional[int] = None
    current_capacity_mah: Optional[int] = None
    voltage_mv: Optional[float] = None
    amperage_ma: Optional[float] = None
    power_watts: Optional[float] = None
    time_remaining_minutes: Optional[int] = None

    def to_payload(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


class UnsupportedPlatformError(RuntimeError):
    pass


class BatteryUnavailableError(RuntimeError):
    pass


def _read_macos_identity() -> Dict[str, Optional[str]]:
    info: Dict[str, Optional[str]] = {"device_name": None, "model_name": None, "os_platform": None}
    try:
        model = subprocess.run(["sysctl", "-n", "hw.model"], capture_output=True, text=True, timeout=3, check=False)
        if model.returncode == 0 and model.stdout.strip():
            info["model_name"] = model.stdout.strip()
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    try:
        ver = subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True, timeout=3, check=False)
        if ver.returncode == 0 and ver.stdout.strip():
            info["os_platform"] = f"macOS {ver.stdout.strip()}"
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    try:
        cname = subprocess.run(["scutil", "--get", "ComputerName"], capture_output=True, text=True, timeout=3, check=False)
        if cname.returncode == 0 and cname.stdout.strip():
            info["device_name"] = cname.stdout.strip()
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    return info


def _read_macos_system_profiler() -> Dict[str, Any]:
    """Read official Apple Battery Condition and Maximum Capacity (%) with 60s caching."""
    now = time.monotonic()
    if _SP_CACHE["data"] and (now - _SP_CACHE["ts"]) < _SP_CACHE_TTL_SEC:
        return dict(_SP_CACHE["data"])

    metrics: Dict[str, Any] = {}
    try:
        proc = subprocess.run(
            ["system_profiler", "SPPowerDataType"],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            text = proc.stdout
            cond = re.search(r"Condition:\s*(.+)", text)
            if cond:
                metrics["battery_condition"] = cond.group(1).strip()
            max_cap = re.search(r"Maximum Capacity:\s*(\d+(?:\.\d+)?)%", text)
            if max_cap:
                metrics["battery_health_pct"] = float(max_cap.group(1))
            cyc = re.search(r"Cycle Count:\s*(\d+)", text)
            if cyc:
                metrics["cycle_count"] = int(cyc.group(1))
            dev_name = re.search(r"Device Name:\s*(.+)", text)
            if dev_name:
                metrics["battery_chip"] = dev_name.group(1).strip()
            _SP_CACHE["ts"] = now
            _SP_CACHE["data"] = dict(metrics)
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    return metrics


def _read_macos_ioreg() -> Dict[str, Any]:
    """Extract real battery metrics on macOS via ioreg AppleSmartBattery."""
    metrics: Dict[str, Any] = {}
    try:
        proc = subprocess.run(
            ["ioreg", "-r", "-c", "AppleSmartBattery"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return metrics
        text = proc.stdout

        def _int_key(key: str) -> Optional[int]:
            # Top-level or nested inside BatteryData dictionary
            match = re.search(rf'"{key}"\s*=\s*(-?\d+)', text)
            return int(match.group(1)) if match else None

        def _bool_key(key: str) -> Optional[bool]:
            match = re.search(rf'"{key}"\s*=\s*(Yes|No|true|false)', text, re.IGNORECASE)
            if not match:
                return None
            return match.group(1).lower() in ("yes", "true")

        # Note: Apple Silicon M1/M2/M3 often omits "Temperature" in AppleSmartBattery.
        # Only report when genuinely present and within plausible centi-Kelvin range.
        raw_temp = _int_key("Temperature")
        if raw_temp is not None and 25000 <= raw_temp <= 36000:
            metrics["temperature_c"] = round((raw_temp / 100.0) - 273.15, 1)

        cycles = _int_key("CycleCount")
        if cycles is not None and cycles >= 0:
            metrics["cycle_count"] = cycles

        design_cap = _int_key("DesignCapacity")
        full_cap = _int_key("AppleRawMaxCapacity") or _int_key("FullChargeCapacity")
        nominal_cap = _int_key("NominalChargeCapacity")
        current_cap_mah = _int_key("AppleRawCurrentCapacity") or _int_key("RemainingCapacity")
        if design_cap and design_cap > 0:
            metrics["design_capacity_mah"] = design_cap
        if full_cap and full_cap > 0:
            metrics["full_charge_capacity_mah"] = full_cap
        if nominal_cap and nominal_cap > 0:
            metrics["nominal_charge_capacity_mah"] = nominal_cap
        if current_cap_mah is not None and current_cap_mah >= 0:
            metrics["current_capacity_mah"] = current_cap_mah
        if design_cap and full_cap and design_cap > 0 and full_cap > 0:
            # Used only as fallback when system_profiler doesn't expose official Maximum Capacity
            health_ratio = ((nominal_cap or full_cap) / design_cap) * 100.0
            if 1.0 <= health_ratio <= 120.0:
                metrics["raw_health_pct"] = round(min(100.0, health_ratio), 1)

        voltage = _int_key("Voltage") or _int_key("AppleRawBatteryVoltage")
        if voltage is not None and voltage > 0:
            metrics["voltage_mv"] = float(voltage)

        # Prefer Amperage, fall back to InstantAmperage; fix unsigned 64-bit wraparound
        amperage_raw = _signed_int64(_int_key("Amperage"))
        if amperage_raw is None:
            amperage_raw = _signed_int64(_int_key("InstantAmperage"))
        if amperage_raw is not None and abs(amperage_raw) < 50000:
            metrics["amperage_ma"] = float(amperage_raw)

        if "voltage_mv" in metrics and "amperage_ma" in metrics:
            # Real instantaneous power P = V * I
            metrics["power_watts"] = round((metrics["voltage_mv"] * metrics["amperage_ma"]) / 1_000_000.0, 2)

        is_charging = _bool_key("IsCharging")
        ext_conn = _bool_key("ExternalConnected")
        fully_charged = _bool_key("FullyCharged")
        if is_charging is not None:
            metrics["is_charging"] = is_charging
        if ext_conn is not None:
            metrics["power_plugged"] = ext_conn
        if fully_charged is not None:
            metrics["fully_charged"] = fully_charged

        # 65535 is Apple's sentinel meaning "calculating / not applicable"
        avg_full = _int_key("AvgTimeToFull")
        avg_empty = _int_key("AvgTimeToEmpty")
        time_rem = _int_key("TimeRemaining")
        if is_charging and avg_full is not None and 0 < avg_full < 65000:
            metrics["time_remaining_minutes"] = avg_full
        elif not is_charging and avg_empty is not None and 0 < avg_empty < 65000:
            metrics["time_remaining_minutes"] = avg_empty
        elif time_rem is not None and 0 < time_rem < 65000:
            metrics["time_remaining_minutes"] = time_rem

        cur_cap = _int_key("CurrentCapacity")
        max_cap = _int_key("MaxCapacity")
        if cur_cap is not None and max_cap and max_cap > 0:
            metrics["battery_percentage"] = round(min(100.0, max(0.0, (cur_cap / max_cap) * 100.0)), 1)

        dev_match = re.search(r'"DeviceName"\s*=\s*"([^"]+)"', text)
        if dev_match:
            metrics["battery_chip"] = dev_match.group(1)
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    return metrics


def _read_macos_pmset() -> Dict[str, Any]:
    """Parse `pmset -g batt` for percentage, AC/charging status, and remaining time on macOS."""
    metrics: Dict[str, Any] = {}
    try:
        proc = subprocess.run(
            ["pmset", "-g", "batt"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return metrics
        out = proc.stdout
        metrics["power_plugged"] = "AC Power" in out
        pct_match = re.search(r"(\d{1,3})%", out)
        if pct_match:
            metrics["battery_percentage"] = float(min(100, max(0, int(pct_match.group(1)))))
        lower = out.lower()
        if "discharging" in lower or "not charging" in lower:
            metrics["is_charging"] = False
        elif "charging" in lower:
            metrics["is_charging"] = True
        elif "charged" in lower:
            metrics["is_charging"] = False
            metrics["fully_charged"] = True
        tm = re.search(r"(\d+):(\d+)\s+remaining", lower)
        if tm:
            metrics["time_remaining_minutes"] = int(tm.group(1)) * 60 + int(tm.group(2))
    except (FileNotFoundError, subprocess.SubprocessError, OSError):
        pass
    return metrics


def _read_windows_extras() -> Dict[str, Any]:
    """Read optional Windows battery metrics via PowerShell CIM when available."""
    metrics: Dict[str, Any] = {}
    try:
        script = (
            "$b = Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "$f = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "$c = Get-CimInstance -Namespace root/wmi -ClassName BatteryCycleCount -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "@{design=$b.DesignedCapacity; full=$f.FullChargedCapacity; cycles=$c.CycleCount} | ConvertTo-Json -Compress"
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip().startswith("{"):
            data = json.loads(proc.stdout.strip())
            design = data.get("design")
            full = data.get("full")
            cycles = data.get("cycles")
            if isinstance(design, (int, float)) and isinstance(full, (int, float)) and design > 0 and full > 0:
                metrics["battery_health_pct"] = round(min(100.0, (full / design) * 100.0), 1)
                metrics["design_capacity_mah"] = int(design)
                metrics["full_charge_capacity_mah"] = int(full)
            if isinstance(cycles, int) and cycles >= 0:
                metrics["cycle_count"] = cycles
    except (FileNotFoundError, subprocess.SubprocessError, OSError, ValueError):
        pass
    return metrics


def read_battery_snapshot() -> BatterySnapshot:
    system = platform.system()
    os_label = f"{system} {platform.release()}".strip()
    now_iso = datetime.now(timezone.utc).isoformat()

    if system not in ("Windows", "Darwin", "Linux"):
        raise UnsupportedPlatformError(
            f"Operating system '{system}' is not yet supported by ChargeWise Agent. "
            "Supported desktop platforms: Windows, macOS, and Linux (where psutil exposes a battery)."
        )

    psutil_batt = None
    try:
        import psutil  # type: ignore

        psutil_batt = psutil.sensors_battery()
    except ImportError:
        psutil_batt = None

    pct: Optional[float] = None
    power_plugged: Optional[bool] = None
    is_charging: Optional[bool] = None
    fully_charged: Optional[bool] = None
    temp_c: Optional[float] = None
    health_pct: Optional[float] = None
    cycle_count: Optional[int] = None
    condition: Optional[str] = None
    battery_chip: Optional[str] = None
    device_name: Optional[str] = platform.node() or None
    model_name: Optional[str] = None
    design_mah: Optional[int] = None
    full_mah: Optional[int] = None
    nominal_mah: Optional[int] = None
    current_mah: Optional[int] = None
    voltage_mv: Optional[float] = None
    amperage_ma: Optional[float] = None
    power_watts: Optional[float] = None
    time_remaining_min: Optional[int] = None

    if psutil_batt is not None:
        pct = round(float(max(0.0, min(100.0, psutil_batt.percent))), 1)
        power_plugged = bool(psutil_batt.power_plugged)
        is_charging = bool(psutil_batt.power_plugged and pct < 99.5)
        if psutil_batt.secsleft and psutil_batt.secsleft > 0:
            time_remaining_min = int(psutil_batt.secsleft // 60)

    if system == "Darwin":
        ident = _read_macos_identity()
        pmset_data = _read_macos_pmset()
        ioreg_data = _read_macos_ioreg()
        sp_data = _read_macos_system_profiler()

        if ident["os_platform"]:
            os_label = ident["os_platform"]
        if ident["device_name"]:
            device_name = ident["device_name"]
        model_name = ident["model_name"]

        if pct is None:
            pct = ioreg_data.get("battery_percentage", pmset_data.get("battery_percentage"))
        if power_plugged is None:
            power_plugged = ioreg_data.get("power_plugged", pmset_data.get("power_plugged"))
        if "is_charging" in ioreg_data:
            is_charging = ioreg_data["is_charging"]
        elif "is_charging" in pmset_data:
            is_charging = pmset_data["is_charging"]
        fully_charged = ioreg_data.get("fully_charged", pmset_data.get("fully_charged"))
        temp_c = ioreg_data.get("temperature_c")
        # Prefer Apple's official Maximum Capacity (%) from system_profiler
        health_pct = sp_data.get("battery_health_pct", ioreg_data.get("raw_health_pct"))
        cycle_count = ioreg_data.get("cycle_count", sp_data.get("cycle_count"))
        condition = sp_data.get("battery_condition")
        battery_chip = sp_data.get("battery_chip") or ioreg_data.get("battery_chip")
        design_mah = ioreg_data.get("design_capacity_mah")
        full_mah = ioreg_data.get("full_charge_capacity_mah")
        nominal_mah = ioreg_data.get("nominal_charge_capacity_mah")
        current_mah = ioreg_data.get("current_capacity_mah")
        voltage_mv = ioreg_data.get("voltage_mv")
        amperage_ma = ioreg_data.get("amperage_ma")
        power_watts = ioreg_data.get("power_watts")
        time_remaining_min = pmset_data.get("time_remaining_minutes", ioreg_data.get("time_remaining_minutes"))

    elif system == "Windows":
        if psutil_batt is None:
            raise BatteryUnavailableError(
                "No battery detected via psutil on Windows. Ensure this device has an accessible battery."
            )
        win_extras = _read_windows_extras()
        health_pct = win_extras.get("battery_health_pct")
        cycle_count = win_extras.get("cycle_count")
        design_mah = win_extras.get("design_capacity_mah")
        full_mah = win_extras.get("full_charge_capacity_mah")

    elif system == "Linux":
        if psutil_batt is None:
            raise BatteryUnavailableError(
                "No battery interface detected on Linux (missing /sys/class/power_supply/BAT*)."
            )

    if pct is None or power_plugged is None:
        raise BatteryUnavailableError(
            f"Unable to read battery telemetry on {os_label}. "
            "Desktop PCs without a battery or restricted sandboxes do not expose battery metrics."
        )

    if is_charging is None:
        is_charging = bool(power_plugged and pct < 99.5)

    return BatterySnapshot(
        battery_percentage=pct,
        is_charging=is_charging,
        power_plugged=power_plugged,
        recorded_at=now_iso,
        os_platform=os_label,
        device_name=device_name,
        model_name=model_name,
        battery_chip=battery_chip,
        battery_condition=condition,
        fully_charged=fully_charged,
        temperature_c=temp_c,
        battery_health_pct=health_pct,
        cycle_count=cycle_count,
        design_capacity_mah=design_mah,
        full_charge_capacity_mah=full_mah,
        nominal_charge_capacity_mah=nominal_mah,
        current_capacity_mah=current_mah,
        voltage_mv=voltage_mv,
        amperage_ma=amperage_ma,
        power_watts=power_watts,
        time_remaining_minutes=time_remaining_min,
    )
