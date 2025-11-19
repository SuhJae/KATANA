from __future__ import annotations

import asyncio
import logging
import os

from bithumb.credentials import load_credentials
from bithumb.models import OrderRequest
from bithumb.client import BithumbRESTClient
from bithumb.exceptions import BithumbAPIError

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "DEBUG").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("order-demo")

# Hardcoded order parameters for reproducibility.
TARGET_MARKET = "KRW-USDT"
TARGET_PRICE = 1400.0
TARGET_AMOUNT_KRW = 10_000.0
CANCEL_DELAY = 5.0


def build_order_request() -> OrderRequest:
    volume = TARGET_AMOUNT_KRW / TARGET_PRICE
    volume = round(volume, 5)
    return OrderRequest(
        market=TARGET_MARKET,
        side="bid",
        volume=volume,
        price=TARGET_PRICE,
        order_type="limit",
    )


async def ensure_balance(client: BithumbRESTClient, required_krw: float) -> bool:
    accounts = await client.private.get_accounts()
    for account in accounts:
        if account.currency == "KRW":
            available = account.balance - account.locked
            if available >= required_krw:
                return True
            logger.error("Insufficient KRW balance %.0f; required %.0f", available, required_krw)
            return False
    logger.error("KRW wallet not found; cannot place order")
    return False


async def main_async() -> None:
    creds = load_credentials(os.getenv("BITHUMB_CREDENTIALS_PATH"))
    async with BithumbRESTClient(access_key=creds.access_key, secret_key=creds.secret_key) as client:
        order_request = build_order_request()
        required_krw = (order_request.volume or 0) * (order_request.price or 0)
        if not await ensure_balance(client, required_krw):
            return

        logger.info(
            "Placing order: %s %s volume=%s price=%s", order_request.market, order_request.side, order_request.volume, order_request.price
        )
        try:
            response = await client.private.create_order(order_request)
        except BithumbAPIError as exc:
            logger.error("Order rejected: code=%s message=%s payload=%s", exc.code, exc.message, exc.payload)
            return

        logger.info("Order raw response: %s", response)
        logger.info("Order placed: order_id=%s market=%s", response.order_id, response.market)

        logger.info("Waiting %.2f seconds before cancellation", CANCEL_DELAY)
        await asyncio.sleep(CANCEL_DELAY)

        logger.info("Cancelling order order_id=%s", response.order_id)
        try:
            cancel_resp = await client.private.cancel_order(order_id=response.order_id)
        except BithumbAPIError as exc:
            logger.error("Cancellation failed: code=%s message=%s payload=%s", exc.code, exc.message, exc.payload)
            return
        logger.info("Cancel response: %s", cancel_resp)


def main() -> None:
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        logger.info("Cancelled by user")


if __name__ == "__main__":
    main()
