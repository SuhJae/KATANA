# Bithumb Repository API Reference

Documentation for every class and method defined under the `bithumb/` package. Paths reference files relative to the project root.

## `bithumb/authentication.py`

### `BithumbAuth`
- `__init__(access_key: str, secret_key: str)`: Stores API credentials for signing.
- `sign(method, url, params=None, body=None) -> dict[str, str]`: Builds a JWT using the key pair, canonicalizes query/body payloads for hashing, and returns the `Authorization` header required for private REST calls.

## `bithumb/client.py`

### `BithumbRESTClient`
- `__init__(access_key=None, secret_key=None, *, base_url=BASE_URL, timeout=10.0, client=None)`: Creates an async `httpx.AsyncClient`, wires auth, rate limiters, and endpoint helpers for public/private namespaces.
- `__aenter__() / __aexit__()`: Enable `async with` usage that automatically closes the owned HTTP client.
- `aclose()`: Shuts down the owned HTTP session if this instance created it.
- `_request(method, path, *, params=None, json=None, private=False)`: Internal helper that enforces rate limits, signs private requests, dispatches the HTTP call, and raises `BithumbAPIError` on platform errors.
- `simulate_order_roundtrip(market, *, min_total=5000.0, minimum_liquidity=1_000_000.0, min_levels_above=10) -> int`: Uses live orderbook depth to place and immediately cancel a tiny limit bid, validating latency and returning the round-trip duration in milliseconds.

## `bithumb/credentials.py`

### `Credentials`
- Dataclass containing `access_key` and `secret_key`.

### Functions
- `load_credentials(path: Optional[str] = None) -> Credentials`: Loads a TOML file (default `credentials.toml`), validates the `[bithumb]` section, and returns a populated `Credentials` instance.

## `bithumb/endpoints/public.py`

### `BithumbPublicEndpoints`
- `__init__(client: BithumbRESTClient)`: Stores a reference to the shared REST client.
- `get_markets(is_details=False) -> Sequence[MarketInfo]`: Calls `/v1/market/all` and maps results to `MarketInfo`, optionally retrieving warning info.
- `get_ticker(markets) -> Sequence[Ticker]`: Calls `/v1/ticker` for a comma-delimited list of markets and materializes each ticker into a typed object.
- `get_orderbook(markets) -> Sequence[Orderbook]`: Fetches `/v1/orderbook` snapshots and returns typed order book structures, including nested `OrderbookUnit` rows.
- `get_recent_trades(market, *, to=None, count=None, cursor=None, days_ago=None) -> Sequence[TradeTick]`: Calls `/v1/trades/ticks` with cleaned parameters to fetch historical trades.
- `_as_sequence(payload)`: Normalizes endpoint payloads that may be a single object or list into a list for downstream iteration.

## `bithumb/endpoints/private.py`

### `BithumbPrivateEndpoints`
- `__init__(client: BithumbRESTClient)`: Stores the shared REST client reference.
- `get_accounts() -> Sequence[AccountBalance]`: Retrieves `/v1/accounts` and maps balances to typed rows.
- `get_orders_chance(market) -> OrderChance`: Calls `/v1/orders/chance` to fetch fee schedules, limits, and account availability for a market.
- `get_order(uuid=None, identifier=None) -> OrderStatus`: Fetches `/v1/order` for the specified identifier(s) and parses it to an `OrderStatus`.
- `get_orders(*, state=None, states=None, market=None, page=None, limit=None, order_by=None) -> Sequence[OrderStatus]`: Lists orders via `/v1/orders`, cleaning filters and parsing each result.
- `create_order(order: OrderRequest) -> OrderResponse`: Posts `/v2/orders` with cleaned parameters and returns typed acknowledgement data.
- `cancel_order(order_id: str) -> dict`: Issues `DELETE /v2/order` to cancel an order by ID.
- `_parse_order_status(payload: dict) -> OrderStatus`: Internal transformer converting REST payloads to `OrderStatus`.
- `_parse_order_response(payload: dict) -> OrderResponse`: Internal transformer for creation responses.

