from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

from itertools import islice

from rich import box
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table

from bithumb.websockets import BithumbWSClient

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)
console = Console()


async def stream_orderbook() -> None:
    """Stream the KRW-BTC order book and render a live TUI view."""
    ws = BithumbWSClient()
    logger.info("Subscribing to KRW-BTC order book updates")
    depth = int(os.getenv("BITHUMB_TUI_DEPTH", "15"))
    refresh_hz = float(os.getenv("BITHUMB_TUI_REFRESH", "8"))
    with Live(console=console, refresh_per_second=refresh_hz, screen=True) as live:
        async for snapshot in ws.subscribe_orderbook(["KRW-BTC"]):
            if not snapshot.orderbook_units:
                logger.debug("Received empty snapshot, skipping")
                continue
            timestamp_ms = snapshot.timestamp
            try:
                timestamp = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc).isoformat()
            except (OverflowError, OSError, ValueError):
                logger.debug("Invalid timestamp %s received, using raw milliseconds", timestamp_ms)
                timestamp = f"unix:{timestamp_ms}"

            live.update(render_orderbook(snapshot, timestamp, depth))


def render_orderbook(snapshot, timestamp: str, depth: int) -> Panel:
    """Return a rich Panel containing an order book table."""
    table = Table(
        show_header=True,
        header_style="bold magenta",
        box=box.SIMPLE_HEAD,
        padding=(0, 1),
    )
    table.add_column("Ask Size (BTC)", justify="right", style="red")
    table.add_column("Ask Price (KRW)", justify="right", style="bright_red")
    table.add_column("Bid Price (KRW)", justify="right", style="bright_green")
    table.add_column("Bid Size (BTC)", justify="right", style="green")

    levels = list(islice(snapshot.orderbook_units, depth))
    for unit in levels:
        table.add_row(
            f"{unit.ask_size:.6f}",
            f"{unit.ask_price:,.0f}",
            f"{unit.bid_price:,.0f}",
            f"{unit.bid_size:.6f}",
        )

    title = f"KRW-BTC Depth {min(depth, len(snapshot.orderbook_units))}"
    subtitle = f"Updated {timestamp}"
    return Panel(table, title=title, subtitle=subtitle, border_style="cyan")


def main() -> None:
    try:
        asyncio.run(stream_orderbook())
    except KeyboardInterrupt:
        logger.info("Streaming cancelled by user")


if __name__ == "__main__":
    main()
