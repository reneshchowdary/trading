# Order Execution Layer

## Overview

The Order Execution Layer provides production-grade order management capabilities for the automated trading system. It handles order placement, modification, cancellation, position tracking, and comprehensive safety controls.

**Status**: ✅ Complete - Ready for testing

**Mode**: Dry-run enabled by default (no actual orders placed)

---

## Architecture

### Components

1. **Order Types** (`order_types.py`)
   - Type-safe order definitions
   - Enumerations for exchange segments, transaction types, order types, etc.
   - Request/response dataclasses

2. **Order Validator** (`order_validator.py`)
   - Pre-execution validation
   - Quantity, price, and fund checks
   - Configurable safety limits

3. **Order Executor** (`order_executor.py`)
   - Safe wrapper around Dhan broker API
   - Dry-run mode support
   - Order placement, modification, cancellation
   - Status tracking

4. **Position Manager** (`position_manager.py`)
   - Real-time position tracking
   - Holdings management
   - Fund limits monitoring
   - Portfolio statistics

5. **Order Tracker** (`order_tracker.py`)
   - Order lifecycle management
   - Status change tracking
   - Order history maintenance
   - Active order monitoring

6. **Safety Controls** (`safety_controls.py`)
   - Kill switch functionality
   - Daily loss limits
   - Position size limits
   - Order value limits
   - Order count limits

7. **Execution Service** (`service.py`)
   - Orchestrates all components
   - Unified API for order operations
   - Continuous monitoring loop
   - Comprehensive status reporting

---

## Safety Features

### Kill Switch
- Emergency stop for all trading
- Can be engaged manually or automatically
- Prevents all order placement when active
- Logs reason and timestamp

### Position Limits
- Maximum position value per security: ₹100,000
- Maximum total portfolio value: ₹500,000
- Maximum number of positions: 10

### Order Limits
- Maximum order value: ₹50,000
- Maximum orders per day: 100
- Quantity limits: 1-10,000 shares
- Price bounds: ₹0.01 - ₹100,000

### Daily Loss Limit
- Maximum daily loss: ₹10,000
- Automatically engages kill switch when breached
- Tracks realized and unrealized P&L

### Validation Checks
- Fund sufficiency verification
- Price reasonableness checks
- Quantity validation
- Order value calculation
- Pre-execution validation

---

## Usage

### Basic Setup

```python
from src.utils.config import Config
from src.utils.logger import StructuredLogger
from src.execution.service import ExecutionService
from src.execution.safety_controls import SafetyLimits

# Initialize
config = Config(
    dhan_client_id="YOUR_CLIENT_ID",
    dhan_access_token="YOUR_ACCESS_TOKEN"
)
logger = StructuredLogger("ExecutionService", "logs/execution.log")

# Create service in dry-run mode
service = ExecutionService(
    config=config,
    logger=logger,
    dry_run=True  # Set to False for live trading
)

# Start service
service.start()
```

### Placing Orders

```python
from src.execution.order_types import (
    OrderRequest, ExchangeSegment, TransactionType,
    OrderType, ProductType, Validity
)

# Create order request
order = OrderRequest(
    security_id="1333",  # HDFCBANK
    exchange_segment=ExchangeSegment.NSE_EQ,
    transaction_type=TransactionType.BUY,
    quantity=10,
    order_type=OrderType.LIMIT,
    product_type=ProductType.INTRADAY,
    price=1650.50,
    validity=Validity.DAY
)

# Place order
response = service.place_order(order)

if response.is_successful():
    print(f"Order placed: {response.order_id}")
else:
    print(f"Order failed: {response.remarks}")
```

### Modifying Orders

```python
# Modify order price
response = service.modify_order(
    order_id="ORDER_ID",
    price=1655.00
)

# Modify order quantity
response = service.modify_order(
    order_id="ORDER_ID",
    quantity=15
)
```

### Cancelling Orders

```python
response = service.cancel_order("ORDER_ID")

if response.is_successful():
    print("Order cancelled successfully")
```

### Checking Order Status

```python
order_info = service.get_order_status("ORDER_ID")

if order_info:
    print(f"Status: {order_info.order_status}")
    print(f"Traded: {order_info.traded_quantity}/{order_info.quantity}")
    print(f"Average Price: {order_info.average_price}")
```

### Position Management

```python
# Refresh positions
service.position_manager.refresh_positions()

# Get specific position
position = service.position_manager.get_position("1333")
if position:
    print(f"Quantity: {position.quantity}")
    print(f"P&L: {position.unrealized_profit}")

# Get portfolio summary
summary = service.position_manager.get_portfolio_summary()
print(f"Total Positions: {summary['total_positions']}")
print(f"Available Funds: {summary['available_funds']}")
print(f"Total P&L: {summary['total_realized_pnl'] + summary['total_unrealized_pnl']}")
```

