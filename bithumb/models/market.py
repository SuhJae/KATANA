from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(slots=True)
class MarketInfo:
    market: str
    korean_name: str
    english_name: str
    market_warning: str


@dataclass(slots=True)
class Ticker:
    market: str
    trade_price: float
    opening_price: float
    high_price: float
    low_price: float
    change: str
    change_price: float
    change_rate: float
    trade_volume: float
    acc_trade_price_24h: float
    acc_trade_volume_24h: float
    highest_52_week_price: float
    lowest_52_week_price: float
    timestamp: int


@dataclass(slots=True)
class OrderbookUnit:
    ask_price: float
    bid_price: float
    ask_size: float
    bid_size: float


@dataclass(slots=True)
class Orderbook:
    market: str
    timestamp: int
    total_ask_size: float
    total_bid_size: float
    orderbook_units: Sequence[OrderbookUnit]
