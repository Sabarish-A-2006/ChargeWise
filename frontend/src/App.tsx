import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./contexts/AuthContext";
import { LiveProvider } from "./contexts/LiveContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { AppShell } from "./components/layout/AppShell";
import { ProtectedRoute } from "./components/layout/ProtectedRoute";
import { ActiveAlarmOverlay } from "./components/notifications/ActiveAlarmBanner";
import { NativeBatteryReporter } from "./lib/nativeBatteryReporter";

const LandingPage = lazy(() => import("./pages/LandingPage").then((m) => ({ default: m.LandingPage })));
const AuthPage = lazy(() => import("./pages/AuthPage").then((m) => ({ default: m.AuthPage })));
const DashboardPage = lazy(() => import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const DevicesPage = lazy(() => import("./pages/DevicesPage").then((m) => ({ default: m.DevicesPage })));
const LiveMonitoringPage = lazy(() => import("./pages/LiveMonitoringPage").then((m) => ({ default: m.LiveMonitoringPage })));
const PredictionsPage = lazy(() => import("./pages/PredictionsPage").then((m) => ({ default: m.PredictionsPage })));
const NotificationsPage = lazy(() => import("./pages/NotificationsPage").then((m) => ({ default: m.NotificationsPage })));
const HistoryPage = lazy(() => import("./pages/HistoryPage").then((m) => ({ default: m.HistoryPage })));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage })));
const RecommendationsPage = lazy(() => import("./pages/RecommendationsPage").then((m) => ({ default: m.RecommendationsPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedPage({ children }: { children: React.ReactNode }) {
  return (
    <ProtectedRoute>
      <AppShell>{children}</AppShell>
    </ProtectedRoute>
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <LiveProvider>
            <BrowserRouter>
              <NativeBatteryReporter />
              <Suspense
                fallback={
                  <div className="grid min-h-[100dvh] place-items-center bg-[var(--cw-bg)] px-6 text-sm text-[var(--cw-text-secondary)]">
                    Opening ChargeWise…
                  </div>
                }
              >
                <Routes>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/auth" element={<AuthPage />} />
                  <Route path="/dashboard" element={<ProtectedPage><DashboardPage /></ProtectedPage>} />
                  <Route path="/devices" element={<ProtectedPage><DevicesPage /></ProtectedPage>} />
                  <Route path="/monitor" element={<ProtectedPage><LiveMonitoringPage /></ProtectedPage>} />
                  <Route path="/predictions" element={<ProtectedPage><PredictionsPage /></ProtectedPage>} />
                  <Route path="/notifications" element={<ProtectedPage><NotificationsPage /></ProtectedPage>} />
                  <Route path="/history" element={<ProtectedPage><HistoryPage /></ProtectedPage>} />
                  <Route path="/analytics" element={<ProtectedPage><AnalyticsPage /></ProtectedPage>} />
                  <Route path="/recommendations" element={<ProtectedPage><RecommendationsPage /></ProtectedPage>} />
                  <Route path="/settings" element={<ProtectedPage><SettingsPage /></ProtectedPage>} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
              <ActiveAlarmOverlay />
            </BrowserRouter>
          </LiveProvider>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
