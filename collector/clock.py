"""Receive-time clock: wall-clock microseconds since the Unix epoch (UTC).

Before Python 3.13, time.time() on Windows uses GetSystemTimeAsFileTime, which only
ticks every ~15.6 ms -- a third of a percent of the 5 s horizon, and coarse enough to blur
any latency or lead-lag analysis. On those versions we call the Windows API
GetSystemTimePreciseAsFileTime directly (~1 us resolution). Everywhere else
time.time_ns() is already precise.
"""

from __future__ import annotations

import sys
import time
from typing import Callable

# 100 ns intervals between 1601-01-01 (FILETIME epoch) and 1970-01-01 (Unix epoch)
FILETIME_UNIX_EPOCH = 116_444_736_000_000_000


def filetime_to_unix_us(filetime: int) -> int:
    return (filetime - FILETIME_UNIX_EPOCH) // 10


def _python_clock() -> int:
    return time.time_ns() // 1000


def _windows_precise_clock() -> Callable[[], int] | None:
    try:
        import ctypes
        fn = ctypes.windll.kernel32.GetSystemTimePreciseAsFileTime  # Windows 8+
    except (ImportError, AttributeError, OSError):
        return None
    fn.restype = None
    fn.argtypes = [ctypes.POINTER(ctypes.c_uint64)]
    buf = ctypes.c_uint64()   # FILETIME is two little-endian DWORDs == one uint64
    ref = ctypes.byref(buf)

    def now_us() -> int:
        fn(ref)
        return filetime_to_unix_us(buf.value)

    # Sanity check against Python's own clock before trusting it.
    if abs(now_us() - _python_clock()) > 100_000:
        return None
    return now_us


def select_clock() -> tuple[Callable[[], int], str, float]:
    """Return (now_us function, description, resolution in seconds)."""
    info = time.get_clock_info("time")
    if sys.platform == "win32" and info.resolution > 1e-4:
        precise = _windows_precise_clock()
        if precise is not None:
            return precise, "GetSystemTimePreciseAsFileTime (via ctypes)", 1e-6
    return _python_clock, info.implementation, info.resolution


now_us, CLOCK_NAME, CLOCK_RESOLUTION = select_clock()
