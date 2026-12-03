"""Archive check against fake data.binance.vision files with planted differences."""

import hashlib
import io
import urllib.error
import zipfile

from collector.writer import ParquetSink
from research.archive_check import archive_url, run

US = 1_000_000
DAY0 = 1_796_256_000 * US          # 2026-12-03 00:00:00 UTC


def our_trade(agg_id, venue, price=100.0):
    t_ms = DAY0 // 1000 + agg_id * 1000
    return {"ts_local": t_ms * 1000 + 50_000, "ts_exchange": t_ms * 1000, "ts_trade": t_ms * 1000,
            "venue": venue, "symbol": "BTCUSDT", "agg_id": agg_id, "first_trade_id": agg_id,
            "last_trade_id": agg_id, "price": price, "qty": 0.5, "is_buyer_maker": agg_id % 2 == 0,
            "conn_id": "c", "recv_seq": agg_id}


def archive_zip(rows, futures: bool) -> bytes:
    lines = []
    if futures:
        lines.append("agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker")
    for agg_id in rows:
        t_ms = DAY0 // 1000 + agg_id * 1000
        t = t_ms if futures else t_ms * 1000          # spot archive: microseconds
        tail = "" if futures else ",True"
        lines.append(f"{agg_id},100.00000000,0.50000000,{agg_id},{agg_id},{t},{'true' if agg_id % 2 == 0 else 'false'}{tail}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.csv", "\n".join(lines) + "\n")
    return buf.getvalue()


def test_archive_check_counts_missing_and_mismatched(tmp_path):
    sink = ParquetSink(tmp_path / "data")
    for i in range(1, 201):
        if 50 <= i < 60:                     # planted: 10 spot trades never received
            continue
        sink.add("trades", our_trade(i, "binance_spot", price=101.0 if i == 120 else 100.0))  # 1 mismatch
    for i in range(1, 201):
        sink.add("trades", our_trade(i, "binance_um"))
    sink.write_batches(sink._take())

    files = {
        archive_url("binance_spot", "BTCUSDT", __import__("datetime").date(2026, 12, 3)): archive_zip(range(1, 301), False),
        archive_url("binance_um", "BTCUSDT", __import__("datetime").date(2026, 12, 3)): archive_zip(range(1, 301), True),
    }

    def fetch(url):
        if url.endswith(".CHECKSUM"):
            blob = files[url[: -len(".CHECKSUM")]]
            return f"{hashlib.sha256(blob).hexdigest()}  x.zip".encode()
        if url not in files:
            raise urllib.error.HTTPError(url, 404, "not found", None, None)
        return files[url]

    report = run(tmp_path / "data", tmp_path / "archive", None, fetch=fetch)
    # spot: window ids 1..200 -> 200 in archive, 190 received, 10 missing, 1 mismatched
    assert "| binance_spot | BTCUSDT | 2026-12-03 |" in report
    spot_line = next(l for l in report.splitlines() if l.startswith("| binance_spot | BTCUSDT"))
    assert "| 200 | 190 | 10 | 0 | 1 |" in spot_line
    um_line = next(l for l in report.splitlines() if l.startswith("| binance_um | BTCUSDT"))
    assert "| 200 | 200 | 0 | 0 | 0 |" in um_line
    assert "| binance_spot |" in report.split("When we were blind")[1]   # the missing run is listed
