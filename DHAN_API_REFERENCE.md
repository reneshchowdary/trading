# Dhan API Complete Reference

## Overview

The Dhan API (dhanhq Python library v2.1.0) provides comprehensive access to trading, market data, and account management functionality.

---

## API Categories

### 1. Account & Funds Management

#### `get_fund_limits()`
Get account fund limits and available balance.

**Returns:**
```python
{
    "status": "success",
    "data": {
        "dhanClientId": "string",
        "availabelBalance": float,
        "sodLimit": float,
        "collateralAmount": float,
        "receiveableAmount": float,
        "utilizedAmount": float,
        "blockedPayoutAmount": float,
        "withdrawableBalance": float
    }
}
```

**Use Case:** Check available funds before placing orders

---

#### `get_holdings()`
Get current holdings (delivery positions).

**Returns:** List of holdings with quantity, average price, current price, P&L

**Use Case:** Portfolio management, position tracking

---

#### `get_positions()`
Get current open positions (intraday + delivery).

**Returns:** List of positions with quantity, average price, P&L, margin used

**Use Case:** Active position monitoring, risk management

---

#### `ledger_report(from_date, to_date, page_number=0)`
Get account ledger report for a date range.

**Parameters:**
- `from_date`: Start date (YYYY-MM-DD)
- `to_date`: End date (YYYY-MM-DD)
- `page_number`: Page number for pagination

**Use Case:** Transaction history, accounting, reconciliation

---

### 2. Order Management

#### `place_order(security_id, exchange_segment, transaction_type, quantity, order_type, product_type, price=0, ...)`
Place a new order.

**Parameters:**
- `security_id`: Dhan security ID (string)
- `exchange_segment`: NSE_EQ, NSE_FNO, BSE_EQ, MCX, etc.
- `transaction_type`: BUY or SELL
- `quantity`: Order quantity (int)
- `order_type`: MARKET, LIMIT, STOP_LOSS, STOP_LOSS_MARKET
- `product_type`: INTRADAY, CNC (delivery), MARGIN
- `price`: Limit price (for LIMIT orders)
- `trigger_price`: Stop loss trigger price
- `disclosed_quantity`: Iceberg order quantity
- `after_market_order`: True/False for AMO
- `validity`: DAY or IOC

**Returns:** Order ID and status

**Use Case:** Execute trades

---

#### `modify_order(order_id, order_type, leg_name, quantity, price, trigger_price, disclosed_quantity, validity)`
Modify an existing pending order.

**Parameters:**
- `order_id`: Order ID to modify
- Other parameters same as place_order

**Use Case:** Update pending orders

---

#### `cancel_order(order_id)`
Cancel a pending order.

**Parameters:**
- `order_id`: Order ID to cancel

**Use Case:** Cancel unwanted orders

---

#### `get_order_list()`
Get list of all orders for the day.

**Returns:** List of orders with status, filled quantity, price, etc.

**Use Case:** Order tracking, reconciliation

---

#### `get_order_by_id(order_id)`
Get details of a specific order.

**Parameters:**
- `order_id`: Order ID

**Use Case:** Check specific order status

---

#### `get_order_by_correlationID(correlation_id)`
Get order by correlation ID (custom reference).

**Parameters:**
- `correlation_id`: Custom correlation ID

**Use Case:** Track orders with custom references

---

#### `get_trade_book()`
Get executed trades for the day.

**Returns:** List of executed trades with fill details

**Use Case:** Trade reconciliation, P&L calculation

---

#### `get_trade_history(from_date, to_date, page_number=0)`
Get trade history for a date range.

**Parameters:**
- `from_date`: Start date
- `to_date`: End date
- `page_number`: Page number

**Use Case:** Historical trade analysis

---

### 3. Advanced Order Types

#### `place_slice_order(security_id, exchange_segment, transaction_type, quantity, order_type, product_type, price=0)`
Place a slice order (for large quantities).

