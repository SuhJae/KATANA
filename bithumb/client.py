from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from .authentication import BithumbAuth
from .endpoints import BithumbPrivateEndpoints, BithumbPublicEndpoints
from .exceptions import BithumbAPIError, BithumbAuthenticationError
from .rate_limit import RateLimiter
from .utils import clean_params, canonical_query, json_dumps
from .models import OrderRequest

logger = logging.getLogger(__name__)

BASE_URL = "https://api.bithumb.com"


class BithumbRESTClient:
    """Async REST client exposing public and private namespaces."""

    def __init__(
        self,
        access_key: str | None = None,
        secret_key: str | None = None,
        *,
        base_url: str = BASE_URL,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._client = client or httpx.AsyncClient(base_url=base_url, timeout=timeout)
        self._owns_client = client is None
        self.auth = BithumbAuth(access_key, secret_key) if access_key and secret_key else None
        self._public_limiter = RateLimiter(150, capacity=150)
        self._private_limiter = RateLimiter(140, capacity=140)
        self.public = BithumbPublicEndpoints(self)
        self.private = BithumbPrivateEndpoints(self)

    async def __aenter__(self) -> "BithumbRESTClient":
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: Any | None = None,
        private: bool = False,
    ) -> Any:
        limiter = self._private_limiter if private else self._public_limiter
        body_for_hash: str | None = None
        json_payload = json
        if private and isinstance(json, dict):
            cleaned = clean_params(json)
            json_payload = cleaned
            body_for_hash = canonical_query(cleaned)
        logger.debug(
            "REST request %s %s params=%s body=%s private=%s",
            method,
            path,
            params,
            body_for_hash or json,
            private,
        )
        await limiter.acquire()
        headers: dict[str, str] = {}
        if private:
            if not self.auth:
                raise BithumbAuthenticationError("Private endpoint requires credentials")
            auth_headers = self.auth.sign(method, path, params, body_for_hash)
            headers.update(auth_headers)
            logger.debug("Auth headers: %s", auth_headers)

        request_kwargs = {"params": params, "headers": headers, "json": json_payload or json}
        response = await self._client.request(method, path, **request_kwargs)
        logger.debug("REST response %s %s status=%s", method, path, response.status_code)
        data = response.json()
        if response.is_error:
            message = data.get("message") if isinstance(data, dict) else response.text
            code = data.get("status") if isinstance(data, dict) else str(response.status_code)
            logger.error(
                "REST error %s %s code=%s message=%s response=%s",
                method,
                path,
                code,
                message,
                response.text,
            )
            raise BithumbAPIError(code or str(response.status_code), message or "Unknown error", data)

        if isinstance(data, dict):
            status = data.get("status")
            if status not in (None, "0000", "success"):
                logger.error("API error payload %s %s status=%s", method, path, status)
                raise BithumbAPIError(status or "error", data.get("message", "API error"), data)
            if "data" in data:
                logger.debug("REST data payload keys=%s", list(data.keys()))
                return data["data"]
        return data

    async def simulate_order_roundtrip(
        self,
        market: str,
        *,
        min_total: float = 5000.0,
        minimum_liquidity: float = 1_000_000.0,
        min_levels_above: int = 10,
    ) -> int:
        """Place and cancel a low bid price based on live orderbook depth."""
        books = await self.public.get_orderbook([market])
        if not books:
            raise ValueError(f"No orderbook data for {market}")
        units = books[0].orderbook_units
        bids = [unit for unit in units if unit.bid_price > 0]
        if not bids:
            raise ValueError("No bid levels available")
        lowest_bid = min(bids, key=lambda unit: unit.bid_price)
        higher_levels = [unit for unit in bids if unit.bid_price > lowest_bid.bid_price]
        if len(higher_levels) < min_levels_above:
            raise ValueError("Not enough bid levels above the chosen price")
        total_liquidity = sum(unit.bid_price * unit.bid_size for unit in bids)
        if total_liquidity < minimum_liquidity:
            raise ValueError(
                f"Bid-side liquidity {total_liquidity:.0f} KRW below required {minimum_liquidity:.0f} KRW"
            )
        target_price = lowest_bid.bid_price
        volume = max(min_total / target_price, 0.0001)
        request = OrderRequest(
            market=market,
            side="bid",
            volume=round(volume, 8),
            price=round(target_price, 2),
            order_type="limit",
        )
        start = time.perf_counter()
        order = await self.private.create_order(request)
        await self.private.cancel_order(order_id=order.order_id)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return elapsed_ms
