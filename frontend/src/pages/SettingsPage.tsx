import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Download, Lock, Moon, ShieldAlert, Sun, Trash2, User } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useLive } from "../contexts/LiveContext";
import { useTheme } from "../contexts/ThemeContext";
import { apiFetch } from "../lib/api";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { Toggle } from "../components/ui/Feedback";

export function SettingsPage() {
  const { user, refreshUser, updatePreferences, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { pushToast } = useLive();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [timezone, setTimezone] = useState(user?.timezone || "UTC");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [savingPw, setSavingPw] = useState(false);

  const prefs = user?.preferences;

  const saveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await apiFetch("/api/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName, timezone }),
      });
      await refreshUser();
      pushToast("Profile updated", "Your profile changes have been saved.", "success");
    } catch (err) {
      pushToast("Update failed", err instanceof Error ? err.message : "Error", "danger");
    } finally {
      setSavingProfile(false);
    }
  };

  const savePassword = async (e: FormEvent) => {
    e.preventDefault();
    setSavingPw(true);
    try {
      await apiFetch("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword("");
      setNewPassword("");
      pushToast("Password updated", "Your password has been securely re-hashed.", "success");
    } catch (err) {
      pushToast("Password change failed", err instanceof Error ? err.message : "Error", "danger");
    } finally {
      setSavingPw(false);
    }
  };

  const handleExportData = async () => {
    try {
      const data = await apiFetch<Record<string, unknown>>("/api/auth/export-data");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "chargewise_account_export.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      pushToast("Data exported", "Downloaded JSON copy of your account records.", "success");
    } catch (err) {
      pushToast("Export failed", err instanceof Error ? err.message : "Error", "danger");
    }
  };

  const handleDeleteAccount = async () => {
    if (!window.confirm("Permanently delete your ChargeWise AI account and all devices, readings, and history? This cannot be undone.")) {
      return;
    }
    try {
      await apiFetch("/api/auth/account", { method: "DELETE" });
      await logout();
      navigate("/");
    } catch (err) {
      pushToast("Delete failed", err instanceof Error ? err.message : "Error", "danger");
    }
  };

  const setThemeMode = async (mode: "dark" | "light") => {
    setTheme(mode);
    try {
      await updatePreferences({ theme: mode });
    } catch {
      // ignore
    }
  };

  return (
    <div className="max-w-4xl space-y-4 sm:space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">User Settings</h1>
        <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
          Manage your profile, security, appearance, charging target defaults, and data privacy.
        </p>
      </div>

      {/* Profile */}
      <Card>
        <CardHeader title="Profile Settings" subtitle={user?.email} />
        <form onSubmit={saveProfile} className="grid gap-4 sm:grid-cols-2">
          <Input label="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          <Input label="Timezone" value={timezone} onChange={(e) => setTimezone(e.target.value)} placeholder="UTC" />
          <div className="sm:col-span-2 flex justify-end">
            <Button type="submit" loading={savingProfile}>
              <User className="h-4 w-4" /> Save Profile
            </Button>
          </div>
        </form>
      </Card>

      {/* Theme & Charging Defaults */}
      {prefs && (
        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader title="Theme Preference" subtitle="Instant dark/light mode across all pages" />
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => setThemeMode("dark")}
                className={`flex items-center justify-center gap-2 rounded-xl border p-4 text-sm font-semibold transition cursor-pointer ${
                  theme === "dark"
                    ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]"
                    : "border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] text-[var(--cw-text-secondary)]"
                }`}
              >
                <Moon className="h-4 w-4" /> Dark
              </button>
              <button
                onClick={() => setThemeMode("light")}
                className={`flex items-center justify-center gap-2 rounded-xl border p-4 text-sm font-semibold transition cursor-pointer ${
                  theme === "light"
                    ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]"
                    : "border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] text-[var(--cw-text-secondary)]"
                }`}
              >
                <Sun className="h-4 w-4" /> Light
              </button>
            </div>
          </Card>

          <Card>
            <CardHeader title="Charging Target Defaults" subtitle="Applied to new devices and alerts" />
            <div className="space-y-4">
              <div>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-[var(--cw-text-secondary)]">Default Target Battery</span>
                  <span className="font-mono-num font-bold text-[var(--cw-accent)]">{prefs.default_target_percentage}%</span>
                </div>
                <input
                  type="range"
                  min={50}
                  max={100}
                  step={5}
                  value={prefs.default_target_percentage}
                  onChange={(e) => updatePreferences({ default_target_percentage: Number(e.target.value) })}
                  className="w-full accent-[var(--cw-accent)]"
                />
              </div>
              <div>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-[var(--cw-text-secondary)]">Almost-Complete Threshold</span>
                  <span className="font-mono-num font-bold text-[var(--cw-accent-2)]">{prefs.almost_complete_threshold}% before target</span>
                </div>
                <input
                  type="range"
                  min={2}
                  max={25}
                  step={1}
                  value={prefs.almost_complete_threshold}
                  onChange={(e) => updatePreferences({ almost_complete_threshold: Number(e.target.value) })}
                  className="w-full accent-[var(--cw-accent-2)]"
                />
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* Password */}
      <Card>
        <CardHeader title="Password & Security" subtitle="Protected with Argon2id hashing" />
        <form onSubmit={savePassword} className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Current Password"
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
          <Input
            label="New Password"
            type="password"
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
          <div className="sm:col-span-2 flex justify-end">
            <Button type="submit" loading={savingPw}>
              <Lock className="h-4 w-4" /> Update Password
            </Button>
          </div>
        </form>
      </Card>

      {/* Data Privacy */}
      {prefs && (
        <Card>
          <CardHeader title="Data Privacy & Retention" subtitle="Own and export your charging telemetry at any time" />
          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2 items-center">
              <Input
                label="Data Retention Window (days)"
                type="number"
                min={7}
                max={365}
                value={prefs.data_retention_days}
                onChange={(e) => updatePreferences({ data_retention_days: Number(e.target.value) })}
              />
              <div className="pt-4">
                <Toggle
                  label="Anonymous Aggregate Stats"
                  description="Opt-in flag reserved for future community benchmarks"
                  checked={prefs.share_anonymous_stats}
                  onChange={(v) => updatePreferences({ share_anonymous_stats: v })}
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--cw-danger)]/30 bg-[var(--cw-danger-soft)] p-4">
              <div className="flex items-start gap-2.5 text-xs">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-danger)]" />
                <div>
                  <p className="font-semibold text-[var(--cw-text)]">Export or Permanently Delete Account</p>
                  <p className="text-[var(--cw-text-secondary)]">
                    Deleting your account immediately cascades across devices, readings, sessions, predictions, and notifications.
                  </p>
                </div>
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" onClick={handleExportData}>
                  <Download className="h-3.5 w-3.5" /> Export JSON
                </Button>
                <Button size="sm" variant="danger" onClick={handleDeleteAccount}>
                  <Trash2 className="h-3.5 w-3.5" /> Delete Account
                </Button>
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
