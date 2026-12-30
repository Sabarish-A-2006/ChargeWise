import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Capacitor } from "@capacitor/core";
import { Device as NativeDevice } from "@capacitor/device";
import { QRCodeSVG } from "qrcode.react";
import {
  Activity,
  Check,
  Copy,
  KeyRound,
  Laptop,
  PlugZap,
  Plus,
  QrCode,
  RefreshCw,
  Shield,
  Smartphone,
  Terminal,
  Trash2,
  Wifi,
} from "lucide-react";
import { useLive } from "../contexts/LiveContext";
import { API_BASE, apiFetch } from "../lib/api";
import type {
  Device,
  DeviceCreatedResponse,
  DeviceType,
  NetworkInfo,
  PairingTokenResponse,
} from "../lib/types";
import { DeviceCard } from "../components/battery/DeviceCard";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState, Skeleton, Toggle } from "../components/ui/Feedback";
import { Input, Select } from "../components/ui/Input";
import { Modal } from "../components/ui/Modal";
import {
  hasBrowserBatteryAccess,
  getNativeDeviceKey,
  reportNativeBatteryOnce,
  saveNativeDeviceKey,
} from "../lib/nativeBatteryReporter";

type SetupTab = "iphone" | "android" | "desktop";

function CopyBlock({
  label,
  value,
  onCopy,
  copiedKey,
  id,
  accentClass = "text-[var(--cw-accent)]",
}: {
  label: string;
  value: string;
  onCopy: (text: string, id: string) => void;
  copiedKey: string | null;
  id: string;
  accentClass?: string;
}) {
  return (
    <div className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)] p-3">
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-[var(--cw-text-secondary)]">{label}</span>
        <button
          type="button"
          onClick={() => onCopy(value, id)}
          className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium text-[var(--cw-text-secondary)] hover:bg-[var(--cw-surface-hover)] hover:text-[var(--cw-text)]"
        >
          {copiedKey === id ? <Check className="h-3 w-3 text-[var(--cw-accent)]" /> : <Copy className="h-3 w-3" />}
          {copiedKey === id ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className={`overflow-x-auto whitespace-pre-wrap break-all font-mono text-[11px] leading-relaxed ${accentClass}`}>
        {value}
      </pre>
    </div>
  );
}

