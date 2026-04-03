# Options Trade-Construction Layer

## Overview

The Options Trade-Construction Layer translates directional signals from the DEMA/EMA strategy into defined-risk NIFTY options spreads. It provides a clean, safe, and minimal interface for constructing bull put spreads and bear call spreads based on market signals.

**Key Features:**
- Signal-to-spread translation
- Automatic strike selection
- Weekly expiry management
- Position state tracking
- Exit-before-entry logic
- One-position-at-a-time constraint
- Profit target and stop loss management

---

## Architecture

### Components

```
src/options/
├── options_types.py          # Core data structures
├── strike_selection.py       # Strike selection logic
├── expiry_selection.py       # Expiry management
├── position_state.py         # Position state tracking
├── spread_constructor.py     # Spread construction
├── trade_service.py          # Main orchestrator
└── __init__.py              # Module exports
```

### Data Flow

```
Strategy Signal (BUY/EXIT)
    ↓
OptionsTradeService.process_signal()
    ↓
SpreadConstructor
    ↓
StrikeSelector + ExpirySelector
    ↓
PositionStateManager (validation)
    ↓
Trade Instruction (ENTER/EXIT/EXIT_THEN_ENTER)
```

---

## Core Concepts

### Spread Types

**Bull Put Spread (Bullish)**
- Sell PUT at higher strike (short leg)
- Buy PUT at lower strike (long leg, hedge)
- Credit spread: receive premium upfront
- Profit if market stays above short strike

**Bear Call Spread (Bearish)**
- Sell CALL at lower strike (short leg)
- Buy CALL at higher strike (long leg, hedge)
- Credit spread: receive premium upfront
- Profit if market stays below short strike

### Strike Selection

**Bull Put Spread:**
```
ATM = round(spot_price / 50) * 50
Short Strike = ATM - 50  (slightly OTM)
Long Strike = Short Strike - 100  (hedge)

Example (spot = 24000):
Short: 23950 PUT
Long: 23850 PUT
Width: 100 points
```

**Bear Call Spread:**
```
ATM = round(spot_price / 50) * 50
Short Strike = ATM + 50  (slightly OTM)
Long Strike = Short Strike + 100  (hedge)

Example (spot = 24000):
Short: 24050 CALL
Long: 24150 CALL
Width: 100 points
```

### Expiry Selection

- **Weekly Expiry:** Every Thursday at 3:30 PM
- **Minimum Days:** 2 days before expiry to enter
- **Roll Logic:** Exit and re-enter if expiry < 1 day

### Position Discipline

**One Position at a Time:**
- Only one active spread position allowed
- Must exit before entering new position

**Exit-Before-Entry:**
- Opposite signal triggers exit of current position
- New position entered after exit completes

**Duplicate Prevention:**
- Same direction signals blocked for 5 minutes
- Prevents over-trading on noisy signals

---

## Usage

### Basic Usage

```python
from src.utils.logger import StructuredLogger
from src.strategy.signal_types import Signal, SignalAction
from src.options import OptionsTradeService

# Initialize service
logger = StructuredLogger("trading", "logs/trading.log")
service = OptionsTradeService(
    logger=logger,
    otm_distance=50,          # Distance from ATM for short strike
    hedge_distance=100,       # Distance between short and long
    min_days_to_expiry=2,     # Minimum days before expiry
    profit_target_pct=0.5,    # 50% of credit
    stop_loss_pct=2.0         # 200% of credit
)

# Process signal
spot_price = 24000.0
signal = Signal(...)  # From strategy

instruction = service.process_signal(signal, spot_price)

if instruction and instruction['action'] == 'ENTER':
    # Execute spread entry
    spread = instruction['spread']
    entry_credit = execute_spread_entry(spread)  # Your execution logic
    
    # Register position
    service.enter_position(instruction, entry_credit)
```

### Signal Processing

```python
# Bullish signal → Bull put spread
instruction = service.process_signal(bullish_signal, spot_price)
# Returns: {'action': 'ENTER', 'spread': OptionsSpread, ...}

# Exit signal → Close position
instruction = service.process_signal(exit_signal, spot_price)
# Returns: {'action': 'EXIT', 'exit_reason': '...'}

# Opposite signal → Exit then enter
instruction = service.process_signal(opposite_signal, spot_price)
# Returns: {'action': 'EXIT_THEN_ENTER', ...}
```

