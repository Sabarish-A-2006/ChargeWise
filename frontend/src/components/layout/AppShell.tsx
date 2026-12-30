import { useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  Bell,
  Brain,
  History,
  Laptop,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  MoreHorizontal,
  Moon,
  Settings,
  Sparkles,
  Sun,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useLocation } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { useLive } from "../../contexts/LiveContext";
import { useTheme } from "../../contexts/ThemeContext";
import { apiFetch } from "../../lib/api";
import { cn } from "../../lib/cn";
import type { NotificationItem } from "../../lib/types";
import { AssistantDrawer } from "../assistant/AssistantDrawer";
import { Logo } from "../brand/Logo";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/devices", label: "Devices", icon: Laptop },
  { to: "/monitor", label: "Live Monitor", icon: Activity },
  { to: "/predictions", label: "AI Prediction", icon: Brain },
  { to: "/notifications", label: "Alarms & Alerts", icon: Bell, badge: true },
  { to: "/history", label: "Charging History", icon: History },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/recommendations", label: "Insights", icon: Lightbulb },
  { to: "/settings", label: "Settings", icon: Settings },
];

const MOBILE_NAV_ITEMS = [
  { to: "/dashboard", label: "Home", icon: LayoutDashboard },
  { to: "/devices", label: "Devices", icon: Laptop },
  { to: "/monitor", label: "Monitor", icon: Activity },
  { to: "/notifications", label: "Alerts", icon: Bell, badge: true },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout, updatePreferences } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { wsStatus } = useLive();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: () => apiFetch<NotificationItem[]>("/api/notifications?status=unread&limit=50"),
    refetchInterval: 30000,
  });

  const unreadCount = notifications.length;
  const moreActive = !MOBILE_NAV_ITEMS.some((item) => item.to === location.pathname);

  const handleToggleTheme = async () => {
    const next = theme === "dark" ? "light" : "dark";
    toggleTheme();
    try {
      await updatePreferences({ theme: next });
    } catch {
      // keep local theme change even if network hiccups
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const renderSidebarContent = () => (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-4 py-5">
        <NavLink to="/dashboard" onClick={() => setMobileOpen(false)}>
          <Logo size="md" />
        </NavLink>
        <button
          onClick={() => setMobileOpen(false)}
          className="rounded-lg p-1.5 text-[var(--cw-text-secondary)] hover:bg-[var(--cw-bg-secondary)] lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-2 overflow-y-auto">
        {NAV_ITEMS.map(({ to, label, icon: Icon, badge }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              cn(
                "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150",
                isActive
                  ? "bg-[var(--cw-accent-soft)] text-[var(--cw-accent)] border border-[var(--cw-accent)]/20"
                  : "text-[var(--cw-text-secondary)] hover:bg-[var(--cw-bg-secondary)] hover:text-[var(--cw-text)] border border-transparent"
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="flex-1 truncate">{label}</span>
            {badge && unreadCount > 0 && (
              <span className="font-mono-num flex h-5 min-w-5 items-center justify-center rounded-full bg-[var(--cw-accent)] px-1.5 text-[10px] font-bold text-[var(--cw-accent-contrast)]">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-[var(--cw-border)] p-3 space-y-2">
        <button
          onClick={() => {
            setAssistantOpen(true);
            setMobileOpen(false);
          }}
          className="flex w-full items-center gap-2.5 rounded-xl border border-[var(--cw-accent-2)]/30 bg-[var(--cw-accent-2)]/10 px-3 py-2.5 text-left text-xs font-semibold text-[var(--cw-accent-2)] hover:bg-[var(--cw-accent-2)]/20 transition cursor-pointer"
        >
          <Sparkles className="h-4 w-4 shrink-0" />
          <span className="flex-1">Ask AI Assistant</span>
        </button>

        <div className="flex items-center justify-between rounded-xl bg-[var(--cw-bg-secondary)] px-3 py-2.5">
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold text-[var(--cw-text)]">{user?.full_name}</p>
            <p className="truncate text-[10px] text-[var(--cw-text-secondary)]">{user?.email}</p>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            className="ml-2 rounded-lg p-1.5 text-[var(--cw-text-secondary)] hover:bg-[var(--cw-danger-soft)] hover:text-[var(--cw-danger)] transition cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="cw-ambient-bg cw-app-shell min-h-screen min-h-[100dvh] flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:shrink-0 lg:flex-col border-r border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/55 sticky top-0 h-screen">
        {renderSidebarContent()}
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-black/60 backdrop-blur-xs"
              onClick={() => setMobileOpen(false)}
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="cw-mobile-drawer relative z-10 h-full w-64 border-r border-[var(--cw-border)] bg-[var(--cw-card)]"
            >
              {renderSidebarContent()}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="cw-app-header sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[var(--cw-border)] cw-glass px-3 sm:h-16 sm:px-4 lg:px-8">
          <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
            <NavLink to="/dashboard" className="shrink-0 lg:hidden" aria-label="ChargeWise home" title="ChargeWise AI">
              <Logo size="sm" showText={false} />
            </NavLink>
            <div className="flex items-center gap-2 rounded-full border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/70 px-3 py-1 text-[11px] font-medium">
              {wsStatus === "connected" ? (
                <>
                  <Wifi className="h-3 w-3 text-[var(--cw-accent)]" />
                  <span className="hidden text-[var(--cw-text)] sm:inline">Realtime Stream Active</span>
                  <span className="text-[var(--cw-text)] sm:hidden">Live</span>
                </>
              ) : (
                <>
                  <WifiOff className="h-3 w-3 text-[var(--cw-warning)]" />
                  <span className="hidden text-[var(--cw-text-secondary)] sm:inline">
                    {wsStatus === "connecting" ? "Connecting..." : "Stream Offline"}
                  </span>
                  <span className="text-[var(--cw-text-secondary)] sm:hidden">
                    {wsStatus === "connecting" ? "Connecting" : "Offline"}
                  </span>
                </>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setAssistantOpen(true)}
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/70 text-[var(--cw-text)] transition hover:border-[var(--cw-accent-2)]/60 sm:w-auto sm:gap-1.5 sm:px-3 sm:py-1.5 sm:text-xs sm:font-medium"
              aria-label="Open AI assistant"
            >
              <Sparkles className="h-3.5 w-3.5 text-[var(--cw-accent-2)]" />
              <span className="hidden sm:inline">Assistant</span>
            </button>
            <button
              onClick={() => navigate("/notifications")}
              className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/70 text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)] transition cursor-pointer"
              aria-label="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--cw-accent)] px-1 text-[9px] font-bold text-[var(--cw-accent-contrast)]">
                  {unreadCount > 9 ? "9+" : unreadCount}
                </span>
              )}
            </button>
            <button
              onClick={handleToggleTheme}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/70 text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)] transition cursor-pointer"
              aria-label="Toggle color theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="cw-app-main mx-auto w-full max-w-[1440px] flex-1 px-3 py-4 sm:px-4 sm:py-6 lg:px-8 lg:py-8">
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
          >
            {children}
          </motion.div>
        </main>
      </div>

      <nav className="cw-mobile-nav fixed inset-x-0 bottom-0 z-40 border-t border-[var(--cw-border)] bg-[var(--cw-card-elevated)] px-2 pt-1.5 backdrop-blur-xl lg:hidden" aria-label="Main navigation">
        <div className="mx-auto grid max-w-lg grid-cols-5 gap-1">
          {MOBILE_NAV_ITEMS.map(({ to, label, icon: Icon, badge }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => cn(
                "relative flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-[10px] font-medium transition",
                isActive ? "bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]" : "text-[var(--cw-text-secondary)] hover:bg-[var(--cw-bg-secondary)]",
              )}
            >
              <span className="relative">
                <Icon className="h-5 w-5" />
                {badge && unreadCount > 0 && (
                  <span className="absolute -right-2 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--cw-accent)] px-1 text-[9px] font-bold text-[var(--cw-accent-contrast)]">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                )}
              </span>
              <span>{label}</span>
            </NavLink>
          ))}
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className={cn(
              "flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-[10px] font-medium transition",
              moreActive ? "bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]" : "text-[var(--cw-text-secondary)] hover:bg-[var(--cw-bg-secondary)]",
            )}
            aria-label="More pages and account options"
          >
            <MoreHorizontal className="h-5 w-5" />
            <span>More</span>
          </button>
        </div>
      </nav>

      <AssistantDrawer open={assistantOpen} onClose={() => setAssistantOpen(false)} />
    </div>
  );
}
