import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.chargewise.ai",
  appName: "ChargeWise AI",
  webDir: "dist",
  backgroundColor: "#080b10",
  loggingBehavior: "none",
  // The installed app loads the same HTTPS site as the browser app so Vercel
  // deployments update without requiring users to reinstall the native shell.
  // Capacitor documents server.url as a live-reload feature, so this has store
  // review and offline availability trade-offs; offline.html is the local fallback.
  server: {
    url: "https://chargewise-pink.vercel.app",
    errorPath: "offline.html",
  },
  ios: {
    preferredContentMode: "mobile",
    contentInset: "never",
  },
  plugins: {
    CapacitorHttp: {
      enabled: true,
    },
  },
};

export default config;
