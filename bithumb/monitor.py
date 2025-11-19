from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import inspect
from typing import Any, Awaitable, Callable, Deque, Dict, Iterable, List, Tuple

from .authentication import BithumbAuth
from .client import BithumbRESTClient
from .credentials import Credentials
from .models import AccountBalance, AssetEvent, AssetPosition, OrderEvent, OrderStatus
from .websockets.private_ws import BithumbWSPrivateClient


def _iso_from_ms(ms: int) -> str:
    try:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return f"unix:{ms}"


def _now_ms() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp() * 1000)


def _balance_to_position(balance: AccountBalance) -> AssetPosition:
    return AssetPosition(currency=balance.currency, balance=balance.balance, locked=balance.locked)


def _status_to_event(status: OrderStatus) -> OrderEvent:
    return OrderEvent(
        type="rest_init",
        uuid=status.uuid,
        market=status.market,
        side=status.side,
        state=status.state,
        price=status.price,
        volume=status.volume,
        remaining_volume=status.remaining_volume,
        executed_volume=status.executed_volume,
        trade_timestamp=0,
    )


@dataclass(frozen=True)
class AccountSnapshot:
    balances: Dict[str, AssetPosition]
    cash_available: float
    open_orders: List[OrderEvent]
    order_log: Tuple[str, ...]
    last_asset_ts: str
    last_order_ts: str


class AccountMonitor:
    """Maintains a live, read-only view of balances and orders using REST + WebSocket data."""

    def __init__(self, credentials: Credentials, auth: BithumbAuth, *, log_size: int = 100) -> None:
        self._creds = credentials
        self._auth = auth
        self._balances: Dict[str, AssetPosition] = {}
        self._last_asset_ts = "bootstrapping"
        self._open_orders: Dict[str, OrderEvent] = {}
        self._last_order_ts = "bootstrapping"
        self._order_log: Deque[str] = deque(maxlen=log_size)
        self._cash_available = 0.0
        self._lock = asyncio.Lock()
        self._queue: asyncio.Queue[None] = asyncio.Queue(maxsize=1)
        self._tasks: list[asyncio.Task] = []
        self._started = False
        self._listeners: Dict[str, list[Callable[..., Any]]] = {
            "asset": [],
            "order": [],
            "snapshot": [],
        }

    def _decorator(self, event_type: str):
        def wrapper(func: Callable[..., Any]):
            self._listeners[event_type].append(func)
            return func

        return wrapper

    def on_asset(self, func: Callable[..., Any] | None = None):
        decorator = self._decorator("asset")
        if func is not None:
            return decorator(func)
        return decorator

    def on_order(self, func: Callable[..., Any] | None = None):
        decorator = self._decorator("order")
        if func is not None:
            return decorator(func)
        return decorator

    def on_snapshot(self, func: Callable[..., Any] | None = None):
        decorator = self._decorator("snapshot")
        if func is not None:
            return decorator(func)
        return decorator

    async def __aenter__(self) -> "AccountMonitor":
        await self.start()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.close()

    async def start(self) -> None:
        if self._started:
            return
        await self._bootstrap_state()
        self._tasks = [
            asyncio.create_task(self._asset_loop(), name="bithumb-assets"),
            asyncio.create_task(self._order_loop(), name="bithumb-orders"),
        ]
        self._started = True

    async def close(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        self._started = False

    async def snapshot(self) -> AccountSnapshot:
        async with self._lock:
            balances = {code: replace(asset) for code, asset in self._balances.items()}
            open_orders = [replace(order) for order in self._open_orders.values()]
            order_log = tuple(self._order_log)
            return AccountSnapshot(
                balances=balances,
                cash_available=self._cash_available,
                open_orders=open_orders,
                order_log=order_log,
                last_asset_ts=self._last_asset_ts,
                last_order_ts=self._last_order_ts,
            )

    async def watch(self):
        """Async iterator yielding snapshots whenever state changes."""
        while True:
            await self._queue.get()
            yield await self.snapshot()

    async def _bootstrap_state(self) -> None:
        async with BithumbRESTClient(
            access_key=self._creds.access_key, secret_key=self._creds.secret_key
        ) as client:
            balances = await client.private.get_accounts()
            open_orders = await client.private.get_orders(state="wait")
        timestamp_ms = _now_ms()
        async with self._lock:
            self._sync_balances_from_rest(balances)
            self._last_asset_ts = _iso_from_ms(timestamp_ms)
            self._sync_orders_from_rest(open_orders)
            if self._open_orders:
                self._last_order_ts = self._last_asset_ts
        self._notify()

    def _sync_balances_from_rest(self, balances: Iterable[AccountBalance]) -> None:
        for balance in balances:
            self._balances[balance.currency] = _balance_to_position(balance)
        krw = self._balances.get("KRW")
        self._cash_available = max((krw.balance - krw.locked), 0.0) if krw else 0.0

    def _sync_orders_from_rest(self, orders: Iterable[OrderStatus]) -> None:
        for status in orders:
            event = _status_to_event(status)
            self._open_orders[event.uuid] = event

    async def _asset_loop(self) -> None:
        client = BithumbWSPrivateClient(self._auth)
        async for event in client.subscribe_my_assets():
            timestamp = _iso_from_ms(event.timestamp)
            async with self._lock:
                for asset in event.assets:
                    self._balances[asset.currency] = asset
                self._last_asset_ts = timestamp
                krw = self._balances.get("KRW")
                self._cash_available = max((krw.balance - krw.locked), 0.0) if krw else 0.0
            self._notify()
            self._fire_event("asset", event)

    async def _order_loop(self) -> None:
        client = BithumbWSPrivateClient(self._auth)
        async for event in client.subscribe_my_orders():
            timestamp = _iso_from_ms(event.trade_timestamp or _now_ms())
            line = (
                f"[{timestamp}] {event.market} {event.side.upper()} {event.state} "
                f"vol={event.volume:.8f} rem={event.remaining_volume:.8f} price={event.price:.0f}"
            )
            async with self._lock:
                self._order_log.appendleft(line)
                if event.state in {"wait", "trade"} and event.remaining_volume > 0:
                    self._open_orders[event.uuid] = event
                else:
                    self._open_orders.pop(event.uuid, None)
                self._last_order_ts = timestamp
            self._notify()
            self._fire_event("order", event)

    def _notify(self) -> None:
        if not self._queue.full():
            self._queue.put_nowait(None)
        self._schedule_snapshot_event()

    def _fire_event(self, event_type: str, *args) -> None:
        listeners = self._listeners.get(event_type)
        if not listeners:
            return
        loop = asyncio.get_running_loop()
        for callback in listeners:
            if inspect.iscoroutinefunction(callback):
                loop.create_task(callback(*args))
            else:
                loop.call_soon(callback, *args)

    def _schedule_snapshot_event(self) -> None:
        if not self._listeners["snapshot"]:
            return
        loop = asyncio.get_running_loop()
        loop.create_task(self._emit_snapshot_event())

    async def _emit_snapshot_event(self) -> None:
        if not self._listeners["snapshot"]:
            return
        snapshot = await self.snapshot()
        self._fire_event("snapshot", snapshot)
