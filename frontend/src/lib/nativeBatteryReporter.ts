import { Capacitor } from "@capacitor/core";
import { Device } from "@capacitor/device";
import { useEffect } from "react";
import { API_BASE } from "./api";

export const NATIVE_DEVICE_KEY_STORAGE = "chargewise_native_device_key";
const API_ORIGIN = API_BASE || window.location.origin;
const REPORT_INTERVAL_MS = 30_000;
let reportInFlight = false;

interface BrowserBatteryManager {
  level: number;
  charging: boolean;
}

interface NavigatorWithBattery extends Navigator {
  getBattery?: () => Promise<BrowserBatteryManager>;
}

export function hasBrowserBatteryAccess(): boolean {
  return typeof (navigator as NavigatorWithBattery).getBattery === "function";
}

export function saveNativeDeviceKey(key: string): void {
  localStorage.setItem(NATIVE_DEVICE_KEY_STORAGE, key);
}

export function getNativeDeviceKey(): string | null {
  try {
    return localStorage.getItem(NATIVE_DEVICE_KEY_STORAGE);
  } catch {
    return null;
  }
}

export async function reportNativeBatteryOnce(deviceKey: string): Promise<boolean> {
  if (document.visibilityState === "hidden") return false;
  if (reportInFlight) return true;

  reportInFlight = true;
  try {
    let batteryLevel: number | null | undefined;
    let isCharging: boolean;
    let osPlatform: string;
    let agentVersion: string;

    if (Capacitor.isNativePlatform()) {
      const [battery, device] = await Promise.all([
        Device.getBatteryInfo(),
        Device.getInfo(),
      ]);
      batteryLevel = battery.batteryLevel;
      isCharging = Boolean(battery.isCharging);
      osPlatform = `${device.platform} (ChargeWise mobile app)`;
      agentVersion = "capacitor-mobile-1.0";
    } else {
      const getBattery = (navigator as NavigatorWithBattery).getBattery;
      if (!getBattery) return false;
      const battery = await getBattery.call(navigator);
      batteryLevel = battery.level;
      isCharging = battery.charging;
      osPlatform = `${navigator.platform || "Web"} (Browser Battery API)`;
      agentVersion = "web-battery-api-1.0";
    }

    if (typeof batteryLevel !== "number" || !Number.isFinite(batteryLevel) || batteryLevel < 0) return false;

    const response = await fetch(`${API_ORIGIN}/api/battery/readings`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Device-Key": deviceKey,
      },
      body: JSON.stringify({
        battery_percentage: Math.round(batteryLevel * 1000) / 10,
        is_charging: isCharging,
        power_plugged: isCharging,
        fully_charged: batteryLevel >= 1 && isCharging,
        os_platform: osPlatform,
        agent_version: agentVersion,
      }),
    });
    return response.ok;
  } catch {
    return false;
  } finally {
    reportInFlight = false;
  }
}

/** Sends genuine native or browser battery readings while ChargeWise is in the foreground. */
export function NativeBatteryReporter() {
  useEffect(() => {
    if (!Capacitor.isNativePlatform() && !hasBrowserBatteryAccess()) return;

    let stopped = false;
    const report = async () => {
      if (stopped || document.visibilityState === "hidden") return;
      const deviceKey = getNativeDeviceKey();
      if (!deviceKey) return;
      await reportNativeBatteryOnce(deviceKey);
    };

    const onVisible = () => {
      if (document.visibilityState === "visible") void report();
    };
    const interval = window.setInterval(() => void report(), REPORT_INTERVAL_MS);
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    void report();

    return () => {
      stopped = true;
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
    };
  }, []);

  return null;
}
