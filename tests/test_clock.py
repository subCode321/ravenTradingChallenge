import time

from collector.clock import FILETIME_UNIX_EPOCH, filetime_to_unix_us, now_us


def test_filetime_conversion():
    assert filetime_to_unix_us(FILETIME_UNIX_EPOCH) == 0
    # 2026-12-02 00:00:00 UTC = 1_796_169_600 s after the Unix epoch
    ft = FILETIME_UNIX_EPOCH + 1_796_169_600 * 10_000_000 + 1234 * 10
    assert filetime_to_unix_us(ft) == 1_796_169_600_000_000 + 1234


def test_selected_clock_agrees_with_python():
    assert abs(now_us() - time.time_ns() // 1000) < 50_000
