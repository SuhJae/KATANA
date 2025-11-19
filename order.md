Ordering Information
get
https://api.bithumb.com/v1/orders/chance
Check order availability information by market.

Example code is provided only for JavaScript, Python, and JAVA.


Request Parameters
field	explanation	Type
market *	Market ID (ex.KRW-BTC)	String
Response
field	explanation	Type
bid_fee	buying commission rate	NumberString
ask_fee	Selling commission rate	NumberString
maker_bid_fee	Market buying commission rate	NumberString
maker_ask_fee	Market Selling Fee Rate	NumberString
market	Information about the market	Object
market.id	The only key in the market	String
market.name	Market name	String
market.order_types	Support Order Method	Array[String]
market.ask_types	Sell order support method	Array[String]
market.bid_types	Buy order support method	Array[String]
market.order_sides	Support Order Types	Array[String]
market.bid	Restrictions on purchase	Object
market.bid.currency	English capital letter code for currency	String
market.bid.price_unit	Order amount unit	NumberString
market.bid.min_total	Minimum buy/sell amount	NumberString
market.ask	Restrictions on selling	Object
market.ask.currency	English capital letter code for currency	String
market.ask.price_unit	Order amount unit	NumberString
market.ask.min_total	Minimum buy/sell amount	NumberString
market.max_total	Maximum sell/buy amount	NumberString
market.state	Market operating status	String
bid_account	Account status of the currency used for purchase	Object
bid_account.currency	English capital letter code for currency	String
bid_account.balance	Orderable amount/quantity	NumberString
bid_account.locked	Amount/quantity tied to the order	NumberString
bid_account.avg_buy_price	Average purchase price	NumberString
bid_account.avg_buy_price_modified	Whether to revise the average purchase price	Boolean
bid_account.unit_currency	Currency based on average price	String
ask_account	Account status of the currency used when selling	Object
ask_account.currency	English capital letter code for currency	String
ask_account.balance	Orderable amount/quantity	NumberString
ask_account.locked	Amount/quantity tied to the order	NumberString
ask_account.avg_buy_price	Average purchase price	NumberString
ask_account.avg_buy_price_modified	Whether to revise the average purchase price	Boolean
ask_account.unit_currency	Currency based on average price	String

```
# Python 3
# pip3 installl pyJwt
import jwt 
import uuid
import hashlib
import time
from urllib.parse import urlencode
import requests

accessKey = '발급받은 API KEY'
secretKey = '발급받은 SECRET KEY'
apiUrl = 'https://api.bithumb.com'

# Set API parameters
param = dict( market='KRW-BTC' )

# Generate access token
query = urlencode(param).encode()
hash = hashlib.sha512()
hash.update(query)
query_hash = hash.hexdigest()
payload = {
    'access_key': accessKey,
    'nonce': str(uuid.uuid4()),
    'timestamp': round(time.time() * 1000), 
    'query_hash': query_hash,
    'query_hash_alg': 'SHA512',
}   
jwt_token = jwt.encode(payload, secretKey)
authorization_token = 'Bearer {}'.format(jwt_token)
headers = {
  'Authorization': authorization_token
}

try:
    # Call API
    response = requests.get(apiUrl + '/v1/orders/chance', params=param, headers=headers)
    # handle to success or fail
    print(response.status_code)
    print(response.json())
except Exception as err:
    # handle exception
    print(err)
```



Individual Order Inquiry
get
https://api.bithumb.com/v1/order
Search for the details of an order using the order UUID.

Example code is provided only for JavaScript, Python, and JAVA.


Request Parameters
field	explanation	Type
uuid *	Order UUID	String
Response
field	explanation	Type
uuid	Unique ID of the order	String
side	Order Type	String
ord_type	How to order	String
price	Currency price at the time of order	NumberString
state	Order Status	String
market	The only key in the market	String
created_at	Order creation time	DateString
volume	The order quantity entered by the user	NumberString
remaining_volume	Order quantity remaining after conclusion	NumberString
reserved_fee	Costs reserved as fees	NumberString
remaining_fee	Remaining fees	NumberString
paid_fee	Fees used	NumberString
locked	Costs incurred in transactions	NumberString
executed_volume	Amount concluded	NumberString
trades_count	Number of orders placed for that order	Integer
trades	conclusion	Array[Object]
trades.market	The only key in the market	String
trades.uuid	Unique ID of the contract	String
trades.price	Execution price	NumberString
trades.volume	Amount of contract	NumberString
trades.funds	Total price concluded	NumberString
trades.side	Type of contract	String
trades.created_at	Closing time	DateString

