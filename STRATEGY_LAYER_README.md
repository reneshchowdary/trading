# Strategy Signal Layer Documentation

## Overview

The Strategy Signal Layer is a clean, production-grade system that sits between market data ingestion and order execution. It consumes real-time market data, evaluates configurable trading strategies, and generates structured trading signals without directly placing orders.

**Key Principle**: Separation of concerns - signal generation is completely decoupled from order execution.

---

## Architecture

### Components

```
Market Data Layer
       ↓
  Tick Buffer
       ↓
Market Data Consumer ← Strategies (registered)
       ↓
  Signal Manager (duplicate suppression)
       ↓
Strategy Service (orchestrator)
       ↓
Execution Layer (optional callback)
```

### Core Modules

1. **`signal_types.py`** - Signal data structures and enumerations
2. **`base_strategy.py`** - Abstract base class for all strategies
3. **`signal_manager.py`** - Signal state management and duplicate suppression
4. **`market_data_consumer.py`** - Consumes ticks and feeds strategies
5. **`strategy_service.py`** - Main orchestrator service
6. **`simple_momentum_strategy.py`** - Example strategy implementation

---

## Signal Structure

### Signal Object

Every signal contains:

```python
@dataclass
class Signal:
    security_id: str              # Security identifier
    action: SignalAction          # BUY, SELL, HOLD, EXIT, NO_ACTION
    strategy_name: str            # Strategy that generated it
    timestamp: datetime           # When signal was generated
    strength: SignalStrength      # WEAK, MODERATE, STRONG
    reason: SignalReason          # Why signal was generated
    confidence: float             # 0.0 to 1.0
    current_price: float          # Price at signal generation
    target_price: Optional[float] # Target price (for entries)
    stop_loss: Optional[float]    # Stop loss price
    suggested_quantity: int       # Suggested order quantity
    indicators: dict              # Strategy indicators used
    conditions: dict              # Conditions that triggered signal
    notes: Optional[str]          # Additional context
```

### Signal Actions

- **BUY** - Enter long position
- **SELL** - Enter short position (or sell existing long)
- **HOLD** - Maintain current position
- **EXIT** - Close current position
- **NO_ACTION** - No trading action required

### Signal Reasons

Entry reasons:
- `MOMENTUM_SHIFT` - Price momentum detected
- `BREAKOUT` - Price breakout
- `REVERSAL` - Trend reversal
- `PATTERN_MATCH` - Chart pattern matched

Exit reasons:
- `TARGET_REACHED` - Profit target hit
- `STOP_LOSS_HIT` - Stop loss triggered
- `TRAILING_STOP` - Trailing stop triggered
- `TIME_EXIT` - Time-based exit

Hold reasons:
- `WAITING_CONFIRMATION` - Waiting for confirmation
- `INSUFFICIENT_VOLUME` - Low volume
- `NO_SETUP` - No trading setup present

---

## Creating a Strategy

### Step 1: Extend BaseStrategy

```python
from src.strategy.base_strategy import BaseStrategy, MarketData, StrategyConfig
from src.strategy.signal_types import Signal, SignalAction, SignalStrength, SignalReason

class MyStrategy(BaseStrategy):
    def __init__(self, security_ids: list[str], config: StrategyConfig, logger):
        super().__init__(
            strategy_name="MyStrategy",
            security_ids=security_ids,
            config=config,
            logger=logger
        )
        
        # Load strategy parameters
        self.param1 = config.get("param1", default_value)
        self.param2 = config.get("param2", default_value)
    
    def evaluate(self, market_data: MarketData) -> Optional[Signal]:
        """Core strategy logic."""
        
        # Validate data
        is_valid, error = self.validate_market_data(market_data)
        if not is_valid:
            return None
        
        # Record evaluation
        self.record_evaluation(market_data.security_id)
        
        # Your strategy logic here
        if buy_condition:
            signal = Signal(
                security_id=market_data.security_id,
                action=SignalAction.BUY,
                strategy_name=self.strategy_name,
                timestamp=market_data.timestamp,
                strength=SignalStrength.MODERATE,
                reason=SignalReason.MOMENTUM_SHIFT,
                confidence=0.75,
                current_price=market_data.ltp,
                target_price=target,
                stop_loss=stop,
                suggested_quantity=1,
                indicators={"indicator1": value1},
                conditions={"condition1": True}
            )
        else:
            signal = Signal(
                security_id=market_data.security_id,
                action=SignalAction.NO_ACTION,
                strategy_name=self.strategy_name,
                timestamp=market_data.timestamp,
                strength=SignalStrength.WEAK,
                reason=SignalReason.NO_SETUP,
                confidence=0.0,
                current_price=market_data.ltp
            )
        
        # Log signal
        self.log_signal(signal, market_data)
        
        return signal
```

### Step 2: Configure Strategy

```python
from src.strategy.base_strategy import StrategyConfig

config = StrategyConfig()
config.set("entry_threshold", 1.5)
config.set("exit_threshold", 2.0)
config.set("target_percent", 3.0)
```

### Step 3: Register with Service

```python
from src.strategy.strategy_service import StrategyService

# Create service
strategy_service = StrategyService(
    tick_buffer=tick_buffer,
    logger=logger,
    duplicate_suppression_seconds=60
)

# Create and register strategy
strategy = MyStrategy(
    security_ids=["1333", "11536"],
    config=config,
    logger=logger
)
strategy_service.register_strategy(strategy)

# Start service
strategy_service.start()
```

---

## Duplicate Signal Suppression

The Signal Manager automatically suppresses duplicate signals to reduce noise:

### Suppression Rules

