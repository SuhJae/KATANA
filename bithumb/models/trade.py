from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TradeTick:
    market: str
    trade_price: float
    trade_volume: float
    prev_closing_price: float
    change_price: float
    ask_bid: str
    trade_date_utc: str
    trade_time_utc: str
    timestamp: int
