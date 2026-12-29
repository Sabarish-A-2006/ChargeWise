import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  ArrowRight,
  BellRing,
  Brain,
  CheckCircle2,
  ChevronDown,
  Cpu,
  Laptop,
  LineChart,
  Moon,
  ShieldCheck,
  Smartphone,
  Sun,
  Tablet,
  Timer,
  Zap,
} from "lucide-react";
import { useTheme } from "../contexts/ThemeContext";
import { apiFetch } from "../lib/api";
import { formatDuration } from "../lib/format";
import type { HostBatteryInfo } from "../lib/types";
import { BatteryCellBar, BatteryGauge } from "../components/battery/BatteryGauge";
import { Logo } from "../components/brand/Logo";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";

const FEATURES = [
  {
    icon: Activity,
    title: "Real-Time Multi-Device Telemetry",
    desc: "Stream genuine battery percentage, charging state, voltage, current, wattage, health, cycle count, and OS-reported temperature over WebSockets.",
  },
  {
    icon: Brain,
    title: "Real-Data ML Prediction",
    desc: "No synthetic filler. Uses live OS time-to-full / measured charging rates right away, then trains Random Forest vs. Gradient Boosting on your real recorded sessions.",
  },
  {
    icon: BellRing,
    title: "Backend-Scheduled Smart Alarms",
    desc: "Alarms fire from the backend scheduler with in-app alerts, synthesized audio chimes, snooze/dismiss controls, and optional SMTP/Telegram.",
  },
  {
    icon: LineChart,
    title: "Charging Analytics & Habit Score",
    desc: "Track overnight charging frequency, post-target plug-in duration, calendar heatmaps, device comparisons, and downloadable CSV history.",
  },
  {
    icon: ShieldCheck,
    title: "Privacy-First Security",
    desc: "Argon2 password hashing, JWT authentication, SHA-256 hashed device keys shown only once, strict user isolation, and one-click data export/delete.",
  },
  {
    icon: Zap,
    title: "Zero Fabricated Numbers",
    desc: "Every metric comes directly from your device's operating system and battery controller. Unreported sensors honestly display as Not reported.",
  },
];

const STEPS = [
  {
    num: "01",
    title: "Connect Your Mac",
    desc: "Register your Mac and run the Python device agent on it. The agent reads genuine battery telemetry locally and securely streams it to ChargeWise.",
  },
  {
    num: "02",
    title: "Add Other Devices",
    desc: "Pair additional laptops or workstations using the lightweight Python agent with a one-time API key or QR pairing token.",
  },
  {
    num: "03",
    title: "Monitor, Alert & Train ML",
    desc: "Receive snoozable completion alarms and train your personalized ML ensemble once real completed charging sessions are recorded.",
  },
];

const FAQS = [
  {
    q: "Does ChargeWise AI show any random or simulated battery numbers?",
    a: "No. All demo and random synthetic datasets have been removed. Every battery percentage, health value, cycle count, voltage, current, wattage, and runtime displayed comes directly from your connected device's OS battery controller.",
  },
  {
    q: "How does charging prediction work before I have history?",
    a: "Until you have at least 5 real completed charging sessions, ChargeWise AI reports your OS battery controller's live estimate or your charger's measured rate. Once 5 real sessions exist, you can train the Random Forest / Gradient Boosting / Ridge ensemble directly on your own data.",
  },
  {
    q: "Why does Temperature say Not reported on Apple Silicon Macs?",
    a: "Apple Silicon (M-series) MacBooks do not expose the legacy Temperature field through AppleSmartBattery on current macOS versions. Rather than inventing a number, ChargeWise AI accurately reports Not reported.",
  },
  {
    q: "Which operating systems does the monitoring agent support?",
    a: "Windows 10/11 (psutil + WMI health/cycle probes when exposed), macOS (pmset + ioreg AppleSmartBattery + system_profiler for real health, condition, cycles, voltage, and current), and Linux (/sys/class/power_supply). Android is planned as a future extension.",
  },
];

