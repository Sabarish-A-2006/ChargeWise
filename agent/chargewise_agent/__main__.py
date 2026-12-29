from __future__ import annotations

import argparse
import json
import logging
import sys

from chargewise_agent.battery import BatteryUnavailableError, UnsupportedPlatformError, read_battery_snapshot
from chargewise_agent.client import claim_pairing_token
from chargewise_agent.config import load_config, save_config
from chargewise_agent.runner import run_agent


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="chargewise-agent",
        description="ChargeWise AI lightweight cross-platform battery monitoring agent",
    )
    parser.add_argument("--config", default=None, help="Path to JSON config file (default: ./config.json)")
    parser.add_argument("--api-url", default=None, help="ChargeWise backend URL (e.g. http://localhost:8000)")
    parser.add_argument("--key", default=None, help="Device API key (cw_...)")
    parser.add_argument("--interval", type=int, default=None, help="Polling interval in seconds (5-600)")
    parser.add_argument("--once", action="store_true", help="Collect and send a single reading, then exit")
    parser.add_argument("--inspect", action="store_true", help="Print detected OS battery snapshot without sending")
    parser.add_argument("--pair", default=None, help="Claim a QR pairing token and save config.json")
    parser.add_argument("--name", default=None, help="Optional device name when using --pair")
    parser.add_argument("--type", default="laptop", choices=["laptop", "smartphone", "tablet", "wearable", "other"])
    parser.add_argument("--debug", action="store_true", help="Enable verbose debug logging")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if args.inspect:
        try:
            snap = read_battery_snapshot()
            print(json.dumps(snap.to_payload(), indent=2))
            sys.exit(0)
        except (UnsupportedPlatformError, BatteryUnavailableError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)

    if args.pair:
        api_url = args.api_url or "http://localhost:8000"
        res = claim_pairing_token(api_url, args.pair, name=args.name, device_type=args.type)
        out_path = args.config or "config.json"
        save_config(out_path, api_url, res["api_key"], args.interval or 30)
        print(f"Paired device '{res['device']['name']}' (prefix {res['key_prefix']}). Saved config to {out_path}.")
        sys.exit(0)

    config = load_config(
        config_path=args.config,
        api_url_override=args.api_url,
        device_key_override=args.key,
        interval_override=args.interval,
    )
    sys.exit(run_agent(config, once=args.once))


if __name__ == "__main__":
    main()
