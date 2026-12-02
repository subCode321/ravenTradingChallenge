"""Entry point:  python -m collector --config config/collector.toml"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from .app import keep_awake, log_environment, run, setup_logging
from .config import load_settings


class SingleInstance:
    """Exclusive lock on <log_dir>/collector.lock so the same config never runs twice
    (e.g. a background task and a manually opened window). Released when the process
    exits, including on a crash."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fh = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.path, "a+")
        try:
            if sys.platform == "win32":
                import msvcrt
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return False
        self._fh = fh
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture live Binance BTC market data to Parquet.")
    parser.add_argument("--config", default="config/collector.toml", help="path to the TOML config")
    args = parser.parse_args()

    settings = load_settings(args.config)
    lock = SingleInstance(settings.log_dir / "collector.lock")
    if not lock.acquire():
        print(f"Another collector is already running with {args.config} "
              f"(lock held on {lock.path}). Not starting a second copy.", file=sys.stderr)
        sys.exit(3)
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