export function DevicesPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { pushToast } = useLive();
  const autoConnectStarted = useRef(false);

  const [addOpen, setAddOpen] = useState(false);
  const [qrOpen, setQrOpen] = useState(false);
  const [setupModal, setSetupModal] = useState(false);
  const [setupTab, setSetupTab] = useState<SetupTab>("iphone");
  const [keyTab, setKeyTab] = useState<"iphone" | "android">("iphone");
  const [keyResult, setKeyResult] = useState<DeviceCreatedResponse | null>(null);
  const [permDevice, setPermDevice] = useState<Device | null>(null);
  const [pairingData, setPairingData] = useState<PairingTokenResponse | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Add device form state
  const [name, setName] = useState("");
  const [deviceType, setDeviceType] = useState<DeviceType>("laptop");
  const [targetPct, setTargetPct] = useState(80);
  const [intervalSec, setIntervalSec] = useState(30);
  const [modelName, setModelName] = useState("");

  const { data: devices = [], isLoading } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const { data: networkInfo } = useQuery({
    queryKey: ["network-info"],
    queryFn: () => apiFetch<NetworkInfo>("/api/system/network-info"),
    staleTime: 60_000,
  });

  const apiBase = networkInfo?.api_url || window.location.origin;
  const readingsEndpoint = networkInfo?.readings_endpoint || `${apiBase}/api/battery/readings`;
  const webUrl = networkInfo?.web_url || window.location.origin;

  const hasLocalHost = devices.some((d) => d.is_local_host);

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<DeviceCreatedResponse>("/api/devices", {
        method: "POST",
        body: JSON.stringify({
          name,
          device_type: deviceType,
          target_percentage: targetPct,
          polling_interval_seconds: intervalSec,
          model_name: modelName || undefined,
        }),
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["devices"] });
      queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
      setAddOpen(false);
      setKeyTab("iphone");
      setKeyResult(res);
      setName("");
      setModelName("");
      pushToast(
        "Device registered",
        res.device.device_type === "smartphone" || res.device.device_type === "tablet"
          ? "Copy your one-time API key to finish iPhone or Android setup."
          : "Copy your one-time API key to configure the desktop agent.",
        "success",
      );
    },
    onError: (err) => pushToast("Registration failed", err instanceof Error ? err.message : "Error", "danger"),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/devices/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries();
      pushToast("Device removed", "Device and its telemetry history were deleted.", "info");
    },
  });

  const rotateMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch<DeviceCreatedResponse>(`/api/devices/${id}/rotate-key`, { method: "POST" }),
    onSuccess: (res) => {
      setKeyTab("iphone");
      setKeyResult(res);
      pushToast("API key rotated", "Previous keys were revoked immediately.", "success");
    },
  });

  const updatePermMutation = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: Partial<Device> }) =>
      apiFetch<Device>(`/api/devices/${id}`, { method: "PATCH", body: JSON.stringify(patch) }),
    onSuccess: (updated) => {
      setPermDevice(updated);
      queryClient.invalidateQueries({ queryKey: ["devices"] });
      pushToast("Permissions updated", `Saved settings for ${updated.name}.`, "success");
    },
  });

  const pairingMutation = useMutation({
    mutationFn: () =>
      apiFetch<PairingTokenResponse>("/api/devices/pairing-tokens", {
        method: "POST",
        body: JSON.stringify({ suggested_name: name || "Paired Device", suggested_type: deviceType }),
      }),
    onSuccess: (res) => {
      setPairingData(res);
      setQrOpen(true);
    },
  });

  const connectLocalMutation = useMutation({
    mutationFn: () => apiFetch<Device>("/api/devices/connect-local", { method: "POST" }),
    onSuccess: (dev) => {
      queryClient.invalidateQueries();
      pushToast("Connected to this device", `Reading genuine telemetry from ${dev.name}.`, "success");
    },
    onError: (err) => {
      const message = err instanceof Error ? err.message : "Error";
      if (message.includes("No accessible hardware battery detected")) {
        pushToast(
          "Could not read this device",
          "The server cannot access this device's battery. Use the installed ChargeWise app on a phone, or run the desktop agent on this laptop.",
          "warning",
        );
        return;
      }
      pushToast("Connection failed", message, "danger");
    },
  });

  const connectDeviceMutation = useMutation({
    mutationFn: async () => {
      const native = Capacitor.isNativePlatform();
      if (!native && !hasBrowserBatteryAccess()) {
        const mobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
          (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        throw new Error(
          mobile
            ? "This mobile browser does not expose battery readings. Install and open the ChargeWise mobile app to connect this phone."
            : "This browser does not expose battery readings. Run the ChargeWise desktop agent on this laptop to connect it.",
        );
      }

      const existingKey = getNativeDeviceKey();
      if (existingKey) {
        const sent = await reportNativeBatteryOnce(existingKey);
        if (!sent) {
          throw new Error("ChargeWise could not send a reading with this device's saved key. Check the connection and try again.");
        }
        return { deviceName: "this device", created: false, sent: true };
      }

      const info = native ? await NativeDevice.getInfo() : null;
      const userAgent = navigator.userAgent;
      const isMobile = /Android|iPhone|iPad|iPod/i.test(userAgent) ||
        (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
      const deviceType: DeviceType = native || isMobile ? "smartphone" : "laptop";
      const defaultName = native
        ? info?.platform === "ios" ? "My iPhone" : "My Android phone"
        : isMobile
          ? /Android/i.test(userAgent) ? "My Android phone" : "My iPhone"
          : "My Laptop";
      const created = await apiFetch<DeviceCreatedResponse>("/api/devices", {
        method: "POST",
        body: JSON.stringify({
          name: info?.name || defaultName,
          device_type: deviceType,
          target_percentage: 80,
          polling_interval_seconds: 30,
          model_name: info?.model || undefined,
        }),
      });
      saveNativeDeviceKey(created.api_key);
      const sent = await reportNativeBatteryOnce(created.api_key);
      return { deviceName: created.device.name, created: true, sent };
    },
    onSuccess: async (result) => {
      queryClient.invalidateQueries({ queryKey: ["devices"] });
      queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
      pushToast(
        result.created ? "Device connected" : "Connection checked",
        result.sent
          ? `Live battery readings are now sending from ${result.deviceName}.`
          : "The device is registered. ChargeWise will retry while the app is open.",
        result.sent ? "success" : "warning",
      );
    },
    onError: (err) => pushToast("Could not connect this device", err instanceof Error ? err.message : "Error", "warning"),
  });

  const copyText = async (text: string, id: string) => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const field = document.createElement("textarea");
        field.value = text;
        field.setAttribute("readonly", "");
        field.style.position = "fixed";
        field.style.opacity = "0";
        document.body.appendChild(field);
        field.focus();
        field.select();
        field.setSelectionRange(0, field.value.length);
        const copied = document.execCommand("copy");
        field.remove();
        if (!copied) throw new Error("Clipboard access is unavailable.");
      }
      setCopiedKey(id);
      setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      pushToast("Could not copy", "Select and copy the text manually.", "warning");
    }
  };

  const openSetup = (tab: SetupTab) => {
    setSetupTab(tab);
    setSetupModal(true);
  };

  const isNativeApp = Capacitor.isNativePlatform();
  const isMobileBrowser = !isNativeApp && (
    /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1)
  );
  const isLoopbackOrigin = ["localhost", "127.0.0.1", "::1", "[::1]"].includes(window.location.hostname);
  const connectThisDevice = () => {
    if (isNativeApp || hasBrowserBatteryAccess()) {
      connectDeviceMutation.mutate();
    } else if (!API_BASE && !isMobileBrowser && isLoopbackOrigin) {
      connectLocalMutation.mutate();
    } else {
      connectDeviceMutation.mutate();
    }
  };
  const connectLabel = isNativeApp ? "Connect This Phone" : "Connect This Device";
  const connectPending = connectDeviceMutation.isPending || connectLocalMutation.isPending;
  const showConnectAction = isNativeApp || isMobileBrowser || Boolean(API_BASE) || !hasLocalHost;

  useEffect(() => {
    if (searchParams.get("connect") !== "1" || autoConnectStarted.current) return;
    autoConnectStarted.current = true;
    setSearchParams((current) => {
      const next = new URLSearchParams(current);
      next.delete("connect");
      return next;
    }, { replace: true });
    connectThisDevice();
  }, [searchParams, setSearchParams]);

  const submitAdd = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    createMutation.mutate();
  };

  const iosJsonBody = JSON.stringify(
    {
      battery_percentage: "<Battery Level>",
      is_charging: "<Is Charging>",
      power_plugged: "<Is Charging>",
      os_platform: "iOS (Shortcuts)",
      agent_version: "ios-shortcuts-1.0",
    },
    null,
    2,
  );

  const androidCmd = (key: string) =>
    `python chargewise_android.py --api-url ${apiBase} --key ${key} --interval 30`;

  const taskerJsonBody = JSON.stringify(
    {
      battery_percentage: "%BATT",
      is_charging: true,
      power_plugged: true,
      os_platform: "Android (Tasker)",
      agent_version: "android-tasker-1.0",
    },
    null,
    2,
  );

  const keyIsMobile =
    keyResult?.device.device_type === "smartphone" || keyResult?.device.device_type === "tablet";

  return (
    <div className="space-y-4 sm:space-y-6">
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end sm:justify-between sm:gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">Device Management</h1>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">{isNativeApp
            ? "Monitor this phone's real battery and charging state."
            : isMobileBrowser
              ? "Connect this phone when its browser or installed app can report real battery readings."
              : API_BASE
                ? "Connect this computer from a browser that exposes battery readings, or manage paired devices."
                : "Monitor the laptop running the local backend, or pair remote devices."}</p>
        </div>
        <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:flex-wrap sm:items-center">
          <Button variant="secondary" size="sm" onClick={() => openSetup("iphone")}>
            <Smartphone className="h-4 w-4" /> Phone Setup (iOS &amp; Android)
          </Button>
          <Button variant="ghost" size="sm" onClick={() => openSetup("desktop")}>
            <Terminal className="h-4 w-4" /> Agent Setup
          </Button>
          <Button variant="secondary" size="sm" onClick={() => pairingMutation.mutate()} loading={pairingMutation.isPending}>
            <QrCode className="h-4 w-4" /> QR Pair
          </Button>
          {showConnectAction && (
            <Button variant="secondary" size="sm" onClick={connectThisDevice} loading={connectPending}>
              {isNativeApp || isMobileBrowser ? <Smartphone className="h-4 w-4" /> : <PlugZap className="h-4 w-4" />}
              {connectLabel}
            </Button>
          )}
          <Button className="col-span-2 w-full sm:col-span-1 sm:w-auto" size="sm" onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Register Device
          </Button>
        </div>
      </div>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-52" />)}
        </div>
      ) : devices.length === 0 ? (
        <EmptyState
          icon={<Laptop className="h-6 w-6" />}
          title="No devices connected"
          description={isNativeApp
            ? "Connect this phone to start sending its real battery readings while ChargeWise is open."
            : isMobileBrowser
              ? "Connect This Device checks this phone directly. If the browser blocks battery access, use the installed ChargeWise app."
              : API_BASE
                ? "The hosted server cannot read your laptop battery. Connect automatically from a supported browser or install the desktop agent."
                : "Connect This Device reads the battery on the laptop running the local FastAPI server. Use Agent Setup for remote devices."}
          action={
            <div className="flex flex-wrap justify-center gap-2.5">
              <Button onClick={connectThisDevice} loading={connectPending}>
                {isNativeApp || isMobileBrowser ? <Smartphone className="h-4 w-4" /> : <PlugZap className="h-4 w-4" />}
                {connectLabel}
              </Button>
              <Button variant="secondary" onClick={() => { setDeviceType("smartphone"); setAddOpen(true); }}>
                <Smartphone className="h-4 w-4" /> Add Phone
              </Button>
            </div>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {devices.map((d) => (
            <DeviceCard
              key={d.id}
              device={d}
              onClick={() => navigate(`/monitor?device=${d.id}`)}
              actions={
                <>
                  {(d.device_type === "smartphone" || d.device_type === "tablet") && (
                    <Button
                      size="icon"
                      variant="ghost"
                      title="Phone setup guide"
                      onClick={() => openSetup(d.os_platform?.toLowerCase().includes("android") ? "android" : "iphone")}
                    >
                      <Smartphone className="h-3.5 w-3.5" />
                    </Button>
                  )}
                  <Button
                    size="icon"
                    variant="ghost"
                    title="Permissions & target"
                    onClick={() => setPermDevice(d)}
                  >
                    <Shield className="h-3.5 w-3.5" />
                  </Button>
                  {!d.is_demo && (
                    <Button
                      size="icon"
                      variant="ghost"
                      title="Rotate API key"
                      onClick={() => rotateMutation.mutate(d.id)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                    </Button>
                  )}
                  <Button
                    size="icon"
                    variant="ghost"
                    title="Open live monitor"
                    onClick={() => navigate(`/monitor?device=${d.id}`)}
                  >
                    <Activity className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="icon"
                    variant="ghost"
                    title="Delete device"
                    className="hover:text-[var(--cw-danger)]"
                    onClick={() => {
                      if (window.confirm(`Remove "${d.name}" and all its recorded history?`)) {
                        deleteMutation.mutate(d.id);
                      }
                    }}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </>
              }
            />
          ))}
        </div>
      )}

      {/* Register Device Modal */}
      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Register New Device"
        subtitle="Generates a one-time X-Device-Key for your iPhone, Android phone, or desktop Python agent."
      >
        <form onSubmit={submitAdd} className="space-y-4">
          <Input
            id="dev-name"
            label="Device Name"
            placeholder="e.g. My iPhone or Pixel 9"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <div className="grid grid-cols-2 gap-3">
            <Select id="dev-type" label="Device Type" value={deviceType} onChange={(e) => setDeviceType(e.target.value as DeviceType)}>
              <option value="laptop">Laptop</option>
              <option value="smartphone">Smartphone</option>
              <option value="tablet">Tablet</option>
              <option value="wearable">Wearable</option>
              <option value="other">Other</option>
            </Select>
            <Input
              id="dev-model"
              label="Model (optional)"
              placeholder="e.g. iPhone 15 or Pixel 9"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Input
              id="dev-target"
              label="Target Battery (%)"
              type="number"
              min={50}
              max={100}
              value={targetPct}
              onChange={(e) => setTargetPct(Number(e.target.value))}
            />
            <Input
              id="dev-poll"
              label="Polling Interval (sec)"
              type="number"
              min={5}
              max={600}
              value={intervalSec}
              onChange={(e) => setIntervalSec(Number(e.target.value))}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button type="submit" loading={createMutation.isPending}>Register &amp; Generate Key</Button>
          </div>
        </form>
      </Modal>

      {/* One-Time API Key Display Modal */}
      <Modal
        open={Boolean(keyResult)}
        onClose={() => setKeyResult(null)}
        title="Device API Key Ready"
        subtitle="Store this secret securely — ChargeWise stores only its SHA-256 HMAC hash."
        maxWidth="max-w-xl"
      >
        {keyResult && (
          <div className="space-y-4">
            <div className="rounded-xl border border-[var(--cw-warning)]/35 bg-[var(--cw-warning-soft)] p-3 text-xs text-[var(--cw-warning)]">
              {keyResult.note}
            </div>
            <div className="flex items-center gap-2 rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] p-3">
              <KeyRound className="h-4 w-4 shrink-0 text-[var(--cw-accent)]" />
              <code className="flex-1 truncate font-mono text-xs text-[var(--cw-text)]">
                {keyResult.api_key}
              </code>
              <Button size="sm" variant="secondary" onClick={() => copyText(keyResult.api_key, "api-key")}>
                {copiedKey === "api-key" ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedKey === "api-key" ? "Copied" : "Copy"}
              </Button>
            </div>

            {keyIsMobile ? (
              <div className="space-y-3">
                {Capacitor.isNativePlatform() && (
                  <div className="space-y-2 rounded-xl border border-[var(--cw-accent)]/30 bg-[var(--cw-bg-secondary)] p-3">
                    <p className="text-xs leading-relaxed text-[var(--cw-text-secondary)]">
                      Save this key in ChargeWise to send this phone&apos;s battery level and charging state while the app is open.
                    </p>
                    <Button
                      className="w-full"
                      onClick={() => {
                        saveNativeDeviceKey(keyResult.api_key);
                        setKeyResult(null);
                        pushToast("Phone monitoring enabled", "ChargeWise will send battery readings while this app is open.", "success");
                      }}
                    >
                      <Smartphone className="h-4 w-4" /> Monitor This Phone
                    </Button>
                  </div>
                )}
                <div className="flex gap-1.5 rounded-xl bg-[var(--cw-bg-secondary)] p-1">
                  <button
                    type="button"
                    onClick={() => setKeyTab("iphone")}
                    className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      keyTab === "iphone"
                        ? "bg-[var(--cw-accent)] text-[#080B10]"
                        : "text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)]"
                    }`}
                  >
                    iPhone (Shortcuts)
                  </button>
                  <button
                    type="button"
                    onClick={() => setKeyTab("android")}
                    className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      keyTab === "android"
                        ? "bg-[var(--cw-accent)] text-[#080B10]"
                        : "text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)]"
                    }`}
                  >
                    Android (Termux)
                  </button>
                </div>

                {keyTab === "iphone" ? (
                  <div className="space-y-2.5 text-xs text-[var(--cw-text-secondary)]">
                    <CopyBlock id="key-ios-url" label="POST URL (Same Wi-Fi)" value={readingsEndpoint} onCopy={copyText} copiedKey={copiedKey} />
                    <CopyBlock id="key-ios-header" label="HTTP Header: X-Device-Key" value={keyResult.api_key} onCopy={copyText} copiedKey={copiedKey} accentClass="text-[var(--cw-accent-2)]" />
                    <CopyBlock id="key-ios-body" label="JSON Body (map <Battery Level> & <Is Charging> tokens in Shortcuts)" value={iosJsonBody} onCopy={copyText} copiedKey={copiedKey} accentClass="text-[var(--cw-text)]" />
                  </div>
                ) : (
                  <div className="space-y-2.5 text-xs text-[var(--cw-text-secondary)]">
                    <CopyBlock id="key-and-cmd" label="Run in Termux on Android" value={androidCmd(keyResult.api_key)} onCopy={copyText} copiedKey={copiedKey} />
                    <p>Make sure <code className="font-mono">chargewise_android.py</code> is copied from the <code className="font-mono">agent/</code> folder and <code className="font-mono">Termux:API</code> is installed.</p>
                  </div>
                )}
              </div>
            ) : (
              <CopyBlock
                id="key-desktop-cmd"
                label="Start the Python desktop agent:"
                value={`python -m chargewise_agent --api-url ${apiBase} --key ${keyResult.api_key}`}
                onCopy={copyText}
                copiedKey={copiedKey}
              />
            )}

            <div className="flex flex-wrap items-center justify-between gap-2">
              {keyIsMobile && (
                <Button variant="ghost" size="sm" onClick={() => { setSetupTab(keyTab); setKeyResult(null); setSetupModal(true); }}>
                  Open Full Phone Setup Guide
                </Button>
              )}
              <Button className="ml-auto" onClick={() => setKeyResult(null)}>I&apos;ve Saved the Key</Button>
            </div>
          </div>
        )}
      </Modal>

      {/* QR Pairing Modal */}
      <Modal
        open={qrOpen}
        onClose={() => setQrOpen(false)}
        title="QR-Based Device Registration"
        subtitle="Expires in 15 minutes. Claim from the CLI agent or a companion app on the same Wi-Fi."
      >
        {pairingData && (
          <div className="flex flex-col items-center gap-4">
            <div className="rounded-2xl bg-white p-4 shadow-md">
              <QRCodeSVG value={pairingData.qr_payload} size={196} level="M" />
            </div>
            <CopyBlock
              id="qr-pair-cmd"
              label="Pair via CLI Agent"
              value={`python -m chargewise_agent --pair ${pairingData.pairing_token} --api-url ${apiBase}`}
              onCopy={copyText}
              copiedKey={copiedKey}
            />
            <Button variant="secondary" onClick={() => copyText(pairingData.pairing_token, "pair-tok")}>
              {copiedKey === "pair-tok" ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              {copiedKey === "pair-tok" ? "Copied" : "Copy Pairing Token"}
            </Button>
          </div>
        )}
      </Modal>

      {/* Device Permissions & Target Modal */}
      <Modal
        open={Boolean(permDevice)}
        onClose={() => setPermDevice(null)}
        title={permDevice ? `Manage ${permDevice.name}` : "Device Settings"}
        subtitle="Control telemetry permissions, polling cadence, and target charge percentage."
      >
        {permDevice && (
          <div className="space-y-5">
            <Toggle
              label="Monitoring Enabled"
              description="Accept incoming telemetry readings from this device"
              checked={permDevice.monitoring_enabled}
              onChange={(v) => updatePermMutation.mutate({ id: permDevice.id, patch: { monitoring_enabled: v } })}
            />
            <Toggle
              label="Allow Temperature Readings"
              description="Store OS-reported battery temperature when available"
              checked={permDevice.allow_temperature}
              onChange={(v) => updatePermMutation.mutate({ id: permDevice.id, patch: { allow_temperature: v } })}
            />
            <Toggle
              label="Allow Battery Health & Cycle Count"
              description="Store OS-reported capacity ratio and cycle count when exposed"
              checked={permDevice.allow_health_metrics}
              onChange={(v) => updatePermMutation.mutate({ id: permDevice.id, patch: { allow_health_metrics: v } })}
            />
            <div className="pt-2 border-t border-[var(--cw-border)] space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[var(--cw-text)]">Target Charge Level</span>
                <span className="font-mono-num font-bold text-[var(--cw-accent)]">{permDevice.target_percentage}%</span>
              </div>
              <input
                type="range"
                min={50}
                max={100}
                step={5}
                value={permDevice.target_percentage}
                onChange={(e) => updatePermMutation.mutate({ id: permDevice.id, patch: { target_percentage: Number(e.target.value) } })}
                className="w-full accent-[var(--cw-accent)]"
              />
            </div>
            <Card className="bg-[var(--cw-bg-secondary)]/70 p-3 text-xs text-[var(--cw-text-secondary)] space-y-1">
              <p>Condition: {permDevice.battery_condition || "Not reported by OS"}</p>
              <p>Health (Max Capacity): {permDevice.last_battery_health_pct !== null ? `${permDevice.last_battery_health_pct}%` : "Not reported by OS"}</p>
              <p>Cycle count: {permDevice.last_cycle_count ?? "Not reported by OS"}</p>
              <p>Design / Full Capacity: {permDevice.design_capacity_mah && permDevice.full_charge_capacity_mah ? `${permDevice.full_charge_capacity_mah} / ${permDevice.design_capacity_mah} mAh` : "Not reported by OS"}</p>
              <p>Agent version: {permDevice.agent_version || "Not connected"}</p>
            </Card>
          </div>
        )}
      </Modal>

      {/* Phone & Desktop Setup Guide Modal */}
      <Modal
        open={setupModal}
        onClose={() => setSetupModal(false)}
        title="Connect Phones & Computers"
        subtitle="Free, private local Wi-Fi setup — when your phone hits its target %, your MacBook rings automatically."
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          {/* Same Wi-Fi status banner */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)] px-3.5 py-2.5 text-xs">
            <span className="inline-flex items-center gap-2 text-[var(--cw-text)]">
              <Wifi className="h-4 w-4 text-[var(--cw-accent-2)]" />
              Mac LAN Address:
              <code className="font-mono font-semibold text-[var(--cw-accent)]">
                {networkInfo?.lan_ip || networkInfo?.mdns_hostname || "Detecting…"}
              </code>
            </span>
            <span className="text-[11px] text-[var(--cw-text-secondary)]">
              Keep the Mac app servers running with <code className="font-mono">./start.sh</code>
            </span>
          </div>

          {/* Platform tabs */}
          <div className="flex gap-1.5 rounded-xl bg-[var(--cw-bg-secondary)] p-1">
            {(
              [
                ["iphone", "iPhone (Shortcuts)"],
                ["android", "Android (Termux / Tasker)"],
                ["desktop", "Desktop Agent"],
              ] as const
            ).map(([tab, label]) => (
              <button
                key={tab}
                type="button"
                onClick={() => setSetupTab(tab)}
                className={`flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                  setupTab === tab
                    ? "bg-[var(--cw-accent)] text-[#080B10]"
                    : "text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {setupTab === "iphone" && (
            <div className="grid gap-4 md:grid-cols-[1fr_156px]">
              <div className="space-y-3 text-xs text-[var(--cw-text-secondary)]">
                <ol className="list-decimal space-y-1.5 pl-4 text-[var(--cw-text)]">
                  <li>Click <strong>Register Device</strong>, pick <strong>Smartphone</strong>, and copy the one-time <code className="font-mono">cw_...</code> key.</li>
                  <li>Open the <strong>Shortcuts</strong> app → <strong>Automation</strong> → <strong>+</strong>.</li>
                  <li>Create automations for <strong>Charger → Is Connected</strong>, <strong>Is Disconnected</strong>, and <strong>Battery Level → Rises Above 80%</strong> (set to <em>Run Immediately</em>).</li>
                  <li>Add actions: <strong>Get Battery Status</strong> → <strong>Get Contents of URL</strong> (<code className="font-mono">POST</code>, JSON body below, header <code className="font-mono">X-Device-Key</code>).</li>
                </ol>

                <CopyBlock id="ios-url" label="Endpoint URL" value={readingsEndpoint} onCopy={copyText} copiedKey={copiedKey} />
                <CopyBlock id="ios-json" label="JSON Request Body (replace <...> with Shortcut variables)" value={iosJsonBody} onCopy={copyText} copiedKey={copiedKey} accentClass="text-[var(--cw-text)]" />

                <div className="rounded-xl border border-[var(--cw-warning)]/30 bg-[var(--cw-warning-soft)] p-2.5 text-[11px] text-[var(--cw-warning)]">
                  Apple iOS does not allow third-party apps or web pages to continuously poll battery percentage in the background. Shortcuts Personal Automations send real updates on charger plug/unplug and battery-level threshold events.
                </div>
              </div>

              <div className="flex flex-col items-center gap-2 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)] p-3 text-center">
                <div className="rounded-lg bg-white p-2">
                  <QRCodeSVG value={webUrl} size={116} level="M" />
                </div>
                <p className="text-[11px] font-semibold text-[var(--cw-text)]">Open on Phone</p>
                <code className="break-all font-mono text-[10px] text-[var(--cw-accent-2)]">{webUrl}</code>
                <p className="text-[10px] text-[var(--cw-text-secondary)]">Safari Share → Add to Home Screen</p>
              </div>
            </div>
          )}

          {setupTab === "android" && (
            <div className="space-y-3 text-xs text-[var(--cw-text-secondary)]">
              <div className="rounded-xl bg-[var(--cw-bg-secondary)] p-3.5 font-mono text-[11px] text-[var(--cw-text)] space-y-1 overflow-x-auto">
                <p className="text-[var(--cw-text-secondary)]"># 1. Install Termux + Termux:API (from F-Droid), then run inside Termux:</p>
                <p>pkg update &amp;&amp; pkg install python termux-api</p>
                <p className="pt-2 text-[var(--cw-text-secondary)]"># 2. Copy agent/chargewise_android.py to your phone &amp; test sensor reading:</p>
                <p className="text-[var(--cw-accent-2)]">python chargewise_android.py --inspect</p>
              </div>

              <CopyBlock
                id="and-run-cmd"
                label="3. Stream real Android battery readings (zero pip dependencies):"
                value={androidCmd("cw_YOUR_KEY")}
                onCopy={copyText}
                copiedKey={copiedKey}
              />

              <div className="space-y-2 border-t border-[var(--cw-border)] pt-3">
                <p className="font-semibold text-[var(--cw-text)]">Alternative: Tasker HTTP Request (Event-based)</p>
                <p>
                  Profile: <strong>Event → Battery Changed</strong> → Task: <strong>HTTP Request</strong> (<code className="font-mono">POST</code> to <code className="font-mono">{readingsEndpoint}</code>, header <code className="font-mono">X-Device-Key: cw_YOUR_KEY</code>):
                </p>
                <CopyBlock id="tasker-json" label="Tasker JSON Body" value={taskerJsonBody} onCopy={copyText} copiedKey={copiedKey} accentClass="text-[var(--cw-text)]" />
              </div>

              <p className="text-[11px]">
                Tip: Disable battery optimization for Termux so Android does not pause it while charging. When away from home Wi-Fi, <code className="font-mono">chargewise_android.py</code> buffers up to 120 readings and flushes automatically when reconnected.
              </p>
            </div>
          )}

          {setupTab === "desktop" && (
            <div className="space-y-3 text-xs text-[var(--cw-text-secondary)]">
              <div className="rounded-xl bg-[var(--cw-bg-secondary)] p-3.5 font-mono text-[11px] text-[var(--cw-text)] space-y-1 overflow-x-auto">
                <p className="text-[var(--cw-text-secondary)]"># 1. Install dependencies</p>
                <p>cd agent &amp;&amp; python3 -m venv .venv</p>
                <p>source .venv/bin/activate   # Windows: .venv\Scripts\activate</p>
                <p>pip install -r requirements.txt</p>
                <p className="pt-2 text-[var(--cw-text-secondary)]"># 2. Inspect real OS sensors without sending</p>
                <p className="text-[var(--cw-accent-2)]">python -m chargewise_agent --inspect</p>
                <p className="pt-2 text-[var(--cw-text-secondary)]"># 3. Stream telemetry securely</p>
                <p className="text-[var(--cw-accent)]">python -m chargewise_agent --api-url {apiBase} --key cw_YOUR_KEY</p>
              </div>
              <p>
                ChargeWise Agent reads real OS battery interfaces (psutil, macOS <code className="font-mono">pmset</code> / <code className="font-mono">ioreg AppleSmartBattery</code>, and Windows WMI when exposed). Metrics not reported by your OS remain <code className="font-mono">null</code> and are never invented.
              </p>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
