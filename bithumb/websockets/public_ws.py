from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
from collections.abc import AsyncIterator, Iterable

import websockets

from ..models import Orderbook, OrderbookUnit, Ticker, TradeTick
from ..utils import generate_nonce

logger = logging.getLogger(__name__)

WS_PUBLIC_URL = os.getenv("BITHUMB_PUBLIC_WS_URL", "wss://ws-api.bithumb.com/websocket/v1")


class BithumbWSClient:
    """Async public WebSocket client with auto-reconnect."""

    def __init__(
        self,
        *,
        url: str = WS_PUBLIC_URL,
        reconnect_delay: float = 1.0,
        ping_interval: float = 10.0,
    ) -> None:
        self.url = url
        self.reconnect_delay = reconnect_delay
        self.ping_interval = ping_interval

    async def subscribe_ticker(self, markets: Iterable[str]) -> AsyncIterator[Ticker]:
        async for message in self._stream("ticker", markets, self._parse_ticker):
            yield message

    async def subscribe_trades(self, markets: Iterable[str]) -> AsyncIterator[TradeTick]:
        async for message in self._stream("trade", markets, self._parse_trade):
            yield message

    async def subscribe_orderbook(self, markets: Iterable[str]) -> AsyncIterator[Orderbook]:
        async for message in self._stream("orderbook", markets, self._parse_orderbook):
            yield message

    async def _stream(self, stream_type: str, markets: Iterable[str], parser):
        codes = list(markets)
        request = self._build_request(stream_type, codes)
        while True:
            try:
                logger.debug("WS connect %s stream=%s markets=%s", self.url, stream_type, codes)
                async with websockets.connect(self.url, ping_interval=None) as ws:
                    await ws.send(json.dumps(request))
                    logger.debug("WS subscribe payload sent: %s", request)
                    ping_task = asyncio.create_task(self._ping(ws))
                    try:
                        while True:
                            raw = await ws.recv()
                            if isinstance(raw, bytes):
                                raw = raw.decode()
                            data = json.loads(raw)
                            parsed = parser(data)
                            logger.debug("WS message type=%s stream=%s", data.get("type"), stream_type)
                            if parsed is not None:
                                yield parsed
                    finally:
                        ping_task.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await ping_task
            except asyncio.CancelledError:
                logger.debug("WS stream cancelled stream=%s", stream_type)
                raise
            except (websockets.ConnectionClosed, OSError) as exc:
                logger.warning("WS connection lost stream=%s error=%s", stream_type, exc)
                await asyncio.sleep(self.reconnect_delay)
                continue
            except Exception as exc:
                logger.exception("WS stream error stream=%s error=%s", stream_type, exc)
                await asyncio.sleep(self.reconnect_delay)
                continue

    def _build_request(self, stream_type: str, markets: list[str]) -> list[dict]:
        return [
            {"ticket": generate_nonce()},
            {
                "type": stream_type,
                "codes": markets,
                "isOnlySnapshot": False,
                "isOnlyRealtime": False,
                "level": 1,
            },
            {"format": "DEFAULT"},
        ]

    async def _ping(self, websocket):
        while True:
            try:
                await asyncio.sleep(self.ping_interval)
                await websocket.send("PING")
            except Exception:
                logger.debug("WS ping loop stopping")
                return

    def _parse_ticker(self, data: dict) -> Ticker | None:
        if data.get("type") != "ticker":
            return None
        return Ticker(
            market=data.get("code", ""),
            trade_price=float(data.get("trade_price", 0)),
            opening_price=float(data.get("opening_price", data.get("prev_closing_price", 0))),
            high_price=float(data.get("high_price", data.get("max_price", 0))),
            low_price=float(data.get("low_price", data.get("min_price", 0))),
            change=data.get("change", ""),
            change_price=float(data.get("change_price", 0)),
            change_rate=float(data.get("change_rate", 0)),
            trade_volume=float(data.get("trade_volume", 0)),
            acc_trade_price_24h=float(data.get("acc_trade_price_24h", 0)),
            acc_trade_volume_24h=float(data.get("acc_trade_volume_24h", 0)),
            highest_52_week_price=float(data.get("highest_52_week_price", 0)),
            lowest_52_week_price=float(data.get("lowest_52_week_price", 0)),
            timestamp=int(data.get("timestamp", 0)),
        )

    def _parse_trade(self, data: dict) -> TradeTick | None:
        if data.get("type") != "trade":
            return None
        return TradeTick(
            market=data.get("code", ""),
            trade_price=float(data.get("trade_price", 0)),
            trade_volume=float(data.get("trade_volume", 0)),
            prev_closing_price=float(data.get("prev_closing_price", 0)),
            change_price=float(data.get("change_price", 0)),
            ask_bid=data.get("ask_bid", ""),
            trade_date_utc=data.get("trade_date", ""),
            trade_time_utc=data.get("trade_time", ""),
            timestamp=int(data.get("trade_timestamp", 0)),
        )

    def _parse_orderbook(self, data: dict) -> Orderbook | None:
        if data.get("type") != "orderbook":
            return None
        units = [
            OrderbookUnit(
                ask_price=float(unit.get("ask_price", 0)),
                bid_price=float(unit.get("bid_price", 0)),
                ask_size=float(unit.get("ask_size", 0)),
                bid_size=float(unit.get("bid_size", 0)),
            )
            for unit in data.get("orderbook_units", [])
        ]
        return Orderbook(
            market=data.get("code", ""),
            timestamp=int(data.get("timestamp", 0)),
            total_ask_size=float(data.get("total_ask_size", 0)),
            total_bid_size=float(data.get("total_bid_size", 0)),
            orderbook_units=units,
        )
