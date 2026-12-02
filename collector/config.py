"""Load and validate the collector's TOML configuration."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ConnectionConfig:
    name: str
    venue: str
    url: str
    streams: tuple[str, ...]

    def full_url(self) -> str:
        """Combined-stream URL: <base>?streams=a/b/c (Binance's documented format)."""
        return f"{self.url}?streams={'/'.join(self.streams)}"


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
        conns.append(ConnectionConfig(c["name"], c["venue"], c["url"], streams))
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
