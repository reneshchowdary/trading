# DEMA/EMA Crossover Strategy

## Overview

The DEMA/EMA Crossover Strategy is a trend-following strategy that uses the crossover of two moving averages to generate trading signals:

- **Fast Signal Line**: DEMA (Double Exponential Moving Average) - Low-lag responsive indicator
- **Slow Signal Line**: EMA (Exponential Moving Average) - Trend confirmation
- **Trend Filter** (Optional): EMA-50 - Directional filter to reduce false signals

This is a **signal generation strategy only**. It does not place orders directly. Signals are passed to the execution layer for processing.

---

## Strategy Logic

### Entry Signals

**BUY Signal (Long Entry)**
- DEMA crosses **above** EMA (bullish crossover)
- Crossover strength >= minimum threshold (default: 0.1%)
- If trend filter enabled: Price must be above EMA-50

**EXIT Signal (Close Position)**
- DEMA crosses **below** EMA (bearish crossover)
- Crossover strength >= minimum threshold (default: 0.1%)

### Signal Suppression

The strategy includes duplicate signal suppression:
- Same signal type within 5 minutes (300 seconds) is suppressed
- Entry signal when position already active is suppressed
- Exit signal when no position exists is suppressed

---

## Configuration Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `dema_period` | 10 | DEMA calculation period (fast signal) |
| `ema_period` | 21 | EMA calculation period (slow signal) |
| `trend_filter_period` | 50 | Trend filter EMA period |
| `use_trend_filter` | True | Enable/disable trend filter |
| `min_crossover_strength` | 0.1 | Minimum % difference for valid crossover |

### Recommended Configurations

**Aggressive (More Signals)**
```python
config = StrategyConfig(
    dema_period=8,
    ema_period=17,
    use_trend_filter=False,
    min_crossover_strength=0.05
)
```

**Balanced (Default)**
```python
config = StrategyConfig(
    dema_period=10,
    ema_period=21,
    use_trend_filter=True,
    trend_filter_period=50,
    min_crossover_strength=0.1
)
```

**Conservative (Fewer, Higher Quality Signals)**
```python
config = StrategyConfig(
    dema_period=12,
    ema_period=26,
    use_trend_filter=True,
    trend_filter_period=50,
    min_crossover_strength=0.2
)
```

---

## Usage

### Basic Usage

```python
from src.strategy.dema_ema_crossover_strategy import DEMACrossoverStrategy
from src.strategy.base_strategy import StrategyConfig, MarketData
from src.utils.logger import StructuredLogger

# Initialize logger
logger = StructuredLogger("Trading", "logs/trading.log")

# Configure strategy
config = StrategyConfig(
    dema_period=10,
    ema_period=21,
    use_trend_filter=True,
    trend_filter_period=50,
    min_crossover_strength=0.1
)

# Create strategy instance
strategy = DEMACrossoverStrategy(
    security_ids=["1333"],  # HDFCBANK
    config=config,
    logger=logger
)

# Evaluate on market data
market_data = MarketData.from_tick(tick_data)
signal = strategy.evaluate(market_data)

if signal and signal.is_actionable():
    print(f"Signal: {signal.action.value} @ ₹{signal.current_price:.2f}")
    print(f"Reason: {signal.reason.value}")
    print(f"Confidence: {signal.confidence:.2f}")
```

### Integration with Existing System

The strategy integrates seamlessly with the existing strategy layer:

```python
from src.strategy.strategy_service import StrategyService

# Add to strategy service
strategy_service = StrategyService(logger)
strategy_service.register_strategy(dema_strategy)

# Strategy service will automatically evaluate on market data updates
```

---

## Signal Structure

Each signal includes comprehensive metadata:

```python
Signal(
    security_id="1333",
    action=SignalAction.BUY,  # or EXIT, HOLD, NO_ACTION
    strategy_name="DEMACrossover",
    timestamp=datetime.now(),
    strength=SignalStrength.MODERATE,  # STRONG, MODERATE, WEAK
    reason=SignalReason.MOVING_AVERAGE_CROSS,
    confidence=0.75,  # 0.0 to 1.0
    current_price=1500.50,
    target_price=None,  # Can be added by risk management
    stop_loss=None,     # Can be added by risk management
    suggested_quantity=1,
    indicators={
        "dema": 1502.30,
        "ema": 1498.50,
        "crossover_strength": 0.25,
        "dema_period": 10,
        "ema_period": 21
    },
    conditions={
        "bullish_crossover": True,
        "trend_aligned": True,
        "sufficient_strength": True
    },
    notes="DEMA crossed above EMA (strength: 0.25%)"
)
```

---

## Indicator Calculations

### DEMA (Double Exponential Moving Average)

DEMA reduces lag compared to standard EMA while maintaining smoothness:

```
DEMA = 2 * EMA(price, period) - EMA(EMA(price, period), period)
```

**Advantages:**
- Lower lag than EMA
- Responds faster to price changes
- Maintains smooth trend following

### EMA (Exponential Moving Average)

Standard exponential moving average with smoothing factor:

```
Multiplier = 2 / (period + 1)
EMA = (Price * Multiplier) + (Previous_EMA * (1 - Multiplier))
```

### Crossover Detection

A crossover is detected when:
1. Previous DEMA <= Previous EMA
2. Current DEMA > Current EMA (bullish)

OR

1. Previous DEMA >= Previous EMA
2. Current DEMA < Current EMA (bearish)

**Crossover Strength:**
```
Strength = abs((DEMA - EMA) / EMA) * 100
```

---

## Data Requirements

### Minimum Data Points

The strategy requires sufficient historical data before generating signals:

- **DEMA calculation**: 2 * dema_period points
- **EMA calculation**: ema_period points
- **Trend filter**: trend_filter_period points (if enabled)
- **Buffer**: +5 points for stability

**Default minimum**: 26 data points (with default config)

### Warm-up Period

When the strategy first starts:
1. Collects price history until minimum data requirement met
2. Returns `NO_ACTION` signals with reason `INSUFFICIENT_DATA`
3. Once sufficient data collected, begins normal evaluation

---

## Logging and Observability

### Log Levels

**INFO**: Signal generation, crossovers detected
```
2026-04-01 10:30:15 | Strategy.DEMACrossover | INFO | BULLISH CROSSOVER - DEMA(1502.30) crossed above EMA(1498.50), Strength=0.25%
```

**DEBUG**: Indicator values, evaluation cycles
```
2026-04-01 10:30:15 | Strategy.DEMACrossover | DEBUG | 1333: Price=1500.50, DEMA=1502.30, EMA=1498.50
```

**WARNING**: Invalid data, calculation failures
```
2026-04-01 10:30:15 | Strategy.DEMACrossover | WARNING | 1333: Indicator calculation failed
```

### Key Log Messages

- `"Strategy initialized"` - Strategy created with config
- `"Insufficient data"` - Building price history
- `"BULLISH CROSSOVER"` - Buy signal generated
- `"BEARISH CROSSOVER"` - Exit signal generated
- `"Duplicate signal suppressed"` - Signal filtered out

---

## Testing

### Unit Test (Indicator Calculations)

```bash
python3 test_indicators.py
```

Tests:
- EMA calculation accuracy
- DEMA calculation accuracy
- Crossover detection logic

### Integration Test (Full Strategy)

```bash
python3 test_dema_strategy.py
```

Tests:
- Strategy initialization
- Signal generation
- Duplicate suppression
- Price history management

---

## Performance Characteristics

### Strengths

✅ **Low Lag**: DEMA responds quickly to trend changes
✅ **Clear Signals**: Crossover logic is unambiguous
✅ **Trend Following**: Captures sustained moves
✅ **Configurable**: Easy to tune for different markets
✅ **Robust**: Handles missing data gracefully

### Limitations