## `bithumb/exceptions.py`

### Exceptions
- `BithumbError`: Base exception for the SDK.
- `BithumbAPIError(code, message, payload=None)`: Raised for non-success API responses; stores the upstream error code/message/payload.
- `BithumbRateLimitError`: Indicates the rate limiter waited longer than allowed.
- `BithumbAuthenticationError`: Raised when private endpoints are called without valid credentials.

## `bithumb/models/*`

### `account.py`
- `AccountBalance`: Balances with currency, free/locked amounts, and average buy info.
- `OrderChance`: Order-eligibility metadata including bid/ask fees, available balances, and minimum totals.
- `AssetPosition`: Simplified snapshot of a currency holding.
- `AssetEvent`: WebSocket event describing a set of `AssetPosition` updates plus a timestamp.

### `market.py`
- `MarketInfo`: Static metadata for a market (names and warning level).
- `Ticker`: OHLC + change metrics for a market at a point in time.
- `OrderbookUnit`: Bid/ask levels with price and liquidity.
- `Orderbook`: Aggregated order book snapshot containing totals and `OrderbookUnit` entries.

### `order.py`
- `OrderRequest`: Order placement payload (market, side, optional volume/price, order type).
- `OrderResponse`: Lightweight acknowledgement from Bithumb after creation.
- `OrderStatus`: Full order status including execution progress.
- `OrderEvent`: WebSocket order event describing live state transitions and fills.

### `trade.py`
- `TradeTick`: Trade tape row containing price, size, direction, and timestamps.

## `bithumb/monitor.py`

### Helper Functions
- `_iso_from_ms(ms: int) -> str`: Converts epoch milliseconds to ISO-8601, falling back to `unix:{ms}` if conversion fails.
- `_now_ms() -> int`: Current UTC time in milliseconds.
- `_balance_to_position(balance: AccountBalance) -> AssetPosition`: Normalizes REST balances for WebSocket use.
- `_status_to_event(status: OrderStatus) -> OrderEvent`: Converts REST orders into order events for unified processing.

### `AccountSnapshot`
- Frozen dataclass bundling the latest balances, cash availability, open orders, log of order events, and last update timestamps for assets/orders.

### `AccountMonitor`
- `__init__(credentials, auth, *, log_size=100)`: Initializes caches, locks, listeners, and WebSocket queues that maintain a read-only view of account state.
- `_decorator(event_type)`: Internal helper registering listeners for `asset`, `order`, or `snapshot` channels.
- `on_asset(func=None) / on_order(func=None) / on_snapshot(func=None)`: Decorators allowing consumers to register callbacks (sync or async) for the respective event stream.
- `__aenter__() / __aexit__()`: Allow use in `async with`, automatically starting and stopping monitoring tasks.
- `start()`: Boots the monitor by syncing state via REST and spawning asset/order WebSocket tasks; idempotent if already running.
- `close()`: Cancels WebSocket tasks and awaits their completion, resetting state to "not started".
- `snapshot() -> AccountSnapshot`: Returns a deep copy of the current state under a lock to prevent concurrent mutation.
- `watch()`: Async generator that yields snapshots each time balances or orders change.
- `_bootstrap_state()`: Internal routine that uses `BithumbRESTClient` to hydrate balances and open orders before connecting to WebSockets.
- `_sync_balances_from_rest(balances)`: Updates internal balance cache and cash availability using REST data.
- `_sync_orders_from_rest(orders)`: Seeds the open-order map from REST status objects.
- `_asset_loop()`: Listens to private asset WebSocket events, updates balances/cash, and notifies listeners.
- `_order_loop()`: Listens to private order WebSocket events, updates order logs/open orders, and notifies listeners.
- `_notify()`: Pushes a sentinel into the snapshot queue and schedules snapshot callbacks.
- `_fire_event(event_type, *args)`: Dispatches events to registered listeners, respecting coroutine vs. sync callbacks.
- `_schedule_snapshot_event()`: Ensures snapshot listeners receive updates by queuing `_emit_snapshot_event`.
- `_emit_snapshot_event()`: Awaits a fresh snapshot and hands it to snapshot listeners.

