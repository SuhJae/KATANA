from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import toml


@dataclass(slots=True)
class Credentials:
    access_key: str
    secret_key: str


def load_credentials(path: Optional[str] = None) -> Credentials:
    """Load Bithumb credentials from a TOML file."""
    file_path = Path(path or "credentials.toml")
    if not file_path.exists():
        raise FileNotFoundError(
            f"Credentials file '{file_path}' not found. Copy credentials.example.toml and fill in your keys."
        )
    data = toml.load(file_path)
    section = data.get("bithumb")
    if not section:
        raise KeyError("Missing [bithumb] section in credentials file")
    access_key = section.get("access_key")
    secret_key = section.get("secret_key")
    if not access_key or not secret_key:
        raise ValueError("Both access_key and secret_key must be provided in credentials file")
    return Credentials(access_key=access_key, secret_key=secret_key)
