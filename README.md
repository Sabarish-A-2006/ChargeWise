# ChargeWise AI

**Intelligent Battery Monitoring, Charging Prediction & Optimization Platform**

> Charge Smarter. Stay Powered. Protect Your Battery.

ChargeWise AI is a full-stack, commercial-grade battery telemetry platform combining cross-platform device monitoring, leak-free machine learning charging completion prediction, backend-scheduled smart alarms, real-time WebSocket streaming, personalized evidence-backed recommendations, and a refined dark/light SaaS UI.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph Devices["Monitored Devices"]
        WIN["Windows Agent (psutil + WMI)"]
        MAC["macOS Agent (pmset + ioreg)"]
        LNX["Linux Agent (psutil)"]
        DEMO["Demo Mode Simulator (Explicitly Labelled)"]
    end

    subgraph Backend["FastAPI Backend"]
        API["REST API Routers"]
        AUTH["Argon2 + JWT + Hashed Device Keys"]
        WS["WebSocket Manager (per-user)"]
        SCHED["Background Notification Scheduler"]
        ML["ML Engine (Joblib · RF vs GB)"]
        SVC["Session, Analytics & Recommendation Services"]
    end

    subgraph Storage["Database"]
        PG[("PostgreSQL 16 (Alembic) / SQLite Local Dev")]
    end

    subgraph Channels["Alert Delivery"]
        INAPP["In-App Center + Web Audio Alarms"]
        WEBPUSH["Browser Notification / Web Push"]
        SMTP["SMTP Email (optional)"]
        TG["Telegram Bot API (optional)"]
    end

    subgraph Frontend["React + TypeScript + Vite SPA"]
        UI["11 Responsive Pages · Dark/Light Theme · PWA"]
    end

    WIN & MAC & LNX -->|"HTTPS · X-Device-Key"| API
    DEMO -->|"Bearer JWT (is_demo only)"| API
    API --> AUTH --> SVC
    SVC --> PG
    SVC --> ML
    SVC --> WS --> UI
    SCHED --> PG
    SCHED --> WS
    SCHED --> INAPP & WEBPUSH & SMTP & TG
    UI <-->|"REST + WebSocket"| API
