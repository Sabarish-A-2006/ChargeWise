from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from chargewise_agent.battery import BatterySnapshot, UnsupportedPlatformError, read_battery_snapshot


class TestChargeWiseAgent(unittest.TestCase):
    def test_snapshot_omits_none_metrics(self):
        snap = BatterySnapshot(
            battery_percentage=68.5,
            is_charging=True,
            power_plugged=True,
            recorded_at="2026-12-29T12:00:00+00:00",
            os_platform="Darwin 24.0",
            temperature_c=None,
            battery_health_pct=None,
        )
        payload = snap.to_payload()
        self.assertEqual(payload["battery_percentage"], 68.5)
        self.assertNotIn("temperature_c", payload)
        self.assertNotIn("battery_health_pct", payload)

    @patch("chargewise_agent.battery.platform.system", return_value="Solaris")
    def test_unsupported_os_raises_clear_error(self, _mock_sys):
        with self.assertRaises(UnsupportedPlatformError):
            read_battery_snapshot()

    @patch("chargewise_agent.battery.platform.system", return_value="Darwin")
    @patch("chargewise_agent.battery._read_macos_identity", return_value={"device_name": "Test MacBook Air", "model_name": "MacBookAir10,1", "os_platform": "macOS 27.2.1"})
    @patch("chargewise_agent.battery._read_macos_system_profiler", return_value={"battery_condition": "Normal", "battery_health_pct": 90.0})
    @patch("chargewise_agent.battery._read_macos_pmset", return_value={"battery_percentage": 90.0, "power_plugged": False, "is_charging": False, "time_remaining_minutes": 700})
    @patch("chargewise_agent.battery._read_macos_ioreg", return_value={"cycle_count": 142, "voltage_mv": 12389.0, "amperage_ma": -328.0, "power_watts": -4.06})
    def test_macos_combines_real_metrics_only(self, _ioreg, _pmset, _sp, _ident, _sys):
        mock_psutil = MagicMock()
        mock_psutil.sensors_battery.return_value = None
        with patch.dict("sys.modules", {"psutil": mock_psutil}):
            snap = read_battery_snapshot()
        self.assertEqual(snap.battery_percentage, 90.0)
        self.assertFalse(snap.is_charging)
        self.assertIsNone(snap.temperature_c)
        self.assertEqual(snap.cycle_count, 142)
        self.assertEqual(snap.battery_health_pct, 90.0)
        self.assertEqual(snap.battery_condition, "Normal")
        self.assertEqual(snap.power_watts, -4.06)


if __name__ == "__main__":
    unittest.main()
