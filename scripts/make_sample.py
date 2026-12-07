"""Zip one hour of captured data (every table) plus the logs, keeping the folder layout.

    python scripts/make_sample.py                         # last complete UTC hour
    python scripts/make_sample.py --hour 2026-12-03T02    # a specific UTC hour
    python scripts/make_sample.py --hours 3               # the last 3 complete hours
    python scripts/make_sample.py --hour 2026-12-04T12 --minutes 10 --required \
        --features-hours 3 --out sample_data/raw_sample.zip  # the committed sample (a few MB)

--minutes keeps only part files that start in the first N minutes (files are flushed every
60 s, so each is about a minute). --required keeps only the BTCUSDT tables the features use.
--features-hours also writes the last N hours of data/features/features_dev.parquet to
sample_data/features/, so the models can be run without building features:
    python -m research.ridge --features sample_data/features --out sample_data/results

Safe to run while the collectors are running: it only reads finished Parquet files
(never *.tmp) and skips the collectors' lock files.
"""

from __future__ import annotations

import argparse
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REQUIRED = {"bbo", "trades", "depth", "book"}


def hour_dirs(start: datetime, hours: int) -> list[tuple[str, str]]:
    return [((start + timedelta(hours=i)).strftime("%Y-%m-%d"), (start + timedelta(hours=i)).strftime("%H"))
            for i in range(hours)]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hour", help="first UTC hour, e.g. 2026-12-03T02 (default: last complete hour)")
    p.add_argument("--hours", type=int, default=1, help="how many hours (default 1)")
    p.add_argument("--data", default=str(REPO / "data"))
    p.add_argument("--logs", default=str(REPO / "logs"))
    p.add_argument("--out", default=None, help="zip path (default: sample_<hour>.zip in the repo)")
    p.add_argument("--minutes", type=int, default=None, help="only part files starting in the first N minutes")
    p.add_argument("--required", action="store_true", help="only BTCUSDT bbo/trades/depth/book")
    p.add_argument("--features-hours", type=float, default=None,
                   help="also write the last N hours of data/features/features_dev.parquet to sample_data/features/")
    args = p.parse_args()

    if args.hour:
        start = datetime.strptime(args.hour, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)
    else:
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        start = now - timedelta(hours=args.hours)
    data, logs = Path(args.data), Path(args.logs)
    out = Path(args.out) if args.out else REPO / f"sample_{start:%Y-%m-%dT%H}_{args.hours}h.zip"

    wanted = set(hour_dirs(start, args.hours))
    n_files = n_bytes = 0
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as zf:   # Parquet is already compressed
        for f in sorted(data.rglob("*.parquet")):
            rel = f.relative_to(data)          # table/venue/symbol/date/hour/part.parquet
            if args.required and (rel.parts[0] not in REQUIRED or "BTCUSDT" not in rel.parts):
                continue
            if args.minutes is not None:
                first_us = int(f.name.split("-")[1])
                if not (start.timestamp() * 1e6 <= first_us < start.timestamp() * 1e6 + args.minutes * 60e6):
                    continue
            if len(rel.parts) >= 3 and (rel.parts[-3], rel.parts[-2]) in wanted:
                zf.write(f, Path("data") / rel)
                n_files += 1
                n_bytes += f.stat().st_size
        for f in sorted(logs.rglob("*")):
            if f.is_file() and f.suffix != ".lock" and (args.minutes is None or f"{start:%Y-%m-%d}" in f.name):
                zf.write(f, Path("logs") / f.relative_to(logs))

    if n_files == 0:
        print(f"No data files found for {start:%Y-%m-%d %H}:00 UTC (+{args.hours}h) under {data}")
    print(f"Wrote {out}  ({n_files} data files, {n_bytes / 1e6:.1f} MB of data, "
          f"UTC {start:%Y-%m-%d %H}:00 + {args.minutes if args.minutes is not None else 60 * args.hours} min)")
    if args.features_hours:
        import pandas as pd
        src = data / "features" / "features_dev.parquet"
        df = pd.read_parquet(src)
        df = df[df.t >= df.t.max() - args.features_hours * 3600]
        dst = REPO / "sample_data" / "features" / "features_dev.parquet"
        dst.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(dst, index=False)
        print(f"Wrote {dst}  ({len(df):,} rows, {dst.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
