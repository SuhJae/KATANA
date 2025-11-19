from __future__ import annotations

from typing import Any


class BithumbError(Exception):
    """Base exception for all Bithumb wrapper errors."""


class BithumbAPIError(BithumbError):
    """Represents an error returned by the Bithumb API."""

    def __init__(self, code: str, message: str, payload: Any | None = None):
        self.code = code
        self.message = message
        self.payload = payload
        super().__init__(f"{code}: {message}")


class BithumbRateLimitError(BithumbError):
    """Raised when the rate limiter cannot be satisfied in time."""


class BithumbAuthenticationError(BithumbError):
    """Raised when authentication credentials are missing or invalid."""
