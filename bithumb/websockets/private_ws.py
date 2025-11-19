from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
from collections.abc import AsyncIterator

import websockets

from ..authentication import BithumbAuth
from ..models import AssetEvent, AssetPosition, OrderEvent
from ..utils import generate_nonce

logger = logging.getLogger(__name__)

WS_PRIVATE_URL = os.getenv("BITHUMB_PRIVATE_WS_URL", "wss://ws-api.bithumb.com/websocket/v1/private")


class BithumbWSPrivateClient:
    """Authenticated WebSocket client for private account/order streams."""

    def __init__(
        self,
        auth: BithumbAuth,
        *,
        url: str = WS_PRIVATE_URL,
        reconnect_delay: float = 1.0,
        ping_interval: float = 10.0,
    ) -> None:
        self.auth = auth
        self.url = url
        self.reconnect_delay = reconnect_delay
        self.ping_interval = ping_interval

    async def subscribe_my_orders(self) -> AsyncIterator[OrderEvent]:
        async for message in self._stream("myOrder", [], self._parse_my_order):
            yield message

    async def subscribe_my_assets(self) -> AsyncIterator[AssetEvent]:
        async for message in self._stream("myAsset", [], self._parse_my_asset):
            yield message

    async def _stream(self, stream_type: str, markets: list[str], parser):
        request = self._build_request(stream_type, markets)
        while True:
            headers = self.auth.sign("GET", self.url, None, None)
            try:
                logger.debug("Private WS connect %s stream=%s", self.url, stream_type)
                async with websockets.connect(self.url, additional_headers=headers, ping_interval=None) as ws:
                    await ws.send(json.dumps(request))
                    logger.debug("Private WS subscribe payload sent: %s", request)
                    ping_task = asyncio.create_task(self._ping(ws))
                    try:
                        while True:
                            raw = await ws.recv()
                            if isinstance(raw, bytes):
                                raw = raw.decode()
                            data = json.loads(raw)
                            parsed = parser(data)
                            logger.debug("Private WS message %s", data.get("type"))
                            if parsed is not None:
                                yield parsed
                    finally:
                        ping_task.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await ping_task
            except (websockets.ConnectionClosed, OSError) as exc:
                logger.warning("Private WS connection lost stream=%s error=%s", stream_type, exc)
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
                logger.debug("Private WS ping loop stopping")
                return

    def _parse_my_order(self, data: dict) -> OrderEvent | None:
        if data.get("type") != "myOrder":
            return None
        trade_ts = data.get("trade_timestamp") or data.get("order_timestamp") or 0
        return OrderEvent(
            type=data.get("type", ""),
            uuid=data.get("uuid", ""),
            market=data.get("code", ""),
            side=data.get("ask_bid", ""),
            state=data.get("state", ""),
            price=float(data.get("price", 0)),
            volume=float(data.get("volume", 0)),
            remaining_volume=float(data.get("remaining_volume", 0)),
            executed_volume=float(data.get("executed_volume", 0)),
            trade_timestamp=int(trade_ts or 0),
        )

    def _parse_my_asset(self, data: dict) -> AssetEvent | None:
        if data.get("type") != "myAsset":
            return None
        assets = [
            AssetPosition(
                currency=item.get("currency", ""),
                balance=float(item.get("balance", 0)),
                locked=float(item.get("locked", 0)),
            )
            for item in data.get("assets", [])
        ]
        if not assets:
            return None
        return AssetEvent(
            assets=assets,
            timestamp=int(data.get("timestamp", 0)),
        )
