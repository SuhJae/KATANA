from __future__ import annotations

import asyncio
import logging
import os

from bithumb.client import BithumbRESTClient
from bithumb.credentials import load_credentials
from bithumb.exceptions import BithumbAPIError
from bithumb.models import OrderRequest

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("buy-btc-usdt")
BTC_USDT_MARKET = "USDT-BTC"
NOTIONAL_USDT = float(os.getenv("BITHUMB_USDT_NOTIONAL", "5"))


async def main_async() -> None:
    creds = load_credentials(os.getenv("BITHUMB_CREDENTIALS_PATH"))
    async with BithumbRESTClient(access_key=creds.access_key, secret_key=creds.secret_key) as client:
        chance = await client.private.get_orders_chance(BTC_USDT_MARKET)
        ticker = await client.public.get_ticker([BTC_USDT_MARKET])
        if not ticker:
            logger.error("No ticker data for %s", BTC_USDT_MARKET)
            return
        min_notional = max(chance.bid_min_total * 1.05, NOTIONAL_USDT)
        accounts = await client.private.get_accounts()
        usdt_account = next((acct for acct in accounts if acct.currency == "USDT"), None)
        if not usdt_account:
            logger.error("No USDT account available")
            return
        available_usdt = usdt_account.balance - usdt_account.locked
        if available_usdt < min_notional:
            logger.error(
                "Insufficient USDT balance %.2f; need at least %.2f after adjustment",
                available_usdt,
                min_notional,
            )
            return
        price = ticker[0].trade_price
        volume = round(min_notional / price, 8)
        order = OrderRequest(
            market=BTC_USDT_MARKET,
            side="bid",
            volume=volume,
            price=price,
            order_type="limit",
        )
        logger.info(
            "Placing order %.8f BTC @ %.2f USDT (%.2f USDT target, market min %.2f)",
            volume,
            price,
            min_notional,
            chance.bid_min_total,
        )
        try:
            result = await client.private.create_order(order)
        except BithumbAPIError as exc:
            logger.error("Order failed: %s", exc.message)
            return
        logger.info("Order placed: %s", result)


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
