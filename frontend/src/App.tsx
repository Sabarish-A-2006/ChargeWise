import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./contexts/AuthContext";
import { LiveProvider } from "./contexts/LiveContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { AppShell } from "./components/layout/AppShell";
import { ProtectedRoute } from "./components/layout/ProtectedRoute";
import { ActiveAlarmOverlay } from "./components/notifications/ActiveAlarmBanner";
import { LandingPage } from "./pages/LandingPage";
import { AuthPage } from "./pages/AuthPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DevicesPage } from "./pages/DevicesPage";
import { LiveMonitoringPage } from "./pages/LiveMonitoringPage";
import { PredictionsPage } from "./pages/PredictionsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { HistoryPage } from "./pages/HistoryPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { NativeBatteryReporter } from "./lib/nativeBatteryReporter";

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
              <ActiveAlarmOverlay />
            </BrowserRouter>
          </LiveProvider>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
