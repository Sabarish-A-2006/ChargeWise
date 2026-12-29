import { render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { BatteryGauge } from "../components/battery/BatteryGauge";
import { ConnectionBadge } from "../components/ui/Badge";
import { ThemeProvider } from "../contexts/ThemeContext";
import { formatFileSize } from "../lib/audio";
import { formatCountdown, formatDuration, formatTemp } from "../lib/format";
import { LandingPage } from "../pages/LandingPage";

describe("ChargeWise AI frontend components & formatters", () => {
  it("formats duration, temperature, and countdown safely", () => {
    expect(formatDuration(0)).toBe("0m");
    expect(formatDuration(95)).toBe("1h 35m");
    expect(formatDuration(null)).toBe("—");
    expect(formatTemp(null)).toBe("Not reported");
    expect(formatTemp(34.26)).toBe("34.3°C");
    const target = new Date(1_000_000 + 125_000).toISOString();
    expect(formatCountdown(target, 1_000_000)).toBe("02:05");
    expect(formatFileSize(15_360)).toBe("15 KB");
    expect(formatFileSize(2 * 1024 * 1024)).toBe("2.00 MB");
  });

  it("renders BatteryGauge with percentage and charging badge", () => {
    render(<BatteryGauge percentage={72} targetPercentage={80} isCharging label="ETA 12m" />);
    expect(screen.getByText("72%")).toBeInTheDocument();
    expect(screen.getByText("Charging")).toBeInTheDocument();
    expect(screen.getByText("ETA 12m")).toBeInTheDocument();
  });

  it("distinguishes LIVE and STALE connection badges honestly", () => {
    const { rerender } = render(<ConnectionBadge status="live" />);
    expect(screen.getByText("LIVE")).toBeInTheDocument();
    rerender(<ConnectionBadge status="stale" />);
    expect(screen.getByText("STALE")).toBeInTheDocument();
  });

  it("renders LandingPage hero without fake demo preview", () => {
    render(
      <ThemeProvider>
        <BrowserRouter>
          <LandingPage />
        </BrowserRouter>
      </ThemeProvider>
    );
    expect(screen.getByText(/Charge Smarter\./)).toBeInTheDocument();
    expect(screen.queryByText("DEMO PREVIEW")).not.toBeInTheDocument();
    expect(screen.getAllByText(/Get Started/).length).toBeGreaterThanOrEqual(2);
  });
});
