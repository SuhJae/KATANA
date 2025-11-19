from __future__ import annotations

import logging
from typing import List, Sequence

from bithumb.client import BithumbRESTClient
from bithumb.models import MarketInfo, Orderbook

logger = logging.getLogger(__name__)


class RestBootstrapper:
    """Wrapper around BithumbRESTClient for startup-time discovery."""

    def __init__(self) -> None:
        self._client = BithumbRESTClient()

    async def __aenter__(self) -> "RestBootstrapper":
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def fetch_markets(self) -> Sequence[MarketInfo]:
        return await self._client.public.get_markets(is_details=True)

    async def fetch_orderbooks(self, markets: Sequence[str]) -> Sequence[Orderbook]:
        if not markets:
            return []
        books: List[Orderbook] = []
        chunk_size = 20
        for idx in range(0, len(markets), chunk_size):
            chunk = markets[idx : idx + chunk_size]
            try:
                payload = await self._client.public.get_orderbook(chunk)
                books.extend(payload)
            except Exception as exc:  # pragma: no cover - network guard
                logger.warning("Failed to fetch orderbook chunk %s: %s", chunk, exc)
        return books