### Position Management

```python
# Check if position exists
if service.has_active_position():
    position = service.get_active_position()
    
    # Update P&L
    current_spread_value = get_current_spread_value()
    service.update_position_pnl(current_spread_value)
    
    # Check exit conditions
    exit_reason = service.check_exit_conditions()
    if exit_reason:
        service.exit_position(current_spread_value, exit_reason)
```

### Position Status

```python
# Get current status
status = service.get_position_status()
print(f"Active: {status['has_position']}")
print(f"Direction: {status.get('direction')}")
print(f"P&L: ₹{status.get('unrealized_pnl', 0):.2f}")

# Get statistics
stats = service.get_statistics()
print(f"Total trades: {stats['total_trades']}")
print(f"Win rate: {stats['win_rate']:.1f}%")
print(f"Total P&L: ₹{stats['total_pnl']:.2f}")
```

---

## Configuration

### OptionsTradeService Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `otm_distance` | 50 | Distance from ATM for short strike |
| `hedge_distance` | 100 | Distance between short and long strikes |
| `min_days_to_expiry` | 2 | Minimum days before expiry to enter |
| `profit_target_pct` | 0.5 | Profit target as % of credit (50%) |
| `stop_loss_pct` | 2.0 | Stop loss as % of credit (200%) |

### Example Configurations

**Conservative (Wider Spreads):**
```python
service = OptionsTradeService(
    logger=logger,
    otm_distance=100,      # Further OTM
    hedge_distance=150,    # Wider spread
    profit_target_pct=0.4  # Lower target
)
```

**Aggressive (Tighter Spreads):**
```python
service = OptionsTradeService(
    logger=logger,
    otm_distance=25,       # Closer to ATM
    hedge_distance=50,     # Tighter spread
    profit_target_pct=0.6  # Higher target
)
```

---

## Trade Instruction Format

### ENTER Instruction

```python
{
    "action": "ENTER",
    "spread": OptionsSpread(
        spread_type=SpreadType.BULL_PUT_SPREAD,
        direction=SpreadDirection.BULLISH,
        short_leg=OptionsContract(...),
        long_leg=OptionsContract(...),
        max_profit=0.0,  # Set after entry
        max_loss=100.0,
        breakeven=23950.0,
        entry_time=datetime(...)
    ),
    "direction": SpreadDirection.BULLISH,
    "spot_price": 24000.0,
    "signal": Signal(...)
}
```

### EXIT Instruction

```python
{
    "action": "EXIT",
    "exit_reason": "Exit signal received",
    "signal": Signal(...)
}
```

### EXIT_THEN_ENTER Instruction

```python
{
    "action": "EXIT_THEN_ENTER",
    "exit_reason": "Opposite signal received",
    "new_direction": SpreadDirection.BULLISH,
    "spot_price": 24000.0,
    "signal": Signal(...)
}
```

---

## Position Lifecycle

### Entry Flow

```
1. Signal received (BUY)
2. Check position constraints
   - No active position?
   - Not duplicate signal?
3. Select strikes and expiry
4. Construct spread
5. Validate spread structure
6. Return ENTER instruction
7. Execute spread entry
8. Register position with entry credit
```

### Exit Flow

```
1. Exit condition met
   - Exit signal received
   - Profit target reached
   - Stop loss hit
   - Expiry approaching
2. Get current spread value
3. Calculate final P&L
4. Close position
5. Add to history
6. Clear active position
```

---

## Risk Management

### Maximum Loss

```python
max_loss = spread_width = |short_strike - long_strike|

Example:
Short: 23950 PUT
Long: 23850 PUT
Max Loss: 100 points = ₹100 per spread
```

### Profit Target

```python
profit_target = entry_credit * profit_target_pct

Example:
Entry credit: ₹50
Target: 50% = ₹25
Exit when P&L >= ₹25
```

### Stop Loss

```python
stop_loss = entry_credit * stop_loss_pct

Example:
Entry credit: ₹50
Stop: 200% = ₹100
Exit when P&L <= -₹100
```

---

## Testing

### Run Tests