**Use Case:** Execute large orders in smaller slices

---

#### `place_forever(security_id, exchange_segment, transaction_type, quantity, order_type, product_type, price=0, ...)`
Place a GTT (Good Till Triggered) order.

**Use Case:** Set and forget orders, trigger-based trading

---

#### `modify_forever(order_id, ...)`
Modify a GTT order.

---

#### `cancel_forever(order_id)`
Cancel a GTT order.

---

#### `get_forever()`
Get list of all GTT orders.

---

### 4. Market Data APIs

#### `quote_data(security_id, exchange_segment)`
Get real-time quote for an instrument.

**Parameters:**
- `security_id`: Security ID
- `exchange_segment`: Exchange segment

**Returns:** LTP, bid/ask, volume, OHLC

**Use Case:** Real-time price checking

---

#### `ticker_data(security_id, exchange_segment, instrument_type)`
Get ticker data for an instrument.

**Parameters:**
- `instrument_type`: INDEX, EQUITY, FUTIDX, FUTSTK, OPTIDX, OPTSTK

**Use Case:** Quick price lookup

---

#### `ohlc_data(security_id, exchange_segment, instrument_type)`
Get OHLC (Open, High, Low, Close) data.

**Use Case:** Candlestick data, technical analysis

---

#### `intraday_minute_data(security_id, exchange_segment, instrument_type)`
Get intraday minute-by-minute data.

**Returns:** Minute candles for the current day

**Use Case:** Intraday charting, short-term analysis

---

#### `historical_daily_data(security_id, exchange_segment, instrument_type, expiry_code, from_date, to_date)`
Get historical daily data.

**Parameters:**
- `from_date`: Start date (YYYY-MM-DD)
- `to_date`: End date (YYYY-MM-DD)
- `expiry_code`: For F&O instruments

**Returns:** Daily OHLC data

**Use Case:** Backtesting, historical analysis

---

### 5. Options & Derivatives

#### `option_chain(symbol, expiry_date)`
Get option chain for a symbol.

**Parameters:**
- `symbol`: Underlying symbol (e.g., NIFTY, BANKNIFTY)
- `expiry_date`: Expiry date

**Returns:** Complete option chain with strikes, premiums, Greeks

**Use Case:** Options trading, strategy building

---

#### `expiry_list(symbol)`
Get list of expiry dates for a symbol.

**Parameters:**
- `symbol`: Underlying symbol

**Use Case:** Find available expiries

---

### 6. Position Management

#### `convert_position(security_id, exchange_segment, transaction_type, position_type, quantity, from_product_type, to_product_type)`
Convert position between INTRADAY and CNC.

**Parameters:**
- `from_product_type`: INTRADAY or CNC
- `to_product_type`: INTRADAY or CNC

**Use Case:** Convert intraday to delivery or vice versa

---

### 7. Risk Management

#### `kill_switch(kill_switch_status)`
Enable/disable kill switch (emergency stop).

**Parameters:**
- `kill_switch_status`: ACTIVATE or DEACTIVATE

**Use Case:** Emergency position exit, risk control

---

#### `margin_calculator(exchange_segment, security_id, transaction_type, quantity, product_type, price)`
Calculate margin requirement for an order.

**Returns:** Margin required, exposure, etc.

**Use Case:** Pre-trade margin check

---

### 8. Security Information

#### `fetch_security_list()`
Get list of all tradable securities.

**Returns:** Complete security master with IDs, symbols, exchanges

**Use Case:** Symbol lookup, security ID mapping

---

### 9. EDIS (e-DIS)

#### `edis_inquiry(isin, quantity)`
Initiate EDIS inquiry for holdings.

**Parameters:**
- `isin`: ISIN of the security
- `quantity`: Quantity to pledge

**Use Case:** Pledge holdings for margin

---

#### `generate_tpin()`
Generate TPIN for EDIS.

**Use Case:** EDIS authentication

---

