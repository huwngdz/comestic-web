from __future__ import annotations

import argparse
import time
from pathlib import Path

import yaml

from scanner import SignalScanner


def load_config(config_path: str):
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_args():
    parser = argparse.ArgumentParser(description="Multi-exchange crypto signal bot")
    parser.add_argument("--config", required=True, help="Path to YAML config")
    parser.add_argument("--once", action="store_true", help="Run one scan then exit")
    return parser.parse_args()


def main():
    args = parse_args()
    config = load_config(args.config)
    scanner = SignalScanner(config)

    if args.once:
        alerts = scanner.run_scan_once()
        print(f"Scan done. Alerts: {len(alerts)}")
        return

    interval = int(config["runtime"]["scan_interval_seconds"])
    print(f"Signal bot started. Scan every {interval} seconds.")

    while True:
        alerts = scanner.run_scan_once()
        print(f"Scan done. Alerts: {len(alerts)}")
        time.sleep(interval)


if __name__ == "__main__":
    main()
