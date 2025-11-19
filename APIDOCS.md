# # **Bithumb API — Compressed & LLM-Optimized Documentation (Markdown)**

*Last Updated: 2024-07-23 (merged from REST + WebSocket official docs)*

---

# # **1. Rate Limits**

### **REST API**

| API          | Limit                       |
|--------------|-----------------------------|
| Public REST  | **150 requests per second** |
| Private REST | **140 requests per second** |

Exceeding limits **temporarily blocks your IP**.

### **WebSocket**

* Maximum **10 connection attempts per second per IP**.
* Data streaming (ticker/orderbook/trade) **is NOT rate-limited**.

---

# # **2. Authentication (REST & WebSocket Private)**

Private API requires **JWT** sent as:

```
Authorization: Bearer <jwt_token>
```

### **JWT Payload Fields**

| Field          | Type   | Required | Description                     |
|----------------|--------|----------|---------------------------------|
| access_key     | string | yes      | Your API Key                    |
| nonce          | string | yes      | UUID v4                         |
| timestamp      | number | yes      | milliseconds since epoch        |
| query_hash     | string | optional | SHA512 hex digest of query/body |
| query_hash_alg | string | optional | default SHA512                  |

### **query_hash rules**

* Required **if request has any parameters** (querystring or JSON body).
* Arrays must use `key[]=value1&key[]=value2`.

### **Signature**

* Algorithm: **HS256**
* Secret: Your API Secret Key

---

# # **3. REST API Endpoints**

---

## ## **3.1 Market Metadata**

### **GET /v1/market/all**

Returns all supported market codes and asset info.

**Query params**

* `isDetails` (boolean, optional)

**Fields**

* market
* korean_name
* english_name
* market_warning (`NONE` or `CAUTION`)

---

## ## **3.2 Ticker (Current Price Snapshot)**

### **GET /v1/ticker?markets=KRW-BTC,BTC-ETH**

**Fields (per market)**

* opening_price, high_price, low_price, trade_price
* prev_closing_price
* change (`RISE`, `FALL`, `EVEN`)
* change_price, change_rate
* signed_change_price, signed_change_rate
* trade_volume
* acc_trade_price, acc_trade_price_24h
* acc_trade_volume, acc_trade_volume_24h
* highest_52_week_price, highest_52_week_date
* lowest_52_week_price, lowest_52_week_date
* timestamp

---

## ## **3.3 Recent Trades**

### **GET /v1/trades/ticks**

**Query**

* `market` (required)
* `to` (hhmmss or hh:mm:ss)
* `count` (1–500, default 1)
* `cursor` (pagination)
* `daysAgo` (1–7)

**Fields**

* market
* trade_date_utc, trade_time_utc, timestamp
* trade_price, trade_volume
* prev_closing_price
* change_price
* ask_bid (`ASK` or `BID`)
* sequential_id (unique, not strictly ordered)

---

## ## **3.4 Orderbook**

### **GET /v1/orderbook?markets=KRW-BTC**

**Fields**

* market, timestamp
* total_ask_size, total_bid_size
* orderbook_units (up to 30 levels if single market):

  * ask_price, bid_price
  * ask_size, bid_size

---

# # **4. Private REST API**

## ## **4.1 Get Accounts**

### **GET /v1/accounts**

**Headers:** Authorization (JWT)

**Fields**

* currency
* balance
* locked
* avg_buy_price
* avg_buy_price_modified
* unit_currency

---

## ## **4.2 Order Chance (Market Information + User Balance)**

### **GET /v1/orders/chance?market=KRW-BTC**

**Fields**

* bid_fee, ask_fee
* maker_bid_fee, maker_ask_fee
* market.*

  * id, name
  * order_types, ask_types, bid_types
  * restrictions (price_unit, min_total, max_total, etc.)
* bid_account.*
* ask_account.*

---

## ## **4.3 Get Single Order**

### **GET /v1/order?uuid=<uuid>**

**Fields**

* uuid
* side (`bid`/`ask`)
* ord_type
* price
* state (`wait`, `done`, `cancel`, etc.)
* volume, remaining_volume
* reserved_fee, remaining_fee, paid_fee
* locked
* executed_volume
* trades_count
* trades[]:

  * uuid, price, volume, funds, side, created_at

---

## ## **4.4 List Orders**

### **GET /v1/orders**

**Query**

* market
* uuids[]
* state (`wait`, `watch`, `done`, `cancel`)
* states[]
* page (default 1)
* limit (100)
* order_by (`asc`, `desc`)

---

## ## **4.5 Create Order (V2)**

### **POST /v2/orders**

**Fields**

| Field      | Required                    | Description                |
|------------|-----------------------------|----------------------------|
| market     | yes                         | Market code                |
| side       | yes                         | `bid` or `ask`             |
| order_type | yes                         | `limit`, `price`, `market` |
| price      | required except market-sell | unit price                 |
| volume     | required except market-buy  | order quantity             |

**Response**

* order_id
* market
* side
* order_type
* created_at

**Notes**

* USDT markets → **TPS limit 10/s**
* Self-trade prevention: orders likely to match your own maker orders are rejected

---

## ## **4.6 Cancel Order (V2)**

### **DELETE /v2/order?order_id=<order_id>**