#### `open_browser_for_tpin()`
Open browser for TPIN generation.

---

### 10. WebSocket Market Feed

#### `MarketFeed(dhan_context, instruments, version='v2')`
Real-time market data WebSocket feed.

**Parameters:**
- `dhan_context`: DhanContext object
- `instruments`: List of instruments to subscribe
- `version`: 'v1' or 'v2'

**Methods:**
- `run_forever()`: Start WebSocket connection
- `subscribe_symbols(instruments)`: Subscribe to instruments
- `unsubscribe_symbols(instruments)`: Unsubscribe
- `disconnect()`: Close connection
- `get_data()`: Get latest tick data

**Use Case:** Real-time tick data, live price monitoring

---

## Exchange Segments

- **NSE_EQ**: NSE Equity
- **NSE_FNO**: NSE Futures & Options
- **NSE_CURR**: NSE Currency
- **BSE_EQ**: BSE Equity
- **BSE_FNO**: BSE Futures & Options
- **BSE_CURR**: BSE Currency
- **MCX**: MCX Commodities

---

## Order Types

- **MARKET**: Market order (immediate execution)
- **LIMIT**: Limit order (at specified price or better)
- **STOP_LOSS**: Stop loss limit order
- **STOP_LOSS_MARKET**: Stop loss market order

---

## Product Types

- **INTRADAY**: Intraday (MIS) - squared off same day
- **CNC**: Cash and Carry (delivery)
- **MARGIN**: Margin product

---

## Transaction Types

- **BUY**: Buy order
- **SELL**: Sell order

---

## Validity Types

- **DAY**: Valid for the day
- **IOC**: Immediate or Cancel

---

## Instrument Types

- **INDEX**: Index
- **EQUITY**: Equity/Stock
- **FUTIDX**: Index Futures
- **FUTSTK**: Stock Futures
- **OPTIDX**: Index Options
- **OPTSTK**: Stock Options

---

## Common Use Cases

### 1. Check Balance Before Trading
```python
funds = dhan.get_fund_limits()
available = funds['data']['availabelBalance']
```

### 2. Place Market Order
```python
order = dhan.place_order(
    security_id='1333',
    exchange_segment='NSE_EQ',
    transaction_type='BUY',
    quantity=1,
    order_type='MARKET',
    product_type='INTRADAY',
    price=0
)
```

### 3. Get Real-time Quote
```python
quote = dhan.quote_data('1333', 'NSE_EQ')
ltp = quote['data']['LTP']
```

### 4. Get Positions
```python
positions = dhan.get_positions()
```

### 5. Cancel All Pending Orders
```python
orders = dhan.get_order_list()
for order in orders['data']:
    if order['orderStatus'] == 'PENDING':
        dhan.cancel_order(order['orderId'])
```

---

## Rate Limits

- API calls: Check Dhan documentation for current limits
- WebSocket: Real-time data with no polling needed

---

## Error Handling

All API calls return a response with:
```python
{
    "status": "success" or "failure",
    "remarks": "error message if any",
    "data": {...}
}
```

Always check `status` before processing `data`.

---

## Authentication

Requires:
- **Client ID**: Your Dhan client ID
- **Access Token**: Generated from Dhan web/app

Token validity: Check Dhan documentation (typically 1 day)

---

## Best Practices

1. **Always check fund limits** before placing orders
2. **Use correlation IDs** for order tracking
3. **Implement retry logic** for transient failures
4. **Log all API calls** for debugging
5. **Handle rate limits** gracefully
6. **Validate responses** before processing
7. **Use WebSocket** for real-time data (not polling)
8. **Implement kill switch** for emergency stops

---

## Resources

- **Official Documentation**: https://dhanhq.co/docs/
- **Python Library**: `pip install dhanhq`
- **Support**: Dhan support channels

---

**Note**: This reference is based on dhanhq Python library v2.1.0. Always refer to official documentation for the latest updates.