```

# Python 3
# pip3 installl pyJwt
import jwt 
import uuid
import hashlib
import time
from urllib.parse import urlencode
import requests

accessKey = '발급받은 API KEY'
secretKey = '발급받은 SECRET KEY'
apiUrl = 'https://api.bithumb.com'

# Set API parameters
param = dict( uuid='C0295000000000100020' )

# Generate access token
query = urlencode(param).encode()
hash = hashlib.sha512()
hash.update(query)
query_hash = hash.hexdigest()
payload = {
    'access_key': accessKey,
    'nonce': str(uuid.uuid4()),
    'timestamp': round(time.time() * 1000), 
    'query_hash': query_hash,
    'query_hash_alg': 'SHA512',
}   
jwt_token = jwt.encode(payload, secretKey)
authorization_token = 'Bearer {}'.format(jwt_token)
headers = {
  'Authorization': authorization_token
}

try:
    # Call API
    response = requests.get(apiUrl + '/v1/order', params=param, headers=headers)
    # handle to success or fail
    print(response.status_code)
    print(response.json())
except Exception as err:
    # handle exception
    print(err)
```


View order list
get
https://api.bithumb.com/v1/orders
View your order list.

Example code is provided only for JavaScript, Python, and JAVA.


Request Parameters
field

explanation

Type

market

Market ID (ex.KRW-BTC)

String

uuids

List of order UUIDs

Array

state

Order Status
- wait : 체결 대기 (default)
- watch : 예약주문 대기
- done : 전체 체결 완료
- cancel : 주문 취소

String

states

List of order statuses

General order(wait, done, cancel) and automatic ordering (watch) cannot be searched together.
Array

page

Number of pages (default: 1)

Number

limit

Number limit (default: 100, limit: 100)

Number

order_by

Sorting method
- asc : 오름차순
- desc : 내림차순 (default)

String


Responses
field	explanation	Type
uuid	Unique ID of the order	String
side	Order Type	String
ord_type	How to order	String
price	Currency price at the time of order	NumberString
state	Order Status	String
market	The only key in the market	String
created_at	Order creation time	DateString
volume	The order quantity entered by the user	NumberString
remaining_volume	Order quantity remaining after conclusion	NumberString
reserved_fee	Costs reserved as fees	NumberString
remaining_fee	Remaining fees	NumberString
paid_fee	Fees used	NumberString
locked	Costs incurred in transactions	NumberString
executed_volume	Amount concluded	NumberString
trades_count	Number of orders placed for that order	Integer

```
# Python 3
# pip3 installl pyJwt
import jwt 
import uuid
import hashlib
import time
from urllib.parse import urlencode
import requests

accessKey = '발급받은 API KEY'
secretKey = '발급받은 SECRET KEY'
apiUrl = 'https://api.bithumb.com'

# Set API parameters
param = dict( market='KRW-XRP', limit=100, page=1, order_by='desc' )
uuids = [
    'C0106000032400700021', 'C0106000043000097801'
]
query = urlencode(param)
uuid_query = '&'.join([f'uuids[]={uuid}' for uuid in uuids])
query = query + "&" + uuid_query

# Generate access token
hash = hashlib.sha512()
hash.update(query.encode())
query_hash = hash.hexdigest()
payload = {
    'access_key': accessKey,
    'nonce': str(uuid.uuid4()),
    'timestamp': round(time.time() * 1000), 
    'query_hash': query_hash,
    'query_hash_alg': 'SHA512',
}   
jwt_token = jwt.encode(payload, secretKey)
authorization_token = 'Bearer {}'.format(jwt_token)
headers = {
  'Authorization': authorization_token
}

try:
    # Call API
    response = requests.get(apiUrl + '/v1/orders?' + query, headers=headers)
    # handle to success or fail
    print(response.status_code)
    print(response.json())
except Exception as err:
    # handle exception
    print(err)
```


Order [BETA]
post
https://api.bithumb.com/v2/orders
I would like to request an order.

Example code is provided only for JavaScript, Python, and JAVA.


Request Parameters
field

explanation

Type

market *

Market ID (ex.KRW-BTC)

String

side *

Order Type
- bid : 매수
- ask : 매도

String

order_type*

Order type (formerly ord_type)
- limit : 지정가 주문
- price : 시장가 주문(매수)
- market : 시장가 주문(매도)