**Response**

* order_id
* created_at

**Errors**

* 422 → "order_not_ready" (still processing)

---

# # **5. Withdrawal Notes (Summary)**

Due to Korean regulations (VASP rule, 2022-03-25):

* Withdrawals to external wallets require detailed recipient info:

  * personal: exchange_name, receiver_type, ko_name, en_name
  * corporate: corp_ko_name, corp_en_name, rep names, etc.

Mismatch → `invalid_parameter` or “retry” errors.

---

# # **6. Error Codes (REST)**

## **400 Bad Request**

* invalid_parameter
* invalid_price / invalid_price_bid / invalid_price_ask
* under_price_limit_ask / under_price_limit_bid
* cross_trading
* currency does not have a valid value
* withdraw_insufficient_balance
* bank_account_required
* two_factor_auth_required

## **401 Unauthorized**

* invalid_query_payload
* jwt_verification
* expired_jwt
* NotAllowIP
* out_of_scope

## **403 Forbidden**

* blocked_member_id

## **404 Not Found**

* order_not_found
* deposit_not_found
* withdraw_not_found

## **422 Unprocessable Entity**

* order_not_ready

## **500 Internal Server Error**

* server_error

---

# # **7. WebSocket API Overview**

### **Public WebSocket URL**

```
wss://ws-api.bithumb.com/websocket/v1
```

### **Private WebSocket URL**

```
wss://ws-api.bithumb.com/websocket/v1/private
```

### **Data Types**

| Type      | Description                    |
|-----------|--------------------------------|
| ticker    | Real-time ticker               |
| trade     | Trades                         |
| orderbook | Orderbook                      |
| myOrder   | User order updates (private)   |
| myAsset   | User balance updates (private) |

---

# # **8. WebSocket Request Format**

```
[
  {"ticket":"unique-id"},
  {
    "type":"<data-type>",
    "codes":["KRW-BTC","BTC-ETH"],
    "isOnlySnapshot":false,
    "isOnlyRealtime":false,
    "level":1
  },
  {"format":"DEFAULT"}
]
```

### **format**

* `DEFAULT` → Full fields
* `SIMPLE` → Abbreviated fields

### **codes[]**

* Uppercase market codes
* For private `myOrder`, empty list receives **all markets**

---

# # **9. WebSocket Data Schemas (Compressed)**

---

## ## **9.1 Ticker Stream**

Fields (DEFAULT):

* type, code
* opening_price, high_price, low_price, trade_price
* prev_closing_price
* change, change_price
* signed_change_price
* change_rate, signed_change_rate
* trade_volume
* acc_trade_volume, acc_trade_volume_24h
* acc_trade_price, acc_trade_price_24h
* trade_date, trade_time, trade_timestamp
* ask_bid
* acc_ask_volume, acc_bid_volume
* highest_52_week_price/date
* lowest_52_week_price/date
* market_state
* is_trading_suspended
* delisting_date
* market_warning
* timestamp
* stream_type (`SNAPSHOT` or `REALTIME`)

---

## ## **9.2 Trade Stream**

Fields:

* type, code
* trade_price
* trade_volume
* ask_bid
* prev_closing_price
* change, change_price
* trade_date, trade_time, trade_timestamp
* sequential_id
* timestamp
* stream_type

---

## ## **9.3 Orderbook Stream**

Fields:

* type, code
* total_ask_size
* total_bid_size
* orderbook_units[]:

  * ask_price, bid_price
  * ask_size, bid_size
* level
* timestamp
* stream_type

---

## ## **9.4 myOrder Stream (Private)**

Fields:

* type, code
* uuid
* ask_bid
* order_type (`limit`, `price`, `market`)
* state (`wait`, `trade`, `done`, `cancel`)
* trade_uuid
* price
* volume
* remaining_volume
* executed_volume
* trades_count
* reserved_fee, remaining_fee, paid_fee
* executed_funds
* trade_timestamp
* order_timestamp
* timestamp
* stream_type (`REALTIME`)

---

## ## **9.5 myAsset Stream (Private)**

Fields:

* type
* assets[]:

  * currency
  * balance
  * locked
* asset_timestamp
* timestamp
* stream_type

---

# # **10. WebSocket Errors**

Format:

```
{"error":{"name":"<CODE>","message":"<MESSAGE>"}}
```

Codes:

* WRONG_FORMAT
* NO_TICKET
* NO_TYPE
* NO_CODES
* INVALID_PARAM
* INVALID_PARAM_FORMAT

---

# # **11. Connection Management**

### **Idle Timeout**

* If **no data for 120 seconds**, server closes the connection.

### **PING**

Client should send PING to keep alive.
Server responds with:

```
{"status":"UP"}
```

Every ~10 seconds when stable.

---

# # **12. Notes for Trading Bots (Important)**

* REST rate limits **include failed requests**.
* JWT must be generated **fresh per request** (nonce, timestamp).
* Order rejection includes **self-trade protection**.
* Order execution states via WebSocket `myOrder` are **real-time** and more reliable than REST polling.
* WebSocket streams always send **snapshot first**, then real-time streams.

---

# # **13. End of Document**

This is the complete, compressed, LLM-friendly version of the full Bithumb REST + WebSocket API documentation.
