# Options Backtesting Layer

## Overview

The Options Backtesting Layer validates options spread strategies offline using historical data. It simulates the complete flow: strategy signals → options spread construction → trade execution → P&L tracking.

**Key Features:**
- Simplified option pricing model for backtesting
- Spread P&L simulation
- Integration with DEMA/EMA strategy
- Position lifecycle management
- Performance metrics and reporting

---

## Architecture

### Flow

```
Historical Data
    ↓
Strategy (DEMA/EMA)
    ↓
Signal Generation
    ↓
Options Trade Service
    ↓
Spread Construction
    ↓
Options Spread Simulator
    ↓
P&L Tracking & Metrics
```

### Components

1. **`options_pricing.py`** - Simplified option pricing model
2. **`options_spread_simulator.py`** - Spread trade simulation
3. **`options_backtest_engine.py`** - Main backtest orchestrator
4. **`options_backtest_service.py`** - High-level service interface

---

## Quick Start

### Basic Usage

```python
from datetime import datetime
from src.utils.logger import StructuredLogger
from src.strategy.dema_ema_crossover_strategy import DEMACrossoverStrategy
from src.strategy.base_strategy import StrategyConfig
from src.backtesting.options_backtest_service import OptionsBacktestService
from src.backtesting.data_types import TimeFrame

# Initialize
logger = StructuredLogger("backtest", "logs/backtest.log")
service = OptionsBacktestService(logger)

# Configure strategy
config = StrategyConfig()
config.set("dema_period", 10)
config.set("ema_period", 21)
config.set("use_trend_filter", True)

strategy = DEMACrossoverStrategy(
    security_ids=["NIFTY 50"],
    config=config,
    logger=logger
)

# Run backtest
results, engine = service.run_backtest(
    strategy=strategy,
    security_id="NIFTY 50",
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 12, 31),
    data_file="data/historical/NIFTY_2024.csv",
    timeframe=TimeFrame.DAY,
    otm_distance=50,
    hedge_distance=100,
    profit_target_pct=0.5,
    stop_loss_pct=2.0
)

# Print results
service.print_summary(results)

# Save results
service.save_results(results, "results/backtest.json")
```

### Run Script

```bash
python3 run_options_backtest.py
```

---

## Option Pricing Model

### Simplified Pricing

The backtesting layer uses a **simplified, deterministic pricing model** designed for consistent simulation, not real-world accuracy.

**Formula:**
```
Premium = Intrinsic Value + Time Value

Intrinsic Value = max(0, moneyness)
Time Value = f(distance_from_strike, days_to_expiry)
```

**Key Assumptions:**
- Linear approximation based on moneyness
- Time decay proportional to days remaining
- No volatility modeling
- No Greeks calculation

**Purpose:**
- Provide consistent spread value estimates
- Enable P&L tracking over time
- Simulate profit targets and stop losses

**Not Suitable For:**
- Real pricing
- Volatility analysis
- Greeks-based strategies
- Precise premium estimation

---

## Spread Simulation

### Bull Put Spread

**Structure:**
- Sell PUT at higher strike (short leg)
- Buy PUT at lower strike (long leg, hedge)

**Example:**
```
Spot: 24000
Short: 23950 PUT (sell)
Long: 23850 PUT (buy, hedge)
Width: 100 points
Entry Credit: ₹50
Max Loss: ₹100
```

**P&L Calculation:**
```python
# Entry
entry_credit = 50.0  # Received premium

# During trade
current_debit = 30.0  # Cost to close
unrealized_pnl = entry_credit - current_debit  # ₹20 profit

# Exit
exit_debit = 25.0
realized_pnl = entry_credit - exit_debit  # ₹25 profit
```

### Exit Conditions

1. **Profit Target** - 50% of entry credit (default)
2. **Stop Loss** - 200% of entry credit (default)
3. **Exit Signal** - Strategy generates EXIT signal
4. **Expiry Approaching** - < 1 day to expiry

---

## Configuration