### Safety Controls

```python
# Engage kill switch
service.engage_kill_switch("Manual intervention required")

# Disengage kill switch
service.disengage_kill_switch()

# Check safety status
summary = service.safety_controls.get_summary()
print(f"Status: {summary['status']}")
print(f"Daily Orders: {summary['daily_stats']['total_orders']}")
print(f"Daily P&L: {summary['daily_stats']['total_pnl']}")

# Custom safety limits
custom_limits = SafetyLimits(
    max_daily_loss=5000.0,
    max_position_value=50000.0,
    max_order_value=25000.0,
    max_positions=5
)

service = ExecutionService(
    config=config,
    logger=logger,
    dry_run=True,
    safety_limits=custom_limits
)
```

### Monitoring Loop

```python
# Run continuous monitoring
service.run_monitoring_loop(interval=60)  # Refresh every 60 seconds
```

### Service Status

```python
status = service.get_service_status()

print(f"Running: {status['running']}")
print(f"Dry Run: {status['dry_run']}")
print(f"Active Orders: {status['orders']['active_orders']}")
print(f"Total Positions: {status['portfolio']['total_positions']}")
print(f"Kill Switch: {status['safety']['kill_switch']['engaged']}")
```

---

## Order Types Reference

### Exchange Segments
- `NSE_EQ` - NSE Equity
- `NSE_FNO` - NSE Futures & Options
- `NSE_CURRENCY` - NSE Currency
- `BSE_EQ` - BSE Equity
- `BSE_FNO` - BSE Futures & Options
- `MCX_COMM` - MCX Commodity

### Transaction Types
- `BUY` - Buy order
- `SELL` - Sell order

### Order Types
- `LIMIT` - Limit order (specify price)
- `MARKET` - Market order (best available price)
- `STOP_LOSS` - Stop loss order
- `STOP_LOSS_MARKET` - Stop loss market order

### Product Types
- `INTRADAY` - Intraday (MIS)
- `DELIVERY` - Delivery (CNC)
- `MARGIN` - Margin (NRML)
- `BRACKET_ORDER` - Bracket order
- `COVER_ORDER` - Cover order

### Validity
- `DAY` - Valid for the day
- `IOC` - Immediate or Cancel

---

## Error Handling

### Validation Errors
```python
response = service.place_order(order)

if not response.is_successful():
    if "validation" in response.remarks.lower():
        print("Validation failed:", response.remarks)
    elif "safety control" in response.remarks.lower():
        print("Safety control triggered:", response.remarks)
    else:
        print("Order failed:", response.remarks)
```

### Exception Handling
```python
try:
    response = service.place_order(order)
except Exception as e:
    logger.error("ExecutionService", "Order placement exception", e)
```

---

## Logging

All operations are logged with structured logging:

```
2026-03-30 19:00:00 | ExecutionService | OrderExecutor | INFO | Placing order: BUY 10 x 1333 @ LIMIT
2026-03-30 19:00:01 | ExecutionService | OrderValidator | INFO | Order validation passed
2026-03-30 19:00:01 | ExecutionService | OrderExecutor | INFO | DRY RUN: Order validated but not placed
2026-03-30 19:00:01 | ExecutionService | OrderTracker | INFO | Started tracking order DRY_RUN_ORDER
2026-03-30 19:00:01 | ExecutionService | SafetyControls | INFO | Order recorded (total: 1)
```

Log files:
- `logs/execution.log` - Execution service logs
- `logs/system.log` - System-wide logs

---

## Testing

### Dry-Run Mode

**Always test in dry-run mode first!**

```python
# Dry-run mode (default)
service = ExecutionService(
    config=config,
    logger=logger,
    dry_run=True  # Orders validated but not placed
)
```

In dry-run mode:
- All validation is performed
- No actual orders are sent to broker
- Order IDs are prefixed with "DRY_RUN_"
- All logging and tracking works normally
- Safety controls are enforced

### Test Checklist

Before going live:

- [ ] Test order placement in dry-run mode
- [ ] Test order modification
- [ ] Test order cancellation
- [ ] Test position tracking
- [ ] Test safety controls
- [ ] Test kill switch
- [ ] Test daily loss limit
- [ ] Test position limits
- [ ] Verify logging is working
- [ ] Monitor for 1+ hour in dry-run mode

---

## Live Trading

### Enabling Live Mode