```

---

## Database ER Diagram

```mermaid
erDiagram
    users ||--|| user_preferences : has
    users ||--o{ devices : owns
    users ||--o{ notifications : receives
    users ||--o{ scheduled_reminders : configures
    users ||--o{ recommendations : receives
    users ||--o{ push_subscriptions : registers
    users ||--o{ password_reset_tokens : requests
    users ||--o{ pairing_tokens : creates
    devices ||--o{ device_credentials : authenticates_with
    devices ||--o{ battery_readings : reports
    devices ||--o{ charging_sessions : logs
    devices ||--o{ predictions : generates
    devices ||--o{ notifications : triggers
    charging_sessions ||--o{ battery_readings : groups
    charging_sessions ||--o{ predictions : contextualizes
```

---

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, Framer Motion, Lucide React, Recharts, React Router 7, TanStack Query 5, `qrcode.react`, PWA (`manifest.json` + `sw.js`)
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, WebSockets, Argon2id (`argon2-cffi`), JWT (`PyJWT`), sliding-window rate limiter
- **Database:** PostgreSQL 16 (Docker Compose / production) with SQLite zero-config support for local development & tests
- **Machine Learning:** scikit-learn, pandas, NumPy, Joblib (`DummyRegressor`, `Ridge`, `RandomForestRegressor`, `GradientBoostingRegressor`)
- **Notifications:** Backend scheduler loop, Web Audio API synthesized alarm tones (`pulse_chime`, `horizon_bell`, `crisp_sonar`, `gentle_rise`), Browser Notification API / VAPID Web Push (`pywebpush`), SMTP Email, Telegram Bot API
- **Device Agent:** Standalone lightweight Python CLI (`agent/`) with `psutil`, macOS `pmset`/`ioreg`, Windows WMI probes, exponential backoff, offline buffering, and QR token claiming

---

## Application Pages

1. **Landing Page** (`/`) — Animated brand mark, hero with clearly labelled Demo Preview, How It Works, Features, AI Engine explanation, Device Compatibility, FAQ, and Footer.
2. **Authentication** (`/auth`) — Register, Login, Logout, Forgot Password, Reset Password (Argon2id + JWT).
3. **Dashboard** (`/dashboard`) — KPI cards, weekly activity chart, upcoming completion predictions, device grid, charging behaviour insights, recent notifications.
4. **Device Management** (`/devices`) — Register device, one-time API key modal, QR pairing token modal, privacy permission toggles (temperature/health), target % slider, key rotation, delete, Demo Mode toggle, agent setup guide.
5. **Live Battery Monitoring** (`/monitor`) — WebSocket live stream, multi-device switcher, custom SVG `BatteryGauge`, live battery curve, countdown timer, explicit `DEMO MODE` banner when viewing simulated devices.
6. **AI Charging Prediction** (`/predictions`) — Interactive predictor with uncertainty interval bar, confidence score, synthetic data disclosure banner, 4-model benchmark table, RMSE chart, feature importances, and slice error analysis.
7. **Notification & Alarm Center** (`/notifications`) — Inbox with filter/snooze/dismiss/read-all, Sound Alarm Studio (4 custom synthesized tones + preview + volume + autoplay caveat), alert type toggles, channel configuration status, and Scheduled Reminders CRUD.
8. **Charging History** (`/history`) — Searchable, filterable (device, status, live/simulated), sortable, paginated session table + CSV export.
9. **Analytics & Insights** (`/analytics`) — Daily/Weekly/Monthly activity, overnight frequency, duration distribution, post-target plug-in trend, time-of-day pattern, 12-week calendar heatmap, device comparison table, and Weekly Charging Report.
10. **AI Charging Recommendations** (`/recommendations`) — Evidence-backed personalized cards (citing exact recorded counts/averages), Charging Habit Score breakdown, refresh, and dismiss.
11. **User Settings** (`/settings`) — Profile, timezone, dark/light theme, default charging targets, password change, data retention, JSON data export, and permanent account deletion.

Plus slide-over **AI Charging Assistant** grounded strictly in the user's database records.

---

## ML Pipeline & Benchmark Summary

Training command (runs automatically inside Docker build and locally):

```bash
cd backend
.venv/bin/python -m app.ml.train
```

- **Split Strategy:** `GroupShuffleSplit` by `device_id` (78% train / 22% test — zero device or session overlap). Preprocessing (`SimpleImputer`, `StandardScaler`, `OneHotEncoder`) is fit strictly on the training split.
- **Dataset:** 4,576 observation rows across 575 simulated CC-CV charging sessions (`3,567` train / `1,009` test).
- **Disclosure:** Bootstrapped on **physics-informed synthetic data** because insufficient real completed sessions exist. Do **not** treat synthetic metrics as validated real-world accuracy.

| Model | MAE (min) | 95% CI (MAE) | RMSE (min) | R² | Inference (ms/sample) | Size |
| --- | ---: | :---: | ---: | ---: | ---: | ---: |
| Baseline Mean | 21.23 | [20.23, 22.14] | 27.31 | -0.0238 | 0.0022 | 5 KB |
| Baseline Ridge Linear | 3.93 | [3.71, 4.13] | 5.48 | 0.9588 | 0.0035 | 6 KB |
| Random Forest Regressor | 1.98 | [1.82, 2.17] | 3.73 | 0.9809 | 0.0304 | 10.1 MB |
| **Gradient Boosting Regressor** *(selected)* | **1.93** | **[1.79, 2.09]** | **3.23** | **0.9857** | **0.0040** | **516 KB** |

Full evaluation artifacts are written to `backend/app/ml/artifacts/` (`model.joblib`, `metadata.json`, `eval_report.json`, `synthetic_charging_data.csv`).

---

## REST API Overview

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | DB, ML artifact, SMTP/Telegram/Web Push status |
| `POST` | `/api/auth/register` | Public | Register user (Argon2id hashed password) |
| `POST` | `/api/auth/login` | Public | Authenticate & receive signed JWT |
| `GET` | `/api/auth/me` | Bearer | Current user & preferences |
| `PATCH` | `/api/auth/profile` | Bearer | Update profile name/timezone |
| `POST` | `/api/auth/change-password` | Bearer | Verify old password & rotate hash |
| `POST` | `/api/auth/forgot-password` | Public | Create time-limited reset token |
| `POST` | `/api/auth/reset-password` | Public | Reset password with single-use token |
| `PATCH` | `/api/auth/preferences` | Bearer | Update theme, alarm, channel & privacy prefs |
| `GET` | `/api/auth/export-data` | Bearer | Export account records as JSON |
| `DELETE` | `/api/auth/account` | Bearer | Permanently delete user & cascade data |
| `GET/POST` | `/api/devices` | Bearer | List or register devices (returns one-time `cw_...` key) |
| `GET/PATCH/DELETE` | `/api/devices/{id}` | Bearer | Read, update permissions/target, or delete device |
| `POST` | `/api/devices/{id}/rotate-key` | Bearer | Revoke old keys & issue new key |
| `POST` | `/api/devices/pairing-tokens` | Bearer | Generate 15-min QR pairing token |
| `POST` | `/api/devices/pair` | Pairing token | Claim QR token & receive device key |
| `POST` | `/api/battery/readings` | `X-Device-Key` or Bearer (demo only) | Ingest battery reading, update session, prediction & WS |
| `GET` | `/api/battery/{id}/latest` | Bearer | Latest reading |
| `GET` | `/api/battery/{id}/history` | Bearer | Time-series readings |
| `POST/DELETE` | `/api/battery/demo/setup`, `/api/battery/demo` | Bearer | Seed or clear explicitly labelled Demo Mode |
| `POST` | `/api/battery/demo/tick` | Bearer | Advance simulated demo devices by one tick |
| `GET` | `/api/charging-sessions` | Bearer | Searchable, filterable, sortable, paginated history |
| `GET` | `/api/charging-sessions/export` | Bearer | Download sessions as CSV |
| `GET` | `/api/predictions/model/info` | Public | Active ML metadata, benchmarks & slice metrics |
| `POST/GET` | `/api/predictions/{id}`, `/{id}/latest` | Bearer | Generate or fetch latest ETA prediction |
| `GET/PATCH/DELETE` | `/api/notifications`, `/{id}` | Bearer | List, read/unread/snooze/dismiss, delete |
| `POST` | `/api/notifications/test-alarm` | Bearer | Dispatch backend test alarm |
| `GET/POST/PATCH/DELETE` | `/api/notifications/reminders` | Bearer | Recurring scheduled reminders |
| `GET` | `/api/analytics/overview`, `/trends`, `/weekly-report` | Bearer | KPIs, distributions, heatmap, comparison, report |
| `GET/POST/PATCH` | `/api/recommendations`, `/refresh`, `/{id}/dismiss` | Bearer | Evidence-backed charging insights |
| `POST` | `/api/assistant/ask` | Bearer | Data-grounded AI Charging Assistant |
| `WS` | `/ws?token=<JWT>` | JWT query param | Real-time telemetry & alarm notifications |

Interactive OpenAPI docs are served at `http://localhost:8000/docs`.

---

## Local Development Setup

### 1. Environment Variables

```bash
cp .env.example .env
# Edit SECRET_KEY to a long random value in production
```

### 2. Backend (FastAPI + ML)

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.ml.train
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:5173`. Vite proxies `/api` and `/ws` to `http://127.0.0.1:8000`.

### Installable iOS and Android Apps

ChargeWise has Capacitor 8 projects in `frontend/ios` and `frontend/android`. The native shell loads `https://chargewise-pink.vercel.app`, so frontend changes appear after Vercel deploys them without rebuilding or reinstalling the app. The app still needs internet access to load the site and use the API. Native code, plugin, icon, splash, and permission changes still need a new app build. Capacitor describes `server.url` as a live-reload option rather than a production deployment mode, so confirm the store's current review requirements before submitting this remote-loaded build.

The repository already includes Android and iOS app icon/splash asset catalogs, the Internet permission for Android, and the Capacitor Device plugin used for genuine foreground battery readings. On a Mac with Xcode installed and an Android machine with Android Studio plus the Android SDK installed, run from `frontend/`:

```bash
npm install
npm run cap:sync
npm run cap:ios      # opens the iOS project in Xcode
npm run cap:android  # opens the Android project in Android Studio
npm run cap:apk      # builds an installable Android debug APK
npm run cap:aab      # builds an Android release bundle; Play publishing needs signing
```

For iOS, select a simulator or connected iPhone in Xcode and run the `App` target. For App Store/TestFlight distribution, select your Apple development team and signing profile in Xcode, then archive the `App` target. For Android, `npm run cap:apk` writes `frontend/android/app/build/outputs/apk/debug/app-debug.apk`; install it on a test phone with `adb install -r android/app/build/outputs/apk/debug/app-debug.apk`. Before publishing, configure a private Android upload key in the Gradle signing setup and build `npm run cap:aab`; never commit the keystore or passwords.

On first use, sign in and open **Devices → Connect This Phone**. The native app creates a device registration and reports the phone's native battery level and charging state immediately and every 30 seconds while the app is open. Android and iOS may pause apps in the background; use the Android automation or iPhone Shortcuts instructions in Device Management for background reporting. If the Vercel site is unreachable, the native shell shows a local retry screen; API and sign-in still require a network connection.

Google sign-in currently uses the existing Firebase Web SDK. Keep `chargewise-pink.vercel.app` in Firebase Authentication's authorized domains. The repository does not include native Firebase app configuration (`google-services.json` or `GoogleService-Info.plist`), so native Google OAuth behavior is not verified. If Google blocks the embedded web sign-in on a device, add the Android and iOS Firebase apps, configure their OAuth client IDs and URL schemes, and wire a native Firebase authentication plugin before store release. Email/password and the backend's existing Firebase-token exchange remain unchanged.

### Google Sign-In Setup

ChargeWise uses Firebase Authentication for Google sign-in, then exchanges the verified Firebase ID token for a normal ChargeWise session. In the Firebase console for project `chargewise-ai`:

1. Open **Authentication → Sign-in method** and enable **Google**.
2. Under **Authentication → Settings → Authorized domains**, add `chargewise-pink.vercel.app`. Add `localhost` and the Mac's current LAN host (for example, `192.168.1.5`) for local development.
3. In the Google OAuth web client used by Firebase, add `https://chargewise-pink.vercel.app/__/auth/handler` as an authorized redirect URI. The Vercel rewrites proxy Firebase's `/__/auth/*` helper and `/__/firebase/init.json` under the ChargeWise origin; the production Firebase `authDomain` is set to `chargewise-pink.vercel.app` to avoid Chrome blocking third-party auth storage.
4. Keep `FIREBASE_PROJECT_ID=chargewise-ai` in the backend environment. The backend verifies Firebase ID tokens against Google's rotating public signing keys; no service-account private key is needed.

The Google button uses a redirect flow on phones and a popup on desktop browsers. If the Mac's LAN address changes, update the authorized domain in Firebase before signing in from the phone.

#### Open ChargeWise on your phone

Run `./start.sh` from the project folder on your Mac. It listens on the local network and prints the Mac's Wi-Fi address. Connect your phone to the same Wi-Fi, then open the printed `http://<mac-wifi-address>:5173` address in Safari or Chrome and sign in. Keep `./start.sh` running while you use ChargeWise from the phone; `localhost` on the phone points to the phone itself, so use the Mac's Wi-Fi address.

To add a deployed ChargeWise site to the phone's Home Screen as an installable app, serve the site over HTTPS. On iPhone, open it in Safari and choose **Share → Add to Home Screen**. On Android, open it in Chrome and choose **Install app** or **Add to Home screen**.

### 4. Device Monitoring Agent

See [agent/README.md](agent/README.md) for Windows, macOS, and Linux setup, `--inspect`, API-key streaming, and QR pairing instructions.

### 5. Docker Compose (PostgreSQL 16 + Backend + Nginx Frontend)

```bash
cp .env.example .env
docker compose up --build
```

- Web UI: `http://localhost:3000`
- Backend API / Docs: `http://localhost:8000/docs`
- PostgreSQL: `localhost:5432`

## Deploy to Vercel

The root `vercel.json` deploys the Vite frontend and FastAPI backend as two Vercel Services under one HTTPS domain. `/api/*` and `/ws` route to FastAPI; other paths route to the frontend. Vercel Services are currently in beta and available on all plans. See [Vercel Services](https://vercel.com/docs/services).

### Configure the Vercel project

1. Commit and push the deployment files to the Git repository, then import that repository in Vercel. Keep the project root set to the repository root so Vercel can read `vercel.json`.
2. Create a persistent PostgreSQL database through a Vercel Marketplace provider. Do not use the default SQLite URL in production; Vercel function filesystems are not durable between instances.
3. Add these backend environment variables in Vercel for Production. Use a separate PostgreSQL database for Preview deployments:

   ```text
   ENVIRONMENT=production
   DEBUG=false
   SECRET_KEY=<a unique random secret, at least 32 characters>
   DATABASE_URL=<your PostgreSQL connection URL>
   FIREBASE_PROJECT_ID=chargewise-ai
   ENABLE_BACKGROUND_SCHEDULER=false
   ENABLE_DESKTOP_AUDIO=false
   ```

   Generate a secret locally with `openssl rand -hex 32`. The app accepts PostgreSQL URLs using either the `postgres://` or `postgresql://` scheme and converts them to the installed psycopg driver.
4. Leave `VITE_API_URL` and `VITE_WS_URL` unset. The frontend uses same-origin `/api` and `/ws` routes through the Vercel rewrites.
5. After the first deployment, add the production Vercel hostname (for example, `your-project.vercel.app`) to Firebase Console → Authentication → Settings → Authorized domains. Google sign-in will reject the deployed origin until Firebase allows it.
6. Open the deployment URL and check `/api/health`, sign in with Google, then reload a nested route such as `/dashboard` to confirm SPA routing.

### Vercel runtime notes

- Vercel Functions are request-driven, so the in-process scheduler is skipped there. Scheduled reminders and background alarm dispatch need a Vercel Schedule or separate worker before they can run reliably.
- Vercel cannot read the Mac that hosts the function. For live Mac battery readings, keep the ChargeWise device agent running on the Mac and point it at the deployed API.
- Vercel supports WebSockets, but this app currently keeps connections in process memory. For reliable live broadcasts when Vercel uses multiple function instances, add a shared Redis/pub-sub service.
- Custom ringtone files are stored on local disk today. Use durable object storage such as Vercel Blob before relying on uploaded ringtones in production.

---

## Running Tests

```bash
# Backend + ML + WebSocket + Integration
cd backend && .venv/bin/pytest -v

# Device Monitoring Agent
cd agent && ../backend/.venv/bin/python -m unittest -v test_agent.py

# Frontend Unit Tests & Production Build
cd frontend && npm run test && npm run build
```

---

## Security & Data Integrity Commitments

- Passwords hashed with **Argon2id**; plaintext passwords never stored.
- Device API keys stored exclusively as **HMAC-SHA256** hashes and displayed once upon creation/rotation.
- Real devices reject user-JWT telemetry submissions (`403 Forbidden`) to prevent spoofed readings.
- Strict per-user ownership isolation verified on every REST endpoint and WebSocket connection.
- Optional integrations (SMTP, Telegram, VAPID Web Push) transparently report configuration status in `/api/health` and `/api/notifications/push-config`.
- Missing OS sensors (temperature, battery health, cycles) stay `null` and display as **Not reported**.
- Browser autoplay policies are documented honestly whenever sound playback is blocked.
