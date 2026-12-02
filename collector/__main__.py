"""Entry point:  python -m collector --config config/collector.toml"""

import argparse
import asyncio
import logging

from .app import keep_awake, log_environment, run, setup_logging
from .config import load_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture live Binance BTC market data to Parquet.")
    parser.add_argument("--config", default="config/collector.toml", help="path to the TOML config")
    args = parser.parse_args()

    settings = load_settings(args.config)
    setup_logging(settings.log_dir)
    log = logging.getLogger("collector")
    if settings.extra:
        log.warning("ignoring unknown config keys: %s", sorted(settings.extra))
    log_environment(settings)
    if settings.keep_awake and keep_awake():
        log.info("Windows sleep disabled while the collector runs")
    log.info("press Ctrl+C to stop")
    try:
        asyncio.run(run(settings))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