```python
# CAUTION: This will place real orders!
service = ExecutionService(
    config=config,
    logger=logger,
    dry_run=False  # Live trading enabled
)
```

### Pre-Live Checklist

- [ ] Thoroughly tested in dry-run mode
- [ ] Safety limits configured appropriately
- [ ] Kill switch mechanism tested
- [ ] Monitoring and alerting in place
- [ ] Sufficient funds in account
- [ ] Market hours verified
- [ ] Emergency procedures documented

### Best Practices

1. **Start Small**: Begin with minimal position sizes
2. **Monitor Closely**: Watch first few trades carefully
3. **Use Safety Limits**: Keep conservative limits initially
4. **Have Kill Switch Ready**: Know how to stop trading immediately
5. **Check Logs**: Review logs regularly for issues
6. **Verify Positions**: Cross-check positions with broker platform

---

## Configuration

### Environment Variables

Required:
```bash
DHAN_CLIENT_ID=your_client_id
DHAN_ACCESS_TOKEN=your_access_token
```

### Safety Limits Configuration

```python
from src.execution.safety_controls import SafetyLimits

limits = SafetyLimits(
    max_daily_loss=10000.0,          # Maximum daily loss (₹)
    max_position_value=100000.0,     # Maximum position value (₹)
    max_portfolio_value=500000.0,    # Maximum portfolio value (₹)
    max_order_value=50000.0,         # Maximum order value (₹)
    max_positions=10,                # Maximum number of positions
    max_orders_per_day=100           # Maximum orders per day
)
```

---

## Troubleshooting

### Order Rejected

**Check:**
1. Validation errors in logs
2. Safety control limits
3. Available funds
4. Kill switch status
5. Market hours

### Position Not Updating

**Solutions:**
1. Call `refresh_positions()` manually
2. Check broker API connectivity
3. Verify order was actually filled
4. Check logs for API errors

### Kill Switch Engaged

**To Disengage:**
```python
service.disengage_kill_switch()
```

**Check Why It Was Engaged:**
```python
info = service.safety_controls.get_kill_switch_info()
print(f"Reason: {info['reason']}")
print(f"Time: {info['timestamp']}")
```

---

## API Reference

### ExecutionService

**Methods:**
- `start()` - Start the service
- `stop()` - Stop the service
- `place_order(order)` - Place an order
- `modify_order(order_id, ...)` - Modify an order
- `cancel_order(order_id)` - Cancel an order
- `get_order_status(order_id)` - Get order status
- `engage_kill_switch(reason)` - Engage kill switch
- `disengage_kill_switch()` - Disengage kill switch
- `refresh_state()` - Refresh positions and orders
- `get_service_status()` - Get comprehensive status
- `run_monitoring_loop(interval)` - Run continuous monitoring

### PositionManager

**Methods:**
- `refresh_positions()` - Refresh positions from broker
- `refresh_holdings()` - Refresh holdings from broker
- `refresh_fund_limits()` - Refresh fund limits from broker
- `get_position(security_id)` - Get specific position
- `get_all_positions()` - Get all positions
- `get_available_funds()` - Get available funds
- `has_position(security_id)` - Check if position exists
- `get_portfolio_summary()` - Get portfolio statistics

### OrderTracker

**Methods:**
- `track_order(order_info)` - Start tracking an order
- `update_order(order_id)` - Update order from broker
- `update_all_active_orders()` - Update all active orders
- `refresh_all_orders()` - Refresh complete order list
- `get_order(order_id)` - Get tracked order
- `get_active_orders()` - Get all active orders
- `get_orders_by_security(security_id)` - Get orders for security
- `get_order_history(limit)` - Get order history
- `get_statistics()` - Get tracking statistics

### SafetyControls

**Methods:**
- `engage_kill_switch(reason)` - Engage kill switch
- `disengage_kill_switch()` - Disengage kill switch
- `can_place_order(...)` - Check if order can be placed
- `update_daily_stats(...)` - Update daily statistics
- `record_order()` - Record order placement
- `get_summary()` - Get safety control summary

---

## Next Steps

1. **Test in Dry-Run Mode**: Thoroughly test all functionality
2. **Monitor Performance**: Run monitoring loop for extended period
3. **Verify Safety Controls**: Test all safety mechanisms
4. **Review Logs**: Ensure logging is comprehensive
5. **Gradual Rollout**: Start with small positions in live mode

---

## Support

For issues or questions:
1. Check logs in `logs/execution.log`
2. Review this documentation
3. Verify configuration
4. Test in dry-run mode first

---

**Made with Bob** 🤖