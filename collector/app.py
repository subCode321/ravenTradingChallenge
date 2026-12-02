"""Wire everything together: connections, periodic flush, periodic stats."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import logging.handlers
import platform
import sys
from pathlib import Path

from .clock import CLOCK_NAME, CLOCK_RESOLUTION
from .config import Settings
from .connection import supervise
from .stats import Stats
from .writer import ParquetSink

log = logging.getLogger("collector")


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    file = logging.handlers.TimedRotatingFileHandler(
        log_dir / "collector.log", when="midnight", utc=True, backupCount=30, encoding="utf-8")
    file.setFormatter(fmt)
    root.handlers[:] = [console, file]
    logging.getLogger("websockets").setLevel(logging.WARNING)


def keep_awake() -> bool:
    """Ask Windows not to sleep while this process runs. No-op elsewhere."""
    if sys.platform != "win32":
        return False
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED))


def log_environment(settings: Settings) -> None:
    log.info("python %s on %s; receive clock %s, resolution %.1e s",
             platform.python_version(), platform.platform(), CLOCK_NAME, CLOCK_RESOLUTION)
    if CLOCK_RESOLUTION > 1e-3:
        log.warning("receive-clock resolution is coarse (%.1f ms); timestamps will be quantised.",
                    CLOCK_RESOLUTION * 1e3)
    if "onedrive" in str(settings.data_dir.resolve()).lower():
        log.warning("data directory is inside OneDrive. Sync can lock files mid-write and will "
                    "upload gigabytes; move the project to a folder like C:\\dev instead.")
    log.info("writing to %s; %d connections: %s", settings.data_dir.resolve(), len(settings.connections),
             ", ".join(f"{c.name}[{', '.join(c.streams)}]" for c in settings.connections))


async def _every(seconds: float, stop: asyncio.Event, fn) -> None:
    while not stop.is_set():
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), seconds)
        await fn()


async def run(settings: Settings, stop: asyncio.Event | None = None) -> None:
    stop = stop or asyncio.Event()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    sink = ParquetSink(settings.data_dir)
    stats = Stats(settings.log_dir, settings.data_dir)
    stats.event("started", connections=[c.name for c in settings.connections])

    async def flush() -> None:
        await sink.flush()

    async def report() -> None:
        stats.report(sink.rows_written, sink.rows_pending, sink.write_errors)

    tasks = [asyncio.create_task(supervise(c, settings, sink, stats, stop), name=c.name)
             for c in settings.connections]
    tasks.append(asyncio.create_task(_every(settings.flush_interval_s, stop, flush), name="flush"))
    tasks.append(asyncio.create_task(_every(settings.stats_interval_s, stop, report), name="stats"))
    try:
        await asyncio.gather(*tasks)
    finally:
        for t in tasks:
            t.cancel()
        n = sink.flush_sync()
        log.info("stopped; final flush wrote %d rows (%d total)", n, sink.rows_written)
        stats.event("stopped", rows_written=sink.rows_written)
