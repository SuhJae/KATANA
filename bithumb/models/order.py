from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(slots=True)
class OrderRequest:
    market: str
    side: str
    volume: Optional[float]
    price: Optional[float]
    order_type: str


@dataclass(slots=True)
class OrderResponse:
    order_id: str
    market: str
    side: str
    order_type: str
    created_at: str


@dataclass(slots=True)
class OrderStatus:
    uuid: str
    market: str
    side: str
    ord_type: str
    price: float
    avg_price: float
    state: str
    created_at: str
    volume: float
    remaining_volume: float
    executed_volume: float
    trades_count: int


@dataclass(slots=True)
class OrderEvent:
    type: str
    uuid: str
    market: str
    side: str
    state: str
    price: float
    volume: float
    remaining_volume: float
    executed_volume: float
    trade_timestamp: int
