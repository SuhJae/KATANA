from __future__ import annotations

from typing import Iterable, Sequence, TYPE_CHECKING

from ..models import AccountBalance, OrderChance, OrderRequest, OrderResponse, OrderStatus
from ..utils import clean_params

if TYPE_CHECKING:  # pragma: no cover
    from ..client import BithumbRESTClient


class BithumbPrivateEndpoints:
    """Private REST endpoints requiring authentication."""

    def __init__(self, client: "BithumbRESTClient"):
        self._client = client

    async def get_accounts(self) -> Sequence[AccountBalance]:
        payload = await self._client._request("GET", "/v1/accounts", private=True)
        return [
            AccountBalance(
                currency=item.get("currency", ""),
                balance=float(item.get("balance", 0)),
                locked=float(item.get("locked", 0)),
                avg_buy_price=float(item.get("avg_buy_price", 0)),
                avg_buy_price_modified=bool(item.get("avg_buy_price_modified", False)),
                unit_currency=item.get("unit_currency", ""),
            )
            for item in payload
        ]

    async def get_orders_chance(self, market: str) -> OrderChance:
        params = {"market": market}
        payload = await self._client._request("GET", "/v1/orders/chance", params=params, private=True)
        market_state = payload.get("market", {})
        ask_account = payload.get("ask_account", {})
        bid_account = payload.get("bid_account", {})
        return OrderChance(
            market=market_state.get("id", market),
            bid_fee=float(payload.get("bid_fee", 0)),
            ask_fee=float(payload.get("ask_fee", 0)),
            maker_fee=float(payload.get("maker_fee", 0)) if payload.get("maker_fee") is not None else None,
            bid_available=float(bid_account.get("balance", 0)),
            ask_available=float(ask_account.get("balance", 0)),
            bid_min_total=float(market_state.get("bid", {}).get("min_total", 0)),
        )

    async def get_order(self, uuid: str | None = None, identifier: str | None = None) -> OrderStatus:
        params = clean_params({"uuid": uuid, "identifier": identifier})
        payload = await self._client._request("GET", "/v1/order", params=params, private=True)
        return self._parse_order_status(payload)

    async def get_orders(
        self,
        *,
        state: str | None = None,
        states: Iterable[str] | None = None,
        market: str | None = None,
        page: int | None = None,
        limit: int | None = None,
        order_by: str | None = None,
    ) -> Sequence[OrderStatus]:
        params = clean_params(
            {
                "state": state,
                "states": ",".join(states) if states else None,
                "market": market,
                "page": page,
                "limit": limit,
                "order_by": order_by,
            }
        )
        payload = await self._client._request("GET", "/v1/orders", params=params, private=True)
        return [self._parse_order_status(item) for item in payload]

    async def create_order(self, order: OrderRequest) -> OrderResponse:
        body = {
            "market": order.market,
            "side": order.side,
            "volume": order.volume,
            "price": order.price,
            "order_type": order.order_type,
        }
        payload = await self._client._request("POST", "/v2/orders", json=clean_params(body), private=True)
        return self._parse_order_response(payload)

    async def cancel_order(self, order_id: str) -> dict:
        params = {"order_id": order_id}
        payload = await self._client._request("DELETE", "/v2/order", params=params, private=True)
        return payload

    def _parse_order_status(self, payload: dict) -> OrderStatus:
        return OrderStatus(
            uuid=payload.get("uuid", ""),
            market=payload.get("market", ""),
            side=payload.get("side", ""),
            ord_type=payload.get("ord_type", ""),
            price=float(payload.get("price", 0)),
            avg_price=float(payload.get("avg_price", 0)),
            state=payload.get("state", ""),
            created_at=payload.get("created_at", ""),
            volume=float(payload.get("volume", 0)),
            remaining_volume=float(payload.get("remaining_volume", 0)),
            executed_volume=float(payload.get("executed_volume", 0)),
            trades_count=int(payload.get("trades_count", 0)),
        )

    def _parse_order_response(self, payload: dict) -> OrderResponse:
        return OrderResponse(
            order_id=payload.get("order_id", "") or payload.get("uuid", ""),
            market=payload.get("market", ""),
            side=payload.get("side", ""),
            order_type=payload.get("order_type", ""),
            created_at=payload.get("created_at", ""),
        )