```bash
python3 test_options_layer.py
```

### Test Coverage

- Signal processing (BUY, EXIT)
- Spread construction
- Position entry/exit
- Duplicate prevention
- P&L tracking
- Exit conditions
- Statistics calculation

---

## Integration with Strategy

### Complete Flow

```python
# 1. Initialize components
logger = StructuredLogger("trading", "logs/trading.log")
strategy = DEMACrossoverStrategy(...)
options_service = OptionsTradeService(logger=logger)

# 2. Process market data
for tick in market_data_stream:
    # Update strategy
    signal = strategy.evaluate(tick)
    
    if signal.is_actionable():
        # Translate to options spread
        instruction = options_service.process_signal(
            signal, 
            tick.spot_price
        )
        
        if instruction:
            if instruction['action'] == 'ENTER':
                # Execute spread entry
                spread = instruction['spread']
                entry_credit = execute_spread(spread)
                options_service.enter_position(instruction, entry_credit)
            
            elif instruction['action'] == 'EXIT':
                # Execute spread exit
                current_value = get_spread_value()
                options_service.exit_position(
                    current_value,
                    instruction['exit_reason']
                )
    
    # Update position P&L
    if options_service.has_active_position():
        current_value = get_spread_value()
        options_service.update_position_pnl(current_value)
        
        # Check exit conditions
        exit_reason = options_service.check_exit_conditions()
        if exit_reason:
            options_service.exit_position(current_value, exit_reason)
```

---

## Logging

All operations are logged with structured logging:

```
2026-04-01 12:38:32 | trading | OptionsTradeService | INFO | Processing signal: BUY @ ₹24000.00
2026-04-01 12:38:32 | trading | SpreadConstructor | INFO | Bull put spread constructed: Short 23950 / Long 23850
2026-04-01 12:38:32 | trading | PositionState | INFO | Position opened: BULL_PUT_SPREAD (BULLISH) @ credit ₹50.00
2026-04-01 12:38:32 | trading | PositionState | INFO | Position closed: BULL_PUT_SPREAD (reason: Profit target, P&L: ₹25.00)
```

---

## Error Handling

### Common Scenarios

**No Active Position:**
```python
if not service.has_active_position():
    logger.warning("No position to exit")
    return
```

**Duplicate Signal:**
```python
instruction = service.process_signal(signal, spot_price)
if instruction is None:
    # Signal blocked (duplicate or constraint violation)
    return
```

**Invalid Spread:**
```python
is_valid, error = spread.validate_spread()
if not is_valid:
    logger.error(f"Invalid spread: {error}")
    return
```

---

## Best Practices

1. **Always check instruction before execution**
   ```python
   if instruction and instruction['action'] == 'ENTER':
       # Execute
   ```

2. **Update P&L regularly**
   ```python
   # Every tick or every minute
   service.update_position_pnl(current_value)
   ```

3. **Monitor exit conditions**
   ```python
   exit_reason = service.check_exit_conditions()
   if exit_reason:
       # Exit immediately
   ```

4. **Handle EXIT_THEN_ENTER**
   ```python
   if instruction['action'] == 'EXIT_THEN_ENTER':
       # 1. Exit current position
       # 2. Wait for confirmation
       # 3. Enter new position
   ```

5. **Log all operations**
   ```python
   logger.info("Position entered", extra={
       "spread_type": spread.spread_type.value,
       "credit": entry_credit
   })
   ```

---

## Troubleshooting

### Signal Not Generating Instruction

**Check:**
- Is there an active position? (one-at-a-time constraint)
- Is it a duplicate signal? (5-minute interval)
- Is expiry too close? (< 2 days)

### Position Not Entering

**Check:**
- Spread validation passed?
- Strike selection valid?
- Position manager constraints satisfied?

### P&L Not Updating

**Check:**
- Is position active?
- Is current spread value being fetched?
- Is update_position_pnl() being called?

---

## Future Enhancements

- [ ] Support for iron condors
- [ ] Dynamic strike selection based on volatility
- [ ] Position sizing based on account balance
- [ ] Greeks-based exit logic
- [ ] Multi-leg position management
- [ ] Backtesting integration

---

## Made with Bob

Clean, safe, and minimal options trade-construction for NIFTY spreads.