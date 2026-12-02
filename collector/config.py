"""Load and validate the collector's TOML configuration."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class BookConfig:
    """Settings for diff-depth streams kept as a local order book (see book.py)."""
    rule: str                       # "spot" or "futures": Binance's sync rules differ
    snapshot_url: str               # REST depth snapshot; {symbol} is filled in, upper case
    levels: int = 10                # how many levels per side to write out
    refresh_s: float = 1800.0       # re-seed from a fresh snapshot this often, with no gap
    min_fetch_interval_s: float = 2.0


@dataclass(frozen=True)
class ConnectionConfig:
    name: str
    venue: str
    url: str
    streams: tuple[str, ...]
    book: BookConfig | None = None
    protocol: str = "binance"               # "binance" (streams in the URL) or "bybit" (subscribe message)
    # Streams that are legitimately silent for long stretches (e.g. liquidations). They are
    # excluded from the silence watchdog and from "healthy"; put them on a connection that
    # also carries a steady stream, so a dead or mis-routed connection is still noticed.
    sparse_streams: tuple[str, ...] = ()

    def full_url(self) -> str:
        if self.protocol == "bybit":
            return self.url
        # Binance combined-stream URL: <base>?streams=a/b/c
        return f"{self.url}?streams={'/'.join(self.streams)}"

    @property
    def watched_streams(self) -> tuple[str, ...]:
        return tuple(s for s in self.streams if s not in self.sparse_streams)


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    log_dir: Path
    connections: tuple[ConnectionConfig, ...]
    flush_interval_s: float = 60.0
    stats_interval_s: float = 60.0
    silence_timeout_s: float = 60.0
    max_connection_age_s: float = 82800.0
    healthy_timeout_s: float = 30.0
    keep_awake: bool = True
    extra: dict = field(default_factory=dict)


def load_settings(path: str | Path) -> Settings:
    path = Path(path)
    with path.open("rb") as f:
        raw = tomllib.load(f)

    conns = []
    for c in raw.pop("connections", []):
        streams = tuple(s.strip() for s in c["streams"])
        if not streams:
            raise ValueError(f"connection {c['name']!r} has no streams")
        book = None
        if "book" in c:
            b = dict(c["book"])
            if b.get("rule") not in ("spot", "futures"):
                raise ValueError(f"connection {c['name']!r}: book.rule must be 'spot' or 'futures'")
            book = BookConfig(**b)
        protocol = c.get("protocol", "binance")
        if protocol not in ("binance", "bybit"):
            raise ValueError(f"connection {c['name']!r}: protocol must be 'binance' or 'bybit'")
        sparse = tuple(c.get("sparse_streams", ()))
        if not set(sparse) <= set(streams):
            raise ValueError(f"connection {c['name']!r}: sparse_streams must also be listed in streams")
        if sparse and set(sparse) == set(streams):
            raise ValueError(f"connection {c['name']!r}: needs at least one non-sparse stream to watch")
        conns.append(ConnectionConfig(c["name"], c["venue"], c["url"], streams, book, protocol, sparse))
    if not conns:
        raise ValueError("config has no [[connections]]")
    names = [c.name for c in conns]
    if len(set(names)) != len(names):
        raise ValueError(f"connection names must be unique: {names}")

    known = {
        "flush_interval_s", "stats_interval_s", "silence_timeout_s",
        "max_connection_age_s", "healthy_timeout_s", "keep_awake",
    }
    kwargs = {k: raw.pop(k) for k in list(raw) if k in known}
    data_dir = Path(raw.pop("data_dir", "data"))
    log_dir = Path(raw.pop("log_dir", "logs"))
    return Settings(data_dir=data_dir, log_dir=log_dir, connections=tuple(conns), extra=raw, **kwargs)
