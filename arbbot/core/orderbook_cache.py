from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

from bithumb.models import Orderbook, OrderbookUnit

from arbbot.utils.logging import debug_log

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrderbookLevel:
    price: float
    size: float


@dataclass(frozen=True)
class OrderbookSnapshot:
    market: str
    bids: Sequence[OrderbookLevel]
    asks: Sequence[OrderbookLevel]
    timestamp_ms: int


class OrderbookCache:
    """Thread-safe cache of the latest orderbooks."""

    def __init__(self) -> None:
        self._books: Dict[str, OrderbookSnapshot] = {}
        self._lock = asyncio.Lock()

    async def update(self, orderbook: Orderbook) -> None:
        units = orderbook.orderbook_units
        if orderbook.market.startswith("BTC-"):
            for unit in units[:3]:
                debug_log(
                    logger,
                    "RAW UNIT %s: bid_price=%r bid_size=%r ask_price=%r ask_size=%r",
                    orderbook.market,
                    unit.bid_price,
                    unit.bid_size,
                    unit.ask_price,
                    unit.ask_size,
                )
        raw_bids = [(unit.bid_price, unit.bid_size) for unit in units if unit.bid_price > 0 and unit.bid_size > 0]
        raw_asks = [(unit.ask_price, unit.ask_size) for unit in units if unit.ask_price > 0 and unit.ask_size > 0]
        bids = [
            OrderbookLevel(price=price, size=size)
            for price, size in sorted(raw_bids, key=lambda level: level[0], reverse=True)
        ]
        asks = [
            OrderbookLevel(price=price, size=size)
            for price, size in sorted(raw_asks, key=lambda level: level[0])
        ]
        if not bids or not asks:
            debug_log(logger, "Skipping market %s due to empty/zero prices", orderbook.market)
            return
        try:
            assert bids[0].price > 0, f"Invalid bid price for {orderbook.market}"
            assert asks[0].price > 0, f"Invalid ask price for {orderbook.market}"
        except AssertionError as exc:
            debug_log(logger, "%s; skipping market %s", exc, orderbook.market)
            return
        snapshot = OrderbookSnapshot(market=orderbook.market, bids=tuple(bids), asks=tuple(asks), timestamp_ms=orderbook.timestamp)
        async with self._lock:
            self._books[orderbook.market] = snapshot

    async def get_snapshot(self, market: str) -> Optional[OrderbookSnapshot]:
        async with self._lock:
            return self._books.get(market)

    async def snapshot_many(self, markets: Iterable[str]) -> Mapping[str, OrderbookSnapshot]:
        async with self._lock:
            return {market: self._books[market] for market in markets if market in self._books}

    async def markets(self) -> List[str]:
        async with self._lock:
            return list(self._books.keys())

    async def has_data(self) -> bool:
        async with self._lock:
            return bool(self._books)
