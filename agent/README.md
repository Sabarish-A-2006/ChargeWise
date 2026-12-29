# ChargeWise AI Device Monitoring Agent

Lightweight Python agent that reads real OS battery telemetry and pushes encrypted-key-authenticated readings to your ChargeWise AI backend.

## Supported Platforms

| OS | Battery % & AC Status | Charging State | Temperature / Health / Cycles |
| --- | --- | --- | --- |
| **Windows 10/11** | `psutil` | `psutil` | Battery health & cycle count via WMI/PowerShell when exposed by firmware; temperature omitted (`null`) unless exposed |
| **macOS** | `pmset -g batt` + `ioreg` | `ioreg AppleSmartBattery` / `pmset` | Temperature, cycle count, health %, voltage & amperage parsed from `AppleSmartBattery` when present |
| **Linux** | `psutil` (`/sys/class/power_supply`) | `psutil` | Omitted (`null`) unless exposed |
| **Android** | Future extension | — | — |

The agent **never invents** battery health, temperature, or cycle counts when an operating system does not report them.

## Installation

```bash
cd agent
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Quick Start

1. Register a device in ChargeWise AI (**Devices → Register Device**) and copy the one-time API key (`cw_...`).
2. Inspect your local battery without sending anything:

```bash
python -m chargewise_agent --inspect
```

3. Copy `config.example.json` to `config.json` and paste your API key (or use environment variables):

```bash
python -m chargewise_agent --api-url http://localhost:8000 --key cw_your_key --interval 30
```

4. Or pair directly using a QR pairing token generated in the web app:

```bash
python -m chargewise_agent --pair <pairing_token> --api-url http://localhost:8000 --name "Work Laptop"
```

## Environment Variables

- `CHARGEWISE_API_URL` – Backend URL (default: `http://localhost:8000`)
- `CHARGEWISE_DEVICE_KEY` – Device API key (`cw_...`)
- `CHARGEWISE_POLL_INTERVAL` – Polling interval in seconds (default: `30`, min `5`, max `600`)