### Backtest Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `otm_distance` | 50 | Distance from ATM for short strike |
| `hedge_distance` | 100 | Distance between short and long strikes |
| `profit_target_pct` | 0.5 | Profit target as % of credit (50%) |
| `stop_loss_pct` | 2.0 | Stop loss as % of credit (200%) |

### Example Configurations

**Conservative:**
```python
results, engine = service.run_backtest(
    ...
    otm_distance=100,      # Further OTM
    hedge_distance=150,    # Wider spread
    profit_target_pct=0.4, # Lower target
    stop_loss_pct=1.5      # Tighter stop
)
```

**Aggressive:**
```python
results, engine = service.run_backtest(
    ...
    otm_distance=25,       # Closer to ATM
    hedge_distance=50,     # Tighter spread
    profit_target_pct=0.6, # Higher target
    stop_loss_pct=2.5      # Wider stop
)
```

---

## Results Format

### Performance Metrics

```json
{
  "performance": {
    "total_trades": 12,
    "winning_trades": 8,
    "losing_trades": 4,
    "win_rate": 66.7,
    "total_pnl": 450.00,
    "avg_pnl": 37.50,
    "max_profit": 125.00,
    "max_loss": -95.00
  }
}
```

### Trade Details

```json
{
  "trades": [
    {
      "entry_time": "2024-01-15T00:00:00",
      "entry_credit": 50.00,
      "entry_spot": 24000.00,
      "exit_time": "2024-01-20T00:00:00",
      "exit_debit": 25.00,
      "exit_spot": 24150.00,
      "exit_reason": "Profit target reached",
      "pnl": 25.00,
      "pnl_percent": 50.0,
      "spread_type": "BULL_PUT_SPREAD",
      "direction": "BULLISH"
    }
  ]
}
```

---

## Data Requirements

### Historical Data Format

**CSV Format:**
```csv
timestamp,open,high,low,close,volume
2024-01-01,21500.00,21600.00,21450.00,21550.00,1000000
2024-01-02,21550.00,21650.00,21500.00,21600.00,1100000
```

**Minimum Requirements:**
- At least 55 candles (for DEMA/EMA with trend filter)
- Chronological order
- Valid OHLC data
- Positive prices and volume

### Sample Data

Sample NIFTY data provided in:
```
data/historical/NIFTY_2024_sample.csv
```

---

## Interpreting Results

### Win Rate Analysis

- **> 70%** - Excellent (but verify not overfitted)
- **50-70%** - Good for credit spreads
- **< 50%** - Strategy needs adjustment

### P&L Analysis

**Positive Total P&L:**
- Strategy is profitable over the period
- Check consistency across time

**Negative Total P&L:**
- Strategy unprofitable
- Review entry/exit logic
- Consider parameter adjustment

### Risk/Reward

```python
risk_reward = max_profit / abs(max_loss)
```

- **> 1.0** - Good risk/reward
- **0.5-1.0** - Acceptable for credit spreads
- **< 0.5** - Poor risk/reward

### Trade Frequency

```python
trades_per_month = total_trades / months
```

- **< 1** - Too selective, missing opportunities
- **1-5** - Good frequency
- **> 10** - Too frequent, high costs

---

## Limitations

### Pricing Model

⚠️ **The simplified pricing model is NOT accurate for:**
- Real option pricing
- Volatility analysis
- Greeks calculation
- Precise premium estimation

### Backtesting Limitations

- **No slippage modeling** - Assumes perfect fills
- **No transaction costs** - Ignores brokerage/taxes
- **No liquidity constraints** - Assumes infinite liquidity
- **Simplified expiry** - Weekly Thursday expiry only
- **No early assignment** - Assumes European-style

### Data Limitations

- Requires clean historical data
- No intraday price action
- No real option chain data
- Approximates prev_close

---

## Best Practices

### 1. Data Quality

- Use clean, validated historical data
- Ensure sufficient data points (100+ candles)
- Check for gaps and anomalies

### 2. Strategy Validation

