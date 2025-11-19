from __future__ import annotations

import asyncio
import logging
import os

from bithumb.authentication import BithumbAuth
from bithumb.client import BithumbRESTClient
from bithumb.credentials import load_credentials
from bithumb.exceptions import BithumbAPIError
from bithumb.models import OrderRequest
from bithumb.monitor import AccountMonitor

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("order-event-test")
MARKET = "KRW-BTC"
TARGET_KRW = float(os.getenv("BITHUMB_TEST_KRW", "6000"))


async def main_async() -> None:
    creds = load_credentials(os.getenv("BITHUMB_CREDENTIALS_PATH"))
    auth = BithumbAuth(creds.access_key, creds.secret_key)
    monitor = AccountMonitor(creds, auth)

    @monitor.on_order
    async def handle_order(event):
        logger.info("Order event: %s state=%s rem=%s", event.market, event.state, event.remaining_volume)

    @monitor.on_asset
    def handle_asset(event):
        logger.info("Asset update with %d currencies", len(event.assets))

    async with monitor, BithumbRESTClient(access_key=creds.access_key, secret_key=creds.secret_key) as client:
        ticker = await client.public.get_ticker([MARKET])
        if not ticker:
            logger.error("No ticker data for %s", MARKET)
            return
        price = ticker[0].trade_price
        volume = round(TARGET_KRW / price, 8)
        order = OrderRequest(
            market=MARKET,
            side="bid",
            volume=volume,
            price=price,
            order_type="limit",
        )
        logger.info("Placing %.8f BTC @ %.0f KRW (~%.0f KRW)", volume, price, TARGET_KRW)
        try:
            response = await client.private.create_order(order)
        except BithumbAPIError as exc:
            logger.error("Order placement failed: %s", exc.message)
            return
        logger.info("Order placed: %s", response.order_id)
        await asyncio.sleep(5)
        try:
            await client.private.cancel_order(order_id=response.order_id)
            logger.info("Cancel request sent for %s", response.order_id)
        except BithumbAPIError as exc:
            logger.error("Cancel failed: %s", exc.message)
        await asyncio.sleep(5)


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