⚠️ **Whipsaws**: Can generate false signals in ranging markets
⚠️ **Lag**: Still has some lag despite DEMA optimization
⚠️ **Late Entries**: May enter after significant move already occurred
⚠️ **No Targets**: Does not provide profit targets (by design)

### Recommended Use Cases

**Best For:**
- Trending markets
- Medium to long-term trends
- Liquid instruments with smooth price action

**Avoid:**
- Highly volatile, choppy markets
- Very short timeframes (< 5 minutes)
- Low liquidity instruments

---

## Risk Management Integration

The strategy generates signals only. Risk management should be handled separately:

### Stop Loss Placement

**Suggested approaches:**
- ATR-based stops (e.g., 2 * ATR below entry)
- Fixed percentage stops (e.g., 2% below entry)
- Support/resistance based stops

### Position Sizing

**Suggested approaches:**
- Fixed quantity (e.g., 1 share for testing)
- Risk-based sizing (e.g., risk 1% of capital per trade)
- Volatility-adjusted sizing

### Profit Targets

**Suggested approaches:**
- Risk-reward ratio (e.g., 2:1 or 3:1)
- Trailing stops
- Exit on opposite crossover (built-in)

---

## Backtesting

The strategy can be backtested using the existing backtesting framework:

```python
from src.backtesting.backtest_service import BacktestService
from src.backtesting.data_loader import HistoricalDataLoader

# Load historical data
data_loader = HistoricalDataLoader()
data = data_loader.load_csv("data/historical/HDFCBANK.csv")

# Run backtest
backtest_service = BacktestService(logger)
results = backtest_service.run_backtest(
    strategy=dema_strategy,
    historical_data=data,
    initial_capital=100000
)

# Analyze results
print(f"Total Return: {results.total_return:.2f}%")
print(f"Win Rate: {results.win_rate:.2f}%")
print(f"Max Drawdown: {results.max_drawdown:.2f}%")
```

---

## Future Enhancements

Potential improvements (not in current scope):

1. **Adaptive Periods**: Automatically adjust DEMA/EMA periods based on market volatility
2. **Volume Confirmation**: Require volume spike for signal validation
3. **Multiple Timeframes**: Confirm signals across different timeframes
4. **Dynamic Thresholds**: Adjust crossover strength threshold based on volatility
5. **Machine Learning**: Use ML to optimize parameters for current market regime

---

## Troubleshooting

### No Signals Generated

**Possible causes:**
1. Insufficient data points (check logs for "Insufficient data")
2. No crossovers occurring (market not trending)
3. Crossover strength below threshold
4. Trend filter blocking signals

**Solutions:**
- Wait for more data to accumulate
- Reduce `min_crossover_strength`
- Disable trend filter temporarily
- Check indicator values in logs

### Too Many Signals

**Possible causes:**
1. Crossover threshold too low
2. Trend filter disabled in choppy market
3. Periods too short

**Solutions:**
- Increase `min_crossover_strength`
- Enable trend filter
- Increase DEMA/EMA periods

### Signals Not Actionable

**Possible causes:**
1. Duplicate suppression active
2. Position already exists (for BUY)
3. No position exists (for EXIT)

**Solutions:**
- Check signal state tracking
- Verify position management integration
- Review duplicate suppression logs

---

## References

### Technical Indicators

- **DEMA**: Developed by Patrick Mulloy (1994)
- **EMA**: Standard exponential moving average
- **Crossover Strategy**: Classic technical analysis approach

### Related Documentation

- `src/strategy/base_strategy.py` - Base strategy framework
- `src/strategy/signal_types.py` - Signal type definitions
- `STRATEGY_LAYER_README.md` - Strategy layer overview

---

## Support

For issues or questions:
1. Check logs in `logs/strategy_test.log`
2. Run indicator test: `python3 test_indicators.py`
3. Review signal metadata for diagnostic information
4. Enable DEBUG logging for detailed evaluation traces

---

**Made with Bob** 🤖