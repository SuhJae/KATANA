from __future__ import annotations

from typing import Iterable, Sequence, TYPE_CHECKING

from ..models import MarketInfo, Orderbook, OrderbookUnit, Ticker, TradeTick
from ..utils import clean_params

if TYPE_CHECKING:  # pragma: no cover
    from ..client import BithumbRESTClient


class BithumbPublicEndpoints:
    """Public REST endpoints exposed by Bithumb."""

    def __init__(self, client: "BithumbRESTClient"):
        self._client = client

    async def get_markets(self, is_details: bool = False) -> Sequence[MarketInfo]:
        params = {"isDetails": str(is_details).lower()}
        payload = await self._client._request("GET", "/v1/market/all", params=params)
        return [
            MarketInfo(
                market=item.get("market", ""),
                korean_name=item.get("korean_name", ""),
                english_name=item.get("english_name", ""),
                market_warning=item.get("market_warning", "NONE"),
            )
            for item in payload
        ]

    async def get_ticker(self, markets: Iterable[str]) -> Sequence[Ticker]:
        params = {"markets": ",".join(markets)}
        payload = self._as_sequence(await self._client._request("GET", "/v1/ticker", params=params))
        return [
            Ticker(
                market=item.get("market", ""),
                trade_price=float(item.get("trade_price", 0)),
                opening_price=float(item.get("opening_price", 0)),
                high_price=float(item.get("high_price", 0)),
                low_price=float(item.get("low_price", 0)),
                change=item.get("change", ""),
                change_price=float(item.get("change_price", 0)),
                change_rate=float(item.get("change_rate", 0)),
                trade_volume=float(item.get("trade_volume", 0)),
                acc_trade_price_24h=float(item.get("acc_trade_price_24h", 0)),
                acc_trade_volume_24h=float(item.get("acc_trade_volume_24h", 0)),
                highest_52_week_price=float(item.get("highest_52_week_price", 0)),
                lowest_52_week_price=float(item.get("lowest_52_week_price", 0)),
                timestamp=int(item.get("timestamp", 0)),
            )
            for item in payload
        ]

    async def get_orderbook(self, markets: Iterable[str]) -> Sequence[Orderbook]:
        params = {"markets": ",".join(markets)}
        payload = self._as_sequence(await self._client._request("GET", "/v1/orderbook", params=params))
        orderbooks: list[Orderbook] = []
        for item in payload:
            units = [
                OrderbookUnit(
                    ask_price=float(unit.get("ask_price", 0)),
                    bid_price=float(unit.get("bid_price", 0)),
                    ask_size=float(unit.get("ask_size", 0)),
                    bid_size=float(unit.get("bid_size", 0)),
                )
                for unit in item.get("orderbook_units", [])
            ]
            orderbooks.append(
                Orderbook(
                    market=item.get("market", ""),
                    timestamp=int(item.get("timestamp", 0)),
                    total_ask_size=float(item.get("total_ask_size", 0)),
                    total_bid_size=float(item.get("total_bid_size", 0)),
                    orderbook_units=units,
                )
            )
        return orderbooks

    async def get_recent_trades(
        self,
        market: str,
        *,
        to: str | None = None,
        count: int | None = None,
        cursor: str | None = None,
        days_ago: int | None = None,
    ) -> Sequence[TradeTick]:
        params = clean_params(
            {
                "market": market,
                "to": to,
                "count": count,
                "cursor": cursor,
                "daysAgo": days_ago,
            }
        )
        payload = self._as_sequence(await self._client._request("GET", "/v1/trades/ticks", params=params))
        return [
            TradeTick(
                market=item.get("market", market),
                trade_price=float(item.get("trade_price", 0)),
                trade_volume=float(item.get("trade_volume", 0)),
                prev_closing_price=float(item.get("prev_closing_price", 0)),
                change_price=float(item.get("change_price", 0)),
                ask_bid=item.get("ask_bid", ""),
                trade_date_utc=item.get("trade_date_utc", ""),
                trade_time_utc=item.get("trade_time_utc", ""),
                timestamp=int(item.get("timestamp", 0)),
            )
            for item in payload
        ]

    def _as_sequence(self, payload):
        if isinstance(payload, list):
            return payload
        if payload is None:
            return []
        return [payload]
