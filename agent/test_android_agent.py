from __future__ import annotations

import unittest

from chargewise_android import parse_termux_battery


class TestChargeWiseAndroidAgent(unittest.TestCase):
    def test_charging_payload_maps_real_termux_fields(self):
        raw = {
            "health": "GOOD",
            "percentage": 74,
            "plugged": "PLUGGED_AC",
            "status": "CHARGING",
            "temperature": 33.4,
            "current": 1850000,
        }
        payload = parse_termux_battery(raw)
        self.assertEqual(payload["battery_percentage"], 74.0)
        self.assertTrue(payload["is_charging"])
        self.assertTrue(payload["power_plugged"])
        self.assertFalse(payload["fully_charged"])
        self.assertEqual(payload["temperature_c"], 33.4)
        self.assertEqual(payload["battery_condition"], "Good")
        self.assertEqual(payload["amperage_ma"], 1850.0)
        self.assertEqual(payload["os_platform"], "Android (Termux)")

    def test_discharging_omits_unknown_fields(self):
        raw = {
            "health": "UNKNOWN",
            "percentage": 51,
            "plugged": "UNPLUGGED",
            "status": "DISCHARGING",
        }
        payload = parse_termux_battery(raw)
        self.assertFalse(payload["is_charging"])
        self.assertFalse(payload["power_plugged"])
        self.assertNotIn("temperature_c", payload)
        self.assertNotIn("battery_condition", payload)
        self.assertNotIn("amperage_ma", payload)

    def test_missing_percentage_raises(self):
        with self.assertRaises(ValueError):
            parse_termux_battery({"status": "DISCHARGING"})


if __name__ == "__main__":
    unittest.main()
