from __future__ import annotations

import asyncio
import logging
import os

from bithumb.client import BithumbRESTClient
from bithumb.credentials import load_credentials
from bithumb.exceptions import BithumbAPIError

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("roundtrip-demo")


async def main_async() -> None:
    creds = load_credentials(os.getenv("BITHUMB_CREDENTIALS_PATH"))
    async with BithumbRESTClient(access_key=creds.access_key, secret_key=creds.secret_key) as client:
        try:
            latency_ms = await client.simulate_order_roundtrip("KRW-USDT")
        except BithumbAPIError as exc:
            logger.error("Roundtrip failed: code=%s message=%s payload=%s", exc.code, exc.message, exc.payload)
            return
        except ValueError as exc:
            logger.error("Roundtrip aborted: %s", exc)
            return
        logger.info("Order roundtrip latency: %d ms", latency_ms)


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