String

price *

Order price (required for limit and market purchases)
ex) KRW-BTC 마켓에서 1BTC당 1,000 KRW로 거래할 경우, 값은 1000 이 된다.
ex) KRW-BTC 마켓에서 1BTC당 매도 1호가가 500 KRW 인 경우, 시장가 매수 시 값을 1000으로 세팅하면 2BTC가 매수된다.
(Fees may apply or may vary depending on the quantity of the first order)

NumberString

volume *

Order quantity (required for limit and market sells)

NumberString

🚧
notification
When placing a limit order via API (Taker), orders with a high probability of being filled by your own unfilled order (Maker) (self-trading risk orders) will be rejected. For more information, please refer to the notice .
The request parameter "order method" order_typehas been changed to .
The response item "Unique ID of the order" order_idAs for "order method", order_typehas been changed to .
USDT market orders are limited to 10 orders per second (TPS).
To use the USDT market, you must agree to the USDT market terms and conditions. (In the APP/WEB, click [USDT Market] > You can proceed with the consent to use by selecting the [User Guide] button.
Response
field	explanation	Type
order_id	Unique ID of the order (formerly uuid)	String
market	The only key in the market	String
side	Order Type	String
order_type	Order type (formerly ord_type)	String
created_at	Order creation time	DateString

```
# Python 3
# pip3 installl pyJwt
import jwt 
import uuid
import hashlib
import time
from urllib.parse import urlencode
import requests
import json

accessKey = '발급받은 API KEY'
secretKey = '발급받은 SECRET KEY'
apiUrl = 'https://api.bithumb.com'

# Set API parameters
requestBody = dict( market='KRW-BTC', side='bid', order_type='limit', price=84000000, volume=0.001)

# Generate access token
query = urlencode(requestBody).encode()
hash = hashlib.sha512()
hash.update(query)
query_hash = hash.hexdigest()
payload = {
    'access_key': accessKey,
    'nonce': str(uuid.uuid4()),
    'timestamp': round(time.time() * 1000), 
    'query_hash': query_hash,
    'query_hash_alg': 'SHA512',
}   
jwt_token = jwt.encode(payload, secretKey)
authorization_token = 'Bearer {}'.format(jwt_token)
headers = {
  'Authorization': authorization_token,
  'Content-Type': 'application/json'
}

try:
    # Call API
    response = requests.post(apiUrl + '/v2/orders', data=json.dumps(requestBody), headers=headers)
    # handle to success or fail
    print(response.status_code)
    print(response.json())
except Exception as err:
    # handle exception
    print(err)

```

Order Cancellation Acceptance [BETA]
delete
https://api.bithumb.com/v2/order
We will process your cancellation request using the unique order ID.

Example code is provided only for JavaScript, Python, and JAVA.


Request Parameters
field	explanation	Type
order_id *	The unique ID of the order to be cancelled (formerly uuid)	String
🚧
notification
The "unique ID of the order" in the request parameter order_idhas been changed to .
Added error status (422) to allow you to check the status of your order processing.
Order cancellation in the USDT market is supported starting from API version 2.1.5 (Order V2).
Response
field	explanation	Type
order_id	Unique ID of the cancelled order (formerly uuid)	String
created_at	Order creation time	DateString

```
# Python 3
# pip3 installl pyJwt
import jwt 
import uuid
import hashlib
import time
from urllib.parse import urlencode
import requests

accessKey = '발급받은 API KEY'
secretKey = '발급받은 SECRET KEY'
apiUrl = 'https://api.bithumb.com'

# Set API parameters
param = dict( order_id='C0917000000000070001' )

# Generate access token
query = urlencode(param).encode()
hash = hashlib.sha512()
hash.update(query)
query_hash = hash.hexdigest()
payload = {
    'access_key': accessKey,
    'nonce': str(uuid.uuid4()),
    'timestamp': round(time.time() * 1000), 
    'query_hash': query_hash,
    'query_hash_alg': 'SHA512',
}   
jwt_token = jwt.encode(payload, secretKey)
authorization_token = 'Bearer {}'.format(jwt_token)
headers = {
  'Authorization': authorization_token
}

try:
    # Call API
    response = requests.delete(apiUrl + '/v2/order', params=param, headers=headers)
    # handle to success or fail
    print(response.status_code)
    print(response.json())
except Exception as err:
    # handle exception
    print(err)
```
