# Paper Trading System

## Overview

The paper trading system simulates trade execution on live market data without using real money. It runs the full strategy pipeline (market data → strategy → signals → options construction → execution → P&L tracking) with virtual orders and positions.

**Purpose:** Validate strategy behavior in real-time conditions before risking capital.

---

## Architecture

```
Market Data (Live/Simulated)
    ↓
Strategy Layer (DEMA/EMA Crossover)
    ↓
Signal Generation (BULLISH/BEARISH/EXIT)
    ↓
Options Trade Construction (Spreads)
    ↓
Paper Execution Engine (Virtual Orders)
    ↓
Position Tracker (Virtual Positions + P&L)
    ↓
Market Hours Enforcement
    ↓
Monitoring & Logging
```

---

## Components

### 1. Virtual Order (`src/paper_trading/virtual_order.py`)

Represents simulated orders without real broker interaction.

**Features:**
- Order lifecycle: PENDING → FILLED/REJECTED/CANCELLED
- Order types: ENTER_SPREAD, EXIT_SPREAD
- Transaction costs and slippage tracking
- Metadata for signal correlation

**Key Classes:**
- `VirtualOrder`: Order representation
- `VirtualOrderStatus`: Order status enum
- `VirtualOrderType`: Order type enum

### 2. Virtual Position (`src/paper_trading/virtual_position.py`)

Tracks simulated positions and P&L.

**Features:**
- Entry/exit tracking
- Real-time P&L calculation (unrealized and realized)
- Transaction cost tracking
- Days held and days to expiry calculation

**Key Class:**
- `VirtualPosition`: Position representation with P&L

### 3. Paper Execution Engine (`src/paper_trading/paper_execution_engine.py`)

Simulates order execution with realistic pricing.

**Features:**
- Immediate fill simulation
- Transaction costs (₹100 per trade default)
- Slippage (0.5% default)
- Order history tracking

**Key Methods:**
- `create_entry_order()`: Create entry order
- `create_exit_order()`: Create exit order
- `execute_entry_order()`: Simulate entry fill
- `execute_exit_order()`: Simulate exit fill

### 4. Position Tracker (`src/paper_trading/position_tracker.py`)

Manages virtual positions and cumulative P&L.

**Features:**
- Single position at a time (enforced)
- Continuous P&L updates
- Profit target and stop loss checking
- Position history and statistics

**Key Methods:**
- `open_position()`: Open new position
- `update_position()`: Update current position value
- `check_exit_conditions()`: Check profit target/stop loss
- `close_position()`: Close position and realize P&L

### 5. Paper Trading Service (`src/paper_trading/paper_trading_service.py`)

Main orchestrator for the paper trading pipeline.

**Features:**
- Market data processing
- Signal handling with cooldown (60 seconds)
- Exit-before-entry logic for opposite signals
- Market hours enforcement
- Status monitoring

**Key Methods:**
- `process_market_data()`: Process incoming market data
- `get_status()`: Get current status
- `print_status()`: Print status to console

---

## Configuration

### Default Parameters

```python
# Transaction Costs
transaction_cost_per_trade = 100.0  # ₹100 per trade

# Slippage
slippage_pct = 0.5  # 0.5% slippage

# Exit Rules
profit_target_pct = 50.0   # Exit at 50% profit
stop_loss_pct = 200.0      # Exit at 200% loss

# Signal Cooldown
signal_cooldown_seconds = 60  # Ignore duplicate signals within 60 seconds

# Options Parameters
otm_distance = 50          # Short strike 50 points OTM
hedge_distance = 100       # 100 point spread width
```

### Market Hours

- **Pre-open:** 09:00 - 09:15 IST (orders not accepted)
- **Regular:** 09:15 - 15:30 IST (trading allowed)
- **Post-close:** After 15:30 IST (orders not accepted)
- **Weekends:** Market closed

---

## Usage

### Running Paper Trading

```bash
python run_paper_trading.py
```

### Expected Output

```
======================================================================
PAPER TRADING SYSTEM
======================================================================

Strategy: DEMA(10)/EMA(21) Crossover
  - BULLISH Signal → SELL PUT SPREAD
  - BEARISH Signal → SELL CALL SPREAD
  - EXIT Signal → Close position

Underlying: NIFTY 50
Mode: PAPER TRADING (No real money)
======================================================================

✅ Paper trading system initialized

⚠️  This is PAPER TRADING - no real orders will be placed
⚠️  Market data integration required for live operation

Market Status: REGULAR
Can Place Orders: True
Reason: Market is open

======================================================================
SIMULATION MODE
======================================================================
Generating sample market data for demonstration...
In production, connect to live market data feed.

[10:30:15] 📊 Signal: BULLISH
[10:30:15] ✅ Trade: Entry executed

======================================================================
PAPER TRADING STATUS
======================================================================
Time: 2026-04-01 10:30:25
Last Signal: BULLISH

📊 OPEN POSITION:
  ID: POS_20260401_0001
  Direction: BULLISH
  Entry Credit: ₹245.50
  Current Value: ₹230.00
  Unrealized P&L: ₹15.50 (+6.31%)
  Days Held: 0.00
  Days to Expiry: 3.25

📈 CUMULATIVE STATISTICS:
  Total Positions: 0
  Win Rate: 0.0%
  Net P&L: ₹0.00
  Average P&L: ₹0.00
  Max Profit: ₹0.00
  Max Loss: ₹0.00
======================================================================
```