export function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [hostBatt, setHostBatt] = useState<HostBatteryInfo | null>(null);

  useEffect(() => {
    let active = true;
    const load = () => {
      apiFetch<HostBatteryInfo>("/api/system/host-battery", { auth: false })
        .then((res) => {
          if (active) setHostBatt(res);
        })
        .catch(() => {
          if (active) setHostBatt({ available: false, reason: "Backend server offline" });
        });
    };
    load();
    const id = window.setInterval(load, 15000);
    return () => {
      active = false;
      window.clearInterval(id);
    };
  }, []);

  return (
    <div className="cw-ambient-bg min-h-screen overflow-x-clip">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-[var(--cw-border)] cw-glass">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/">
            <Logo size="md" />
          </Link>
          <nav className="hidden md:flex items-center gap-7 text-sm text-[var(--cw-text-secondary)]">
            <a href="#how-it-works" className="hover:text-[var(--cw-text)] transition">How It Works</a>
            <a href="#features" className="hover:text-[var(--cw-text)] transition">Features</a>
            <a href="#ai-prediction" className="hover:text-[var(--cw-text)] transition">AI Engine</a>
            <a href="#compatibility" className="hover:text-[var(--cw-text)] transition">Compatibility</a>
            <a href="#faq" className="hover:text-[var(--cw-text)] transition">FAQ</a>
          </nav>
          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/60 p-2 text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)] transition cursor-pointer"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link to="/auth">
              <Button variant="ghost" size="sm">Sign In</Button>
            </Link>
            <Link to="/auth?mode=register">
              <Button size="sm">Get Started</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative cw-grid-overlay">
        <div className="mx-auto max-w-7xl px-4 pb-20 pt-16 sm:px-6 lg:px-8 lg:pb-28 lg:pt-24">
          <div className="grid items-center gap-14 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
              className="lg:col-span-7 space-y-6"
            >
              <Badge tone="accent" pulse>
                ML-Powered Battery Intelligence
              </Badge>

              <h1 className="font-display text-4xl font-extrabold leading-[1.08] tracking-tight text-[var(--cw-text)] sm:text-5xl lg:text-6xl">
                Charge Smarter.{" "}
                <span className="cw-text-gradient">Stay Powered.</span>{" "}
                Protect Your Battery.
              </h1>

              <p className="max-w-xl text-base leading-relaxed text-[var(--cw-text-secondary)] sm:text-lg">
                Your intelligent charging companion that predicts, monitors, and alerts you when your devices are ready — combining live telemetry, ensemble machine learning, and smart alarms in one refined workspace.
              </p>

              <div className="flex flex-wrap items-center gap-3.5 pt-2">
                <Link to="/auth?mode=register">
                  <Button size="lg">
                    Get Started <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <a href="#features">
                  <Button variant="secondary" size="lg">
                    Explore Features
                  </Button>
                </a>
              </div>

              <div className="grid grid-cols-3 gap-4 pt-6 border-t border-[var(--cw-border)] max-w-lg">
                <div>
                  <p className="font-mono-num text-xl font-bold text-[var(--cw-text)]">RF + GB</p>
                  <p className="text-xs text-[var(--cw-text-secondary)]">Ensemble ML Prediction</p>
                </div>
                <div>
                  <p className="font-mono-num text-xl font-bold text-[var(--cw-text)]">WebSockets</p>
                  <p className="text-xs text-[var(--cw-text-secondary)]">Sub-Second Telemetry</p>
                </div>
                <div>
                  <p className="font-mono-num text-xl font-bold text-[var(--cw-text)]">Cross-OS</p>
                  <p className="text-xs text-[var(--cw-text-secondary)]">Windows · macOS · Linux</p>
                </div>
              </div>
            </motion.div>

            {/* Live Connected Host Device Readout */}
            <motion.div
              initial={{ opacity: 0, scale: 0.94, y: 24 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              transition={{ duration: 0.7, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
              className="lg:col-span-5"
            >
              <div className="cw-float relative rounded-3xl border border-[var(--cw-border-strong)] cw-glass p-6 shadow-2xl">
                <div className="mb-4 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-display text-sm font-semibold text-[var(--cw-text)]">
                      {hostBatt?.available ? hostBatt.model_name || "Connected Device" : "Connected Device"}
                    </p>
                    <p className="text-xs text-[var(--cw-text-secondary)]">
                      {hostBatt?.available ? hostBatt.os_platform || "Hardware telemetry" : "Awaiting host battery sensor"}
                    </p>
                  </div>
                  <Badge tone={hostBatt?.available ? "accent" : "neutral"} pulse={Boolean(hostBatt?.available)}>
                    {hostBatt?.available ? "LIVE HARDWARE" : "OFFLINE"}
                  </Badge>
                </div>

                {hostBatt?.available ? (
                  <>
                    <div className="flex flex-col items-center py-4">
                      <BatteryGauge
                        percentage={hostBatt.battery_percentage}
                        targetPercentage={80}
                        isCharging={Boolean(hostBatt.is_charging)}
                        size={210}
                        label={
                          hostBatt.is_charging
                            ? "Charging"
                            : hostBatt.power_plugged
                              ? "AC Connected"
                              : "On Battery"
                        }
                        sublabel={
                          hostBatt.time_remaining_minutes
                            ? `${formatDuration(hostBatt.time_remaining_minutes)} remaining`
                            : hostBatt.battery_condition || undefined
                        }
                      />
                    </div>

                    <div className="mt-2 space-y-3 rounded-2xl bg-[var(--cw-bg-secondary)]/85 p-4 border border-[var(--cw-border)]">
                      <div className="grid grid-cols-3 gap-2 text-xs">
                        <div>
                          <span className="text-[10px] uppercase text-[var(--cw-text-secondary)]">Health</span>
                          <p className="font-mono-num font-semibold text-[var(--cw-accent)]">
                            {hostBatt.battery_health_pct != null ? `${Math.round(hostBatt.battery_health_pct)}%` : "N/A"}
                          </p>
                        </div>
                        <div>
                          <span className="text-[10px] uppercase text-[var(--cw-text-secondary)]">Cycles</span>
                          <p className="font-mono-num font-semibold text-[var(--cw-text)]">
                            {hostBatt.cycle_count ?? "N/A"}
                          </p>
                        </div>
                        <div>
                          <span className="text-[10px] uppercase text-[var(--cw-text-secondary)]">Power</span>
                          <p className="font-mono-num font-semibold text-[var(--cw-text)]">
                            {hostBatt.power_watts != null ? `${Math.abs(hostBatt.power_watts).toFixed(1)} W` : "N/A"}
                          </p>
                        </div>
                      </div>
                      <BatteryCellBar
                        percentage={hostBatt.battery_percentage}
                        targetPercentage={80}
                        isCharging={Boolean(hostBatt.is_charging)}
                      />
                      <div className="flex items-center justify-between pt-2 border-t border-[var(--cw-border)] text-[11px] text-[var(--cw-text-secondary)]">
                        <span className="inline-flex items-center gap-1">
                          <Timer className="h-3.5 w-3.5 text-[var(--cw-accent-2)]" />
                          {hostBatt.battery_condition || "Condition N/A"}
                          {hostBatt.voltage_mv != null ? ` · ${(hostBatt.voltage_mv / 1000).toFixed(2)} V` : ""}
                        </span>
                        <span className="font-mono-num">
                          {hostBatt.temperature_c != null ? `${hostBatt.temperature_c.toFixed(1)}°C` : "Temp N/A"}
                        </span>
                      </div>
                    </div>
                    <p className="mt-3 text-center text-[10px] text-[var(--cw-text-secondary)]">
                      Live reading directly from this connected device&apos;s battery controller. Zero demo data.
                    </p>
                  </>
                ) : (
                  <div className="flex flex-col items-center justify-center py-12 text-center gap-2">
                    <Laptop className="h-8 w-8 text-[var(--cw-text-secondary)]" />
                    <p className="text-sm font-medium text-[var(--cw-text)]">No host battery detected</p>
                    <p className="text-xs text-[var(--cw-text-secondary)] max-w-xs">
                      {hostBatt?.reason || "Start the backend server on a battery-powered device or connect the Python agent."}
                    </p>
                  </div>
                )}
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-12 max-w-2xl">
          <Badge tone="neutral">Workflow</Badge>
          <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-[var(--cw-text)] sm:text-4xl">
            From plug-in to smart unplug in three steps.
          </h2>
        </div>
        <div className="grid gap-6 md:grid-cols-3">
          {STEPS.map((s) => (
            <div key={s.num} className="cw-surface rounded-2xl p-6 transition hover:-translate-y-1">
              <span className="font-mono-num text-2xl font-bold cw-text-gradient">{s.num}</span>
              <h3 className="mt-3 font-display text-lg font-semibold text-[var(--cw-text)]">{s.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-[var(--cw-text-secondary)]">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section id="features" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-12 text-center max-w-2xl mx-auto">
          <Badge tone="accent">Platform Capabilities</Badge>
          <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-[var(--cw-text)] sm:text-4xl">
            Engineered like a commercial observability suite for batteries.
          </h2>
        </div>
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="cw-surface rounded-2xl p-6 transition duration-200 hover:border-[var(--cw-accent)]/40 hover:-translate-y-0.5"
            >
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="font-display text-base font-semibold text-[var(--cw-text)]">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-[var(--cw-text-secondary)]">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* AI Prediction Section */}
      <section id="ai-prediction" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="cw-surface rounded-3xl p-8 lg:p-12 grid gap-10 lg:grid-cols-2 items-center">
          <div className="space-y-4">
            <Badge tone="teal">Machine Learning Engine</Badge>
            <h2 className="font-display text-3xl font-bold tracking-tight text-[var(--cw-text)]">
              Transparent predictions with zero data leakage.
            </h2>
            <p className="text-sm leading-relaxed text-[var(--cw-text-secondary)]">
              Linear percentage formulas fail above 80% when lithium-ion chargers enter constant-voltage taper. ChargeWise AI engineers observation-time features — charging duration, rolling recent rate, device historical rate, cyclical time-of-day, CV taper zone, and missing-safe temperature indicators — and evaluates every model using device-grouped splits.
            </p>
            <ul className="space-y-2.5 pt-2 text-sm text-[var(--cw-text)]">
              {[
                "Compares Baseline Mean, Ridge Linear, Random Forest, and Gradient Boosting",
                "Reports MAE, RMSE, R², bootstrap 95% CIs, and slice errors",
                "Calibrates uncertainty intervals dynamically when rates fluctuate",
                "Discloses synthetic bootstrap data clearly until real history accumulates",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-accent)]" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="grid grid-cols-2 gap-4">
            {[
              { label: "Split Strategy", val: "GroupShuffleSplit", sub: "Zero device/session overlap" },
              { label: "Models Compared", val: "4 Pipelines", sub: "Dummy, Ridge, RF, GB" },
              { label: "Uncertainty Output", val: "Low / High ETA", sub: "Residual + volatility scaled" },
              { label: "Persistence", val: "Joblib Artifact", sub: "Versioned metadata JSON" },
            ].map((card) => (
              <div key={card.label} className="rounded-2xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/75 p-5">
                <p className="text-[11px] uppercase tracking-wider text-[var(--cw-text-secondary)]">{card.label}</p>
                <p className="mt-2 font-display text-lg font-bold text-[var(--cw-text)]">{card.val}</p>
                <p className="mt-1 text-xs text-[var(--cw-text-secondary)]">{card.sub}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Compatibility */}
      <section id="compatibility" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="mb-10 text-center">
          <Badge tone="neutral">Device Compatibility</Badge>
          <h2 className="mt-3 font-display text-3xl font-bold text-[var(--cw-text)]">
            Built for the devices on your desk.
          </h2>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { icon: Laptop, title: "Windows Laptops", status: "Supported", desc: "psutil + optional WMI health & cycle count" },
            { icon: Cpu, title: "macOS MacBooks", status: "Supported", desc: "pmset + ioreg AppleSmartBattery telemetry" },
            { icon: Tablet, title: "Linux Workstations", status: "Supported", desc: "psutil /sys/class/power_supply interface" },
            { icon: Smartphone, title: "Android Companion", status: "Roadmap", desc: "Planned extension using existing REST API" },
          ].map(({ icon: Icon, title, status, desc }) => (
            <div key={title} className="cw-surface rounded-2xl p-5 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <Icon className="h-6 w-6 text-[var(--cw-accent-2)]" />
                <Badge tone={status === "Supported" ? "accent" : "neutral"}>{status}</Badge>
              </div>
              <div>
                <h3 className="font-display text-sm font-semibold text-[var(--cw-text)]">{title}</h3>
                <p className="mt-1 text-xs text-[var(--cw-text-secondary)]">{desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="mx-auto max-w-3xl px-4 py-20 sm:px-6">
        <div className="mb-10 text-center">
          <Badge tone="neutral">FAQ</Badge>
          <h2 className="mt-3 font-display text-3xl font-bold text-[var(--cw-text)]">
            Common questions
          </h2>
        </div>
        <div className="space-y-3">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div key={item.q} className="cw-surface rounded-2xl overflow-hidden">
                <button
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-semibold text-[var(--cw-text)] cursor-pointer"
                >
                  <span>{item.q}</span>
                  <ChevronDown className={`h-4 w-4 shrink-0 text-[var(--cw-text-secondary)] transition-transform ${isOpen ? "rotate-180" : ""}`} />
                </button>
                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden"
                    >
                      <p className="px-5 pb-4 text-sm leading-relaxed text-[var(--cw-text-secondary)]">
                        {item.a}
                      </p>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            );
          })}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/55">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-10 sm:flex-row sm:px-6 lg:px-8">
          <Logo size="sm" />
          <p className="text-xs text-[var(--cw-text-secondary)]">
            ChargeWise AI — Intelligent Battery Monitoring, Charging Prediction & Optimization.
          </p>
          <div className="flex items-center gap-4 text-xs text-[var(--cw-text-secondary)]">
            <Link to="/auth" className="hover:text-[var(--cw-text)]">Sign In</Link>
            <Link to="/auth?mode=register" className="hover:text-[var(--cw-text)]">Create Account</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
