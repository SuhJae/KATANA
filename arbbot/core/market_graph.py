from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Sequence

from bithumb.models import MarketInfo

from .config_loader import Config, TokenRule


@dataclass(frozen=True)
class MarketMetadata:
    code: str
    base_asset: str
    quote_asset: str
    bid_fee: float
    ask_fee: float
    min_total: float


@dataclass(frozen=True)
class MarketEdge:
    market_code: str
    from_asset: str
    to_asset: str
    direction: str  # "buy" or "sell"
    quote_asset: str
    bid_fee: float
    ask_fee: float
    min_total: float


class MarketGraph:
    """Graph of tradable edges built from exchange markets."""

    def __init__(self, edges: Sequence[MarketEdge]):
        self._edges = list(edges)
        self._by_source: Dict[str, List[MarketEdge]] = {}
        for edge in edges:
            self._by_source.setdefault(edge.from_asset, []).append(edge)

    @classmethod
    def build(
        cls,
        markets: Sequence[MarketInfo],
        config: Config,
    ) -> "MarketGraph":
        tokens = config.tokens
        edges: List[MarketEdge] = []
        for market in markets:
            if "-" not in market.market:
                continue
            quote, base = market.market.split("-")
            token_rule = tokens.get(base)
            if quote not in config.min_order.quote_min_notional:
                continue
            if not token_rule or not token_rule.enabled:
                continue
            fee_rate = cls._resolve_fee(quote)
            min_total = config.min_order.quote_min_notional.get(quote, 0.0)
            metadata = MarketMetadata(
                code=market.market,
                base_asset=base,
                quote_asset=quote,
                bid_fee=fee_rate,
                ask_fee=fee_rate,
                min_total=min_total,
            )
            # Quote -> Base (buy base using quote)
            edges.append(
                MarketEdge(
                    market_code=metadata.code,
                    from_asset=quote,
                    to_asset=base,
                    direction="buy",
                    quote_asset=quote,
                    bid_fee=metadata.bid_fee,
                    ask_fee=metadata.ask_fee,
                    min_total=metadata.min_total,
                )
            )
            # Base -> Quote (sell base into quote)
            edges.append(
                MarketEdge(
                    market_code=metadata.code,
                    from_asset=base,
                    to_asset=quote,
                    direction="sell",
                    quote_asset=quote,
                    bid_fee=metadata.bid_fee,
                    ask_fee=metadata.ask_fee,
                    min_total=metadata.min_total,
                )
            )
        return cls(edges)

    def out_edges(self, asset: str) -> Sequence[MarketEdge]:
        return self._by_source.get(asset, [])

    @property
    def edges(self) -> Sequence[MarketEdge]:
        return tuple(self._edges)

    @staticmethod
    def _resolve_fee(quote_asset: str) -> float:
        if quote_asset in {"USDC", "BTC"}:
            return 0.0
        if quote_asset == "KRW":
            return 0.0004
        return 0.0004