---

## Signal Handling

### Signal Flow

1. **Market Data** arrives (tick or candle)
2. **Strategy** evaluates and generates signal
3. **Signal Cooldown** check (avoid duplicates)
4. **Market Hours** check (only trade during regular hours)
5. **Position Check**:
   - If opposite signal → exit current position first
   - If same direction → ignore (already in position)
   - If no position → enter new position
6. **Options Construction** (spread selection)
7. **Virtual Execution** (simulate fill)
8. **Position Tracking** (update P&L)

### Signal Types

- **BULLISH**: Expect upward movement → Sell Put Spread
- **BEARISH**: Expect downward movement → Sell Call Spread
- **EXIT**: Close current position
- **NO_ACTION**: No trade action

### Exit Triggers

1. **Profit Target**: Unrealized P&L ≥ 50%
2. **Stop Loss**: Unrealized P&L ≤ -200%
3. **Expiry Proximity**: < 1 day to expiry
4. **Opposite Signal**: New signal in opposite direction
5. **Explicit EXIT Signal**: Strategy generates EXIT

---

## P&L Calculation

### For Credit Spreads

```
Entry:
  - Receive credit (e.g., ₹250)
  - Pay transaction cost (e.g., ₹100)
  - Net entry = ₹250 - ₹100 = ₹150

Current Value:
  - Spread value = debit to close (e.g., ₹200)
  - Unrealized P&L = entry_credit - current_value - entry_cost
  - Unrealized P&L = ₹250 - ₹200 - ₹100 = -₹50

Exit:
  - Pay debit to close (e.g., ₹180)
  - Pay transaction cost (e.g., ₹100)
  - Realized P&L = entry_credit - exit_debit - total_costs
  - Realized P&L = ₹250 - ₹180 - ₹200 = -₹130
```

### P&L Percentage

```
P&L % = (Realized P&L / Entry Credit) × 100
```

---

## Transaction Costs

### Components

1. **Fixed Cost per Trade**: ₹100 (default)
   - Includes brokerage, exchange charges, STT, GST
   - Applied on both entry and exit

2. **Slippage**: 0.5% (default)
   - Entry: Lower credit received
   - Exit: Higher debit paid

### Example

```
Entry:
  Estimated credit: ₹250
  Slippage (0.5%): ₹1.25
  Filled credit: ₹248.75
  Transaction cost: ₹100
  Net entry: ₹148.75

Exit:
  Estimated debit: ₹180
  Slippage (0.5%): ₹0.90
  Filled debit: ₹180.90
  Transaction cost: ₹100
  Total exit cost: ₹280.90

Realized P&L: ₹248.75 - ₹280.90 = -₹32.15
```

---

## Monitoring

### Real-Time Status

The system prints status every 10 ticks:

```
======================================================================
PAPER TRADING STATUS
======================================================================
Time: 2026-04-01 10:30:25
Last Signal: BULLISH

📊 OPEN POSITION:
  ID: POS_20260401_0001
  Direction: BULLISH
  Entry Credit: ₹245.50
  Current Value: ₹230.00
  Unrealized P&L: ₹15.50 (+6.31%)
  Days Held: 0.00
  Days to Expiry: 3.25

📈 CUMULATIVE STATISTICS:
  Total Positions: 5
  Win Rate: 60.0%
  Net P&L: ₹1,250.00
  Average P&L: ₹250.00
  Max Profit: ₹500.00
  Max Loss: -₹300.00
======================================================================
```

### Logging

All events are logged to `logs/paper_trading.log`:

```
[INFO] PaperTrading: Starting paper trading system
[INFO] Strategy: Active Parameters: DEMA=10, EMA=21
[INFO] PaperExecution: Paper execution engine initialized
[INFO] PositionTracker: Position tracker initialized
[INFO] PaperTrading: 📊 Signal received: BULLISH for NIFTY 50 @ ₹21,500.00
[INFO] PaperExecution: ✅ Entry order PAPER_20260401_000001 FILLED
[INFO] PositionTracker: ✅ Position POS_20260401_0001 OPENED
[INFO] PositionTracker: ✅ Position POS_20260401_0001 CLOSED: P&L=₹150.00 (+60.00%)
```

---

## Integration with Live Market Data

### Current State

The `run_paper_trading.py` script uses **simulated market data** for demonstration.

