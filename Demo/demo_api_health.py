from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime

from bithumb.client import BithumbRESTClient
from bithumb.credentials import load_credentials
from bithumb.exceptions import BithumbAPIError

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("api-health")
TEST_MARKET = os.getenv("BITHUMB_TEST_MARKET", "KRW-USDT")


async def main_async() -> None:
    creds = load_credentials(os.getenv("BITHUMB_CREDENTIALS_PATH"))
    async with BithumbRESTClient(access_key=creds.access_key, secret_key=creds.secret_key) as client:
        await exercise_public_endpoints(client)
        await exercise_private_endpoints(client)


async def exercise_public_endpoints(client: BithumbRESTClient) -> None:
    logger.info("Fetching market catalog ...")
    markets = await client.public.get_markets(is_details=True)
    logger.info("Markets retrieved: %d", len(markets))

    logger.info("Fetching ticker for %s", TEST_MARKET)
    ticker = await client.public.get_ticker([TEST_MARKET])
    if ticker:
        entry = ticker[0]
        logger.info(
            "Ticker %s price=%s high=%s low=%s change=%s",
            entry.market,
            entry.trade_price,
            entry.high_price,
            entry.low_price,
            entry.change,
        )

    logger.info("Fetching orderbook for %s", TEST_MARKET)
    book = await client.public.get_orderbook([TEST_MARKET])
    if book:
        logger.info(
            "Orderbook levels: %d top bid=%s top ask=%s",
            len(book[0].orderbook_units),
            book[0].orderbook_units[0].bid_price,
            book[0].orderbook_units[0].ask_price,
        )

    logger.info("Fetching recent trades for %s", TEST_MARKET)
    trades = await client.public.get_recent_trades(TEST_MARKET, count=5)
    if trades:
        last = trades[0]
        logger.info(
            "Last trade %s price=%s volume=%s",
            datetime.fromtimestamp(last.timestamp / 1000),
            last.trade_price,
            last.trade_volume,
        )


async def exercise_private_endpoints(client: BithumbRESTClient) -> None:
    logger.info("Fetching account balances ...")
    accounts = await client.private.get_accounts()
    for account in accounts:
        logger.info(
            "Balance %s total=%s locked=%s",
            account.currency,
            account.balance,
            account.locked,
        )

    logger.info("Checking orders chance for %s (limit)", TEST_MARKET)
    chance = await client.private.get_orders_chance(TEST_MARKET)
    logger.info(
        "Orders chance %s bid_fee=%s ask_fee=%s",
        chance.market,
        chance.bid_fee,
        chance.ask_fee,
    )

    logger.info("Fetching open orders (state=wait)")
    orders = await client.private.get_orders(state="wait", market=TEST_MARKET)
    logger.info("Open orders: %d", len(orders))
    if orders:
        first = orders[0]
        try:
            detail = await client.private.get_order(uuid=first.uuid)
            logger.info("Order detail: %s state=%s price=%s remaining=%s", detail.uuid, detail.state, detail.price, detail.remaining_volume)
        except BithumbAPIError as exc:
            logger.warning("Failed to fetch order detail uuid=%s error=%s", first.uuid, exc.message)


def main() -> None:
    try:
        asyncio.run(main_async())
    except BithumbAPIError as exc:
        logger.error("API error: code=%s message=%s payload=%s", exc.code, exc.message, exc.payload)
    except KeyboardInterrupt:
        logger.info("Test aborted by user")


if __name__ == "__main__":
    main()