1. **Time-based**: Same action within `min_signal_interval` (default 60s)
2. **State-based**: 
   - Entry signals when position already active
   - Exit signals when no position exists
3. **Action-based**: Consecutive identical actions

### Example

```
10:00:00 - BUY signal → Emitted
10:00:30 - BUY signal → Suppressed (within 60s)
10:01:30 - BUY signal → Suppressed (position active)
10:02:00 - EXIT signal → Emitted
10:02:30 - EXIT signal → Suppressed (no position)
```

---

## Market Data Interface

### MarketData Object

Strategies receive market data in this format:

```python
@dataclass
class MarketData:
    security_id: str
    timestamp: datetime
    ltp: float              # Last traded price
    volume: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    prev_close: float
    
    def get_change_percent(self) -> float:
        """Calculate % change from previous close."""
        return ((self.ltp - self.prev_close) / self.prev_close) * 100
    
    def is_valid(self) -> bool:
        """Check if data is valid."""
        return self.ltp > 0 and self.volume >= 0
```

---

## Integration with Execution Layer

### Optional Execution Callback

```python
def execute_signal(signal: Signal):
    """Handle actionable signals."""
    if signal.action == SignalAction.BUY:
        # Place buy order
        pass
    elif signal.action == SignalAction.EXIT:
        # Close position
        pass

# Register callback
strategy_service.set_execution_callback(execute_signal)
```

### Signal Filtering

Only actionable signals (BUY, SELL, EXIT) trigger the execution callback.
HOLD and NO_ACTION signals are logged but not forwarded.

---

## Monitoring and Statistics

### Service Statistics

```python
stats = strategy_service.get_statistics()
# Returns:
{
    "running": True,
    "strategies_registered": 2,
    "consumer": {
        "ticks_processed": 1500,
        "signals_generated": 45,
        "errors": 0,
        "signal_rate": 0.03
    },
    "signals": {
        "generated": 45,
        "suppressed": 12,
        "suppression_rate": 0.27,
        "by_action": {...}
    }
}
```

### Strategy Statistics

```python
stats = strategy_service.get_strategy_statistics("MyStrategy")
# Returns:
{
    "strategy_name": "MyStrategy",
    "enabled": True,
    "securities": ["1333", "11536"],
    "securities_count": 2,
    "evaluations_per_security": {
        "1333": "2026-03-30T14:25:00",
        "11536": "2026-03-30T14:25:01"
    },
    "last_evaluation": "2026-03-30T14:25:01"
}
```

### Signal History

```python
# Get all signals
history = strategy_service.get_signal_history(limit=100)

# Get signals for specific security
history = strategy_service.get_signal_history(
    security_id="1333",
    limit=50
)
```

---

## Example: Simple Momentum Strategy

See `src/strategy/simple_momentum_strategy.py` for a complete example.

### Strategy Logic

**Entry Rules:**
- BUY when price up >1% from previous close
- Calculate target (+3%) and stop loss (-2%)

**Exit Rules:**
- Exit when target reached (+3%)
- Exit when stop loss hit (-2%)
- Hold otherwise

### Configuration

```python
config = StrategyConfig()
config.set("entry_threshold", 1.0)   # 1% for entry
config.set("exit_threshold", 2.0)    # 2% stop loss
config.set("target_percent", 3.0)    # 3% target
```

---

## Best Practices

### 1. Strategy Design

- Keep strategies simple and focused
- Use clear, descriptive signal reasons
- Include sufficient context in indicators/conditions
- Log all decision points

### 2. Signal Generation

- Always validate market data first
- Record evaluations for tracking
- Provide confidence scores
- Include target and stop loss prices

### 3. Error Handling

- Strategies should never crash
- Return None or NO_ACTION on errors
- Log errors with context
- Validate all inputs

### 4. Performance

- Avoid heavy computation in evaluate()
- Cache expensive calculations
- Use efficient data structures
- Monitor evaluation frequency

### 5. Testing

- Test with historical data first
- Validate signal logic thoroughly
- Monitor suppression rates
- Track false signals

---

## File Structure

```
src/strategy/
├── __init__.py
├── signal_types.py              # Signal data structures
├── base_strategy.py             # Abstract base class
├── signal_manager.py            # Signal state management
├── market_data_consumer.py      # Market data consumption
├── strategy_service.py          # Main orchestrator
└── simple_momentum_strategy.py  # Example strategy
```

---

## Logging

All strategy operations are logged with structured format:

```
2026-03-30 14:25:00 | StrategyService | MarketDataConsumer | INFO | Signal generated: BUY 1333 by SimpleMomentum (strength=MODERATE, confidence=0.75)
2026-03-30 14:25:01 | StrategyService | SignalManager | INFO | Signal emitted: BUY 1333 (reason=MOMENTUM_SHIFT)
2026-03-30 14:25:30 | StrategyService | SignalManager | DEBUG | Signal suppressed: Duplicate action within interval
```

---

## Next Steps

1. **Create Custom Strategies**: Implement your trading logic
2. **Backtest**: Test strategies with historical data
3. **Paper Trade**: Run with live data, no execution
4. **Live Trade**: Connect execution callback for real trading

---

## Safety Notes

⚠️ **Important**:
- Strategies generate signals, they don't place orders
- Execution is optional and controlled separately
- Always test thoroughly before live trading
- Monitor signal quality and suppression rates
- Use appropriate position sizing

---

## Support

For issues or questions:
1. Check logs in `logs/system.log`
2. Review strategy statistics
3. Examine signal history
4. Validate market data quality

---

**Status**: Production Ready ✅

The strategy signal layer is complete and ready for use. It provides a solid foundation for building and testing trading strategies in a safe, observable, and maintainable way.