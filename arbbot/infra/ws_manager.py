from __future__ import annotations

import asyncio
import logging
from typing import Iterable, Sequence

from bithumb.websockets.public_ws import BithumbWSClient

from ..core.orderbook_cache import OrderbookCache
from ..core.volatility_cache import VolatilityCache

logger = logging.getLogger(__name__)


class WSManager:
    """Coordinates public WebSocket subscriptions for orderbooks and tickers."""

    def __init__(
        self,
        orderbook_cache: OrderbookCache,
        volatility_cache: VolatilityCache,
        *,
        orderbook_markets: Sequence[str],
        ticker_markets: Sequence[str],
        debug: bool = False,
    ) -> None:
        self._orderbook_cache = orderbook_cache
        self._volatility_cache = volatility_cache
        self._orderbook_markets = list(orderbook_markets)
        self._ticker_markets = list(ticker_markets)
        self._tasks: list[asyncio.Task] = []
        self._ob_client = BithumbWSClient()
        self._ticker_client = BithumbWSClient()
        self._debug = debug
        self._orderbook_updates = 0
        self._ticker_updates = 0

    async def start(self) -> None:
        if self._tasks:
            return
        logger.info(
            "Starting WS consumers: %s orderbook markets, %s ticker markets",
            len(self._orderbook_markets),
            len(self._ticker_markets),
        )
        self._tasks = [
            asyncio.create_task(self._consume_orderbooks(), name="ws-orderbooks"),
            asyncio.create_task(self._consume_tickers(), name="ws-tickers"),
        ]

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

    async def _consume_orderbooks(self) -> None:
        markets = self._orderbook_markets
        if not markets:
            logger.warning("No orderbook markets configured for WS consumption")
            return
        logger.info("Subscribing to %d orderbook markets via WS", len(markets))
        async for orderbook in self._ob_client.subscribe_orderbook(markets):
            await self._orderbook_cache.update(orderbook)
            self._orderbook_updates += 1
            if self._orderbook_updates == 1:
                logger.info("Received first orderbook snapshot from %s", orderbook.market)
            if self._debug:
                logger.debug(
                    "Orderbook update %s ts=%s bid=%s ask=%s",
                    orderbook.market,
                    orderbook.timestamp,
                    orderbook.orderbook_units[0].bid_price if orderbook.orderbook_units else None,
                    orderbook.orderbook_units[0].ask_price if orderbook.orderbook_units else None,
                )

    async def _consume_tickers(self) -> None:
        markets = self._ticker_markets
        if not markets:
            logger.warning("No ticker markets configured for WS consumption")
            return
        logger.info("Subscribing to %d ticker markets via WS", len(markets))
        async for ticker in self._ticker_client.subscribe_ticker(markets):
            await self._volatility_cache.update_from_ticker(ticker)
            self._ticker_updates += 1
            if self._ticker_updates == 1:
                logger.info("Received first ticker update from %s", ticker.market)
            if self._debug:
                logger.debug(
                    "Ticker update %s price=%.2f ts=%s",
                    ticker.market,
                    ticker.trade_price,
                    ticker.timestamp,
                )
