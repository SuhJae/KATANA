from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(slots=True)
class AccountBalance:
    currency: str
    balance: float
    locked: float
    avg_buy_price: float
    avg_buy_price_modified: bool
    unit_currency: str


@dataclass(slots=True)
class OrderChance:
    market: str
    bid_fee: float
    ask_fee: float
    maker_fee: Optional[float]
    bid_available: float
    ask_available: float
    bid_min_total: float = 0.0


@dataclass(slots=True)
class AssetPosition:
    currency: str
    balance: float
    locked: float


@dataclass(slots=True)
class AssetEvent:
    assets: Sequence[AssetPosition]
    timestamp: int