## `bithumb/rate_limit.py`

### `RateLimiter`
- `__init__(rate_per_second, capacity=None, max_wait=5.0)`: Configures a token bucket with optional capacity override and maximum wait duration.
- `_refill()`: Internal helper that replenishes tokens based on elapsed wall time.
- `acquire()`: Asynchronously waits for a token, enforcing `max_wait` and raising `BithumbRateLimitError` on timeout.

## `bithumb/utils.py`

### Helper Functions
- `current_millis() -> int`: Returns the current epoch milliseconds via `time.time()`.
- `generate_nonce() -> str`: Generates a UUID4 string for request uniqueness.
- `sha512_hex(data: str) -> str`: Produces a SHA512 hexdigest of the provided string.
- `canonical_query(params) -> str`: Converts dicts or key/value sequences into a deterministic query string, skipping `None` values and supporting repeated keys.
- `clean_params(params)`: Removes `None` values from a mutable mapping in-place, returning the cleaned mapping (or `None` if nothing passed).
- `json_dumps(data) -> str`: Serializes data to JSON with deterministic separators and key ordering.

## `bithumb/websockets/public_ws.py`

### `BithumbWSClient`
- `__init__(*, url=WS_PUBLIC_URL, reconnect_delay=1.0, ping_interval=10.0)`: Configures the WebSocket endpoint, reconnection delay, and ping cadence.
- `subscribe_ticker(markets) -> AsyncIterator[Ticker]`: Streams ticker updates for the requested markets, yielding typed tickers.
- `subscribe_trades(markets) -> AsyncIterator[TradeTick]`: Streams trade prints for the requested markets.
- `subscribe_orderbook(markets) -> AsyncIterator[Orderbook]`: Streams order book snapshots for the requested markets.
- `_stream(stream_type, markets, parser)`: Internal loop that connects, subscribes, maintains ping keepalive, auto-reconnects, and yields parsed messages.
- `_build_request(stream_type, markets) -> list[dict]`: Constructs the subscription payload with ticket, stream type, and codes.
- `_ping(websocket)`: Periodically sends `"PING"` frames, stopping quietly when the connection drops.
- `_parse_ticker(data) -> Ticker | None`: Parses incoming ticker messages into `Ticker` objects.
- `_parse_trade(data) -> TradeTick | None`: Parses trade messages into `TradeTick` rows.
- `_parse_orderbook(data) -> Orderbook | None`: Parses order book updates into `Orderbook` objects populated with `OrderbookUnit` records.

## `bithumb/websockets/private_ws.py`

### `BithumbWSPrivateClient`
- `__init__(auth, *, url=WS_PRIVATE_URL, reconnect_delay=1.0, ping_interval=10.0)`: Stores auth helper plus connection settings for private WebSockets.
- `subscribe_my_orders() -> AsyncIterator[OrderEvent]`: Streams authenticated order events (`myOrder`) as parsed `OrderEvent` objects.
- `subscribe_my_assets() -> AsyncIterator[AssetEvent]`: Streams authenticated asset updates (`myAsset`) as parsed `AssetEvent` objects.
- `_stream(stream_type, markets, parser)`: Internal loop mirroring the public version but attaching JWT headers, sending subscription payloads, and reconnecting on errors.
- `_build_request(stream_type, markets) -> list[dict]`: Builds the subscription payload with ticket, stream type, and code filters.
- `_ping(websocket)`: Sends `"PING"` frames periodically to keep the connection alive.
- `_parse_my_order(data) -> OrderEvent | None`: Converts `myOrder` frames to `OrderEvent`, normalizing timestamps and numeric fields.
- `_parse_my_asset(data) -> AssetEvent | None`: Converts `myAsset` frames to `AssetEvent` with `AssetPosition` entries.