### Production Integration

To connect to live market data:

1. **Use existing market data service:**

```python
from src.market_data.service import MarketDataService
from src.market_data.subscription_manager import Instrument

# Initialize market data service
instruments = [
    Instrument(
        security_id="13",  # NIFTY 50 security ID
        symbol="NIFTY 50",
        exchange="NSE"
    )
]

market_data_service = MarketDataService(config, instruments)

# Subscribe to tick updates
def on_tick(tick_data):
    market_data = MarketData.from_tick(tick_data)
    result = paper_trading.process_market_data(market_data)
    # Handle result...

market_data_service.start(on_tick_callback=on_tick)
```

2. **Or use 15-minute candles:**

```python
# Process candles as they complete
def on_candle_complete(candle):
    market_data = MarketData(
        security_id="NIFTY 50",
        timestamp=candle.timestamp,
        ltp=candle.close,
        volume=candle.volume,
        open_price=candle.open,
        high_price=candle.high,
        low_price=candle.low,
        close_price=candle.close,
        prev_close=previous_candle.close
    )
    result = paper_trading.process_market_data(market_data)
```

---

## Differences from Backtesting

| Aspect | Backtesting | Paper Trading |
|--------|-------------|---------------|
| Data | Historical (complete) | Live (real-time) |
| Time | Replay at any speed | Real-time only |
| Execution | Simulated (perfect) | Simulated (realistic) |
| Market Hours | Optional | Enforced |
| Slippage | Optional | Always applied |
| Costs | Optional | Always applied |
| Interruptions | None | Possible (data gaps) |
| Purpose | Strategy validation | Live behavior validation |

---

## Limitations

### Current Limitations

1. **No Real Broker Integration**: Orders are not sent to broker
2. **Simplified Pricing**: Uses linear approximation, not real option pricing
3. **No Order Book**: Assumes immediate fills
4. **No Partial Fills**: Orders fill completely or not at all
5. **No Rejections**: Orders always fill (unless validation fails)
6. **Single Position**: Only one position at a time
7. **No Holiday Calendar**: Assumes weekdays are trading days

### Future Enhancements

1. Add real option pricing (Black-Scholes or market data)
2. Add order book simulation
3. Add partial fill simulation
4. Add rejection scenarios (margin, limits, etc.)
5. Add multi-position support
6. Integrate holiday calendar
7. Add performance analytics dashboard

---

## Testing

### Unit Tests

```bash
# Test virtual order
python -m pytest tests/test_virtual_order.py

# Test virtual position
python -m pytest tests/test_virtual_position.py

# Test paper execution
python -m pytest tests/test_paper_execution.py

# Test position tracker
python -m pytest tests/test_position_tracker.py
```

### Integration Test

```bash
# Run paper trading in simulation mode
python run_paper_trading.py
```

---

## Troubleshooting

### Issue: No signals generated

**Cause:** Strategy requires sufficient data (DEMA=10, EMA=21 needs ~50 candles)

**Solution:** Wait for strategy to accumulate data or use historical data for initialization

### Issue: Orders not executing

**Cause:** Market hours check failing

**Solution:** Verify system time is correct and market is open (09:15-15:30 IST on weekdays)

### Issue: P&L not updating

**Cause:** No market data updates

**Solution:** Verify market data feed is connected and sending updates

### Issue: Duplicate signals

**Cause:** Signal cooldown not working

**Solution:** Check signal timestamps and cooldown period (default 60 seconds)

---

## Safety Features

1. **Market Hours Enforcement**: No trading outside regular hours
2. **Signal Cooldown**: Prevents duplicate signal processing
3. **Position Limit**: Only one position at a time
4. **Exit-Before-Entry**: Opposite signals trigger exit first
5. **Profit Target**: Automatic exit at 50% profit
6. **Stop Loss**: Automatic exit at 200% loss
7. **Expiry Protection**: Automatic exit < 1 day to expiry
8. **Transaction Costs**: Always applied (realistic simulation)
9. **Slippage**: Always applied (realistic fills)
10. **Comprehensive Logging**: Full audit trail

---

## Next Steps

### Before Live Trading

1. ✅ Paper trading system implemented
2. ⏳ Run paper trading for 1-2 weeks
3. ⏳ Validate strategy behavior
4. ⏳ Verify P&L calculations
5. ⏳ Test edge cases (market close, gaps, etc.)
6. ⏳ Implement real option pricing
7. ⏳ Add broker integration
8. ⏳ Implement real order placement
9. ⏳ Add position reconciliation
10. ⏳ Start with small capital

---

## Support

For issues or questions:
1. Check logs: `logs/paper_trading.log`
2. Review this documentation
3. Check strategy logs: `logs/strategy_test.log`
4. Review options logs: `logs/test_options.log`

---

**Remember:** Paper trading is simulation. Real trading involves real risk. Always start with small capital and validate thoroughly before scaling.