- Test on multiple time periods
- Use out-of-sample data
- Compare with buy-and-hold
- Validate assumptions

### 3. Parameter Optimization

- Don't overfit to historical data
- Test parameter sensitivity
- Use walk-forward analysis
- Validate on different periods

### 4. Risk Management

- Review max drawdown
- Analyze losing streaks
- Check position sizing
- Validate stop losses

### 5. Realistic Expectations

- Backtest results ≠ future performance
- Account for costs and slippage
- Consider market regime changes
- Start with paper trading

---

## Troubleshooting

### No Trades Generated

**Possible Causes:**
- Insufficient data (< 55 candles for DEMA/EMA)
- Strategy parameters too strict
- No crossover signals in data

**Solutions:**
- Use more historical data
- Adjust strategy parameters
- Check signal generation logs

### All Trades Losing

**Possible Causes:**
- Poor strategy logic
- Unfavorable market conditions
- Stop loss too tight

**Solutions:**
- Review strategy signals
- Test on different periods
- Adjust risk parameters

### Unrealistic Results

**Possible Causes:**
- Overfitted parameters
- Look-ahead bias
- Data quality issues

**Solutions:**
- Test on out-of-sample data
- Validate data quality
- Simplify strategy logic

---

## Example Workflows

### Workflow 1: Basic Validation

```python
# 1. Load historical data
# 2. Run backtest with default parameters
# 3. Review results
# 4. Check trade details
# 5. Validate on different period
```

### Workflow 2: Parameter Optimization

```python
# Test different OTM distances
for otm in [25, 50, 75, 100]:
    results, _ = service.run_backtest(
        ...
        otm_distance=otm
    )
    print(f"OTM {otm}: P&L ₹{results['performance']['total_pnl']:.2f}")
```

### Workflow 3: Walk-Forward Analysis

```python
# Test on rolling windows
for year in range(2020, 2025):
    start = datetime(year, 1, 1)
    end = datetime(year, 12, 31)
    
    results, _ = service.run_backtest(
        start_date=start,
        end_date=end,
        ...
    )
    
    print(f"{year}: {results['performance']['win_rate']:.1f}% win rate")
```

---

## Integration with Live Trading

### Validation Flow

```
1. Backtest Strategy
   ↓
2. Analyze Results
   ↓
3. Optimize Parameters
   ↓
4. Out-of-Sample Test
   ↓
5. Paper Trade
   ↓
6. Live Trade (Small Size)
   ↓
7. Scale Up
```

### Key Differences

| Aspect | Backtest | Live |
|--------|----------|------|
| Pricing | Simplified | Real market |
| Execution | Instant | Slippage/delays |
| Costs | Ignored | Brokerage/taxes |
| Liquidity | Unlimited | Market dependent |
| Psychology | None | Significant |

---

## Files Created

```
src/backtesting/
├── options_pricing.py              # Simplified pricing model
├── options_spread_simulator.py     # Spread simulation
├── options_backtest_engine.py      # Main engine
└── options_backtest_service.py     # High-level service

run_options_backtest.py             # Example script
data/historical/NIFTY_2024_sample.csv  # Sample data
```

---

## Next Steps

1. **Gather More Data** - Obtain full year of NIFTY data
2. **Run Full Backtest** - Test on complete dataset
3. **Analyze Results** - Review metrics and trades
4. **Optimize Parameters** - Find best configuration
5. **Validate** - Test on out-of-sample data
6. **Paper Trade** - Test with live data (no execution)
7. **Go Live** - Start with small position sizes

---

## Safety Notes

⚠️ **Important Reminders:**

- Backtests show **historical** performance only
- Past results **do not guarantee** future performance
- Always validate on **out-of-sample** data
- Use **realistic** assumptions for costs and slippage
- Start with **paper trading** before live
- Never risk more than you can **afford to lose**
- Options trading involves **significant risk**

---

**Status**: Production Ready ✅

The options backtesting layer is complete and ready for strategy validation. It provides a solid foundation for testing options spread strategies before live deployment.

---

## Made with Bob