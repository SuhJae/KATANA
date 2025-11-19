from __future__ import annotations

import asyncio
import logging
import os

from rich import box
from rich.console import Console, Group
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from bithumb.authentication import BithumbAuth
from bithumb.credentials import load_credentials
from bithumb.monitor import AccountMonitor, AccountSnapshot

LOG_LEVEL = os.getenv("BITHUMB_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)
console = Console()


def build_monitor() -> AccountMonitor:
    cred_path = os.getenv("BITHUMB_CREDENTIALS_PATH")
    creds = load_credentials(cred_path)
    auth = BithumbAuth(creds.access_key, creds.secret_key)
    return AccountMonitor(creds, auth)


def render_dashboard(snapshot: AccountSnapshot) -> Layout:
    layout = Layout()
    layout.split_column(
        Layout(render_holdings_panel(snapshot), ratio=2),
        Layout(name="bottom", ratio=1),
    )
    layout["bottom"].split_row(
        Layout(render_open_orders_panel(snapshot), ratio=2),
        Layout(render_log_panel(snapshot), ratio=1),
    )
    return layout


def render_holdings_panel(snapshot: AccountSnapshot) -> Panel:
    table = Table(
        show_header=True,
        header_style="bold cyan",
        box=box.SIMPLE_HEAD,
        padding=(0, 1),
    )
    table.add_column("Currency", justify="left", style="magenta")
    table.add_column("Balance", justify="right")
    table.add_column("Locked", justify="right")
    table.add_column("Available", justify="right", style="green")

    for code in sorted(snapshot.balances.keys()):
        asset = snapshot.balances[code]
        available = asset.balance - asset.locked
        table.add_row(
            asset.currency,
            f"{asset.balance:.8f}",
            f"{asset.locked:.8f}",
            f"{available:.8f}",
        )

    cash_text = Text(f"KRW Available: {snapshot.cash_available:,.0f}₩", style="bold green")
    group = Group(table, cash_text)
    return Panel(group, title="Account Balances", subtitle=f"Updated {snapshot.last_asset_ts}", border_style="yellow")


def render_open_orders_panel(snapshot: AccountSnapshot) -> Panel:
    table = Table(
        show_header=True,
        header_style="bold white",
        box=box.SIMPLE_HEAD,
    )
    table.add_column("UUID", overflow="fold")
    table.add_column("Market", justify="left")
    table.add_column("Side", justify="center")
    table.add_column("Price", justify="right")
    table.add_column("Remaining", justify="right")
    table.add_column("State", justify="left")

    open_events = sorted(snapshot.open_orders, key=lambda e: e.trade_timestamp, reverse=True)
    if not open_events:
        table.add_row("-", "-", "-", "-", "-", "No active orders")
    else:
        for event in open_events[:20]:
            table.add_row(
                event.uuid[:8],
                event.market,
                event.side.upper(),
                f"{event.price:,.0f}",
                f"{event.remaining_volume:.8f}",
                event.state,
            )

    return Panel(table, title="Open Orders", subtitle=f"Last update {snapshot.last_order_ts}", border_style="blue")


def render_log_panel(snapshot: AccountSnapshot) -> Panel:
    table = Table(show_header=False, box=box.MINIMAL_DOUBLE_HEAD, padding=(0, 1))
    if not snapshot.order_log:
        table.add_row("Awaiting order events...")
    else:
        for line in list(snapshot.order_log)[:20]:
            table.add_row(line)
    return Panel(table, title="Order / Cancel Log", border_style="magenta")


async def run_dashboard() -> None:
    refresh_hz = float(os.getenv("BITHUMB_TUI_REFRESH", "5"))
    async with build_monitor() as monitor:
        with Live(console=console, refresh_per_second=refresh_hz, screen=True) as live:
            logger.info("Streaming account balances and order events")
            async for snapshot in monitor.watch():
                live.update(render_dashboard(snapshot))


def main() -> None:
    try:
        asyncio.run(run_dashboard())
    except KeyboardInterrupt:
        logger.info("Dashboard interrupted by user")


if __name__ == "__main__":
    main()
