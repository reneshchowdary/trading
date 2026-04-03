# Backtesting Layer Documentation

## Overview

The Backtesting Layer provides a complete offline testing framework for evaluating trading strategies using historical market data. It enables strategy development, validation, and performance analysis without requiring live market access or real capital.

**Key Principle**: Reproducible, offline strategy evaluation with comprehensive performance metrics.

---

## Architecture

### Components

```
Historical Data → Data Loader → Backtest Engine → Trade Simulator → Performance Metrics
                       ↓              ↓                  ↓                  ↓
                  Validation    Strategy Replay    Simulated Trades    Results & Reports
```

### Core Modules

1. **`data_types.py`** - Historical data structures and types
2. **`data_loader.py`** - Load and validate historical data
3. **`trade_simulator.py`** - Simulate order execution
4. **`metrics.py`** - Calculate performance metrics
5. **`backtest_engine.py`** - Orchestrate strategy replay
6. **`backtest_service.py`** - High-level backtest interface

---

## Quick Start

### Basic Backtest

```python
from datetime import datetime
from src.utils.logger import StructuredLogger
from src.strategy.simple_momentum_strategy import SimpleMomentumStrategy
from src.strategy.base_strategy import StrategyConfig
from src.backtesting.backtest_service import BacktestService
from src.backtesting.metrics import MetricsCalculator

# Initialize
logger = StructuredLogger("Backtest", "logs/backtest.log")
backtest_service = BacktestService(logger)

# Configure strategy
config = StrategyConfig()
config.set("entry_threshold", 1.0)
config.set("exit_threshold", 2.0)
config.set("target_percent", 3.0)

strategy = SimpleMomentumStrategy(
    security_ids=["HDFCBANK"],
    config=config,
    logger=logger
)

# Run backtest
metrics, engine = backtest_service.run_backtest(
    strategy=strategy,
    security_id="HDFCBANK",
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 12, 31),
    data_file="data/historical/HDFCBANK_2024.csv",
    initial_capital=100000.0
)

# Print results
MetricsCalculator.print_metrics(metrics)
```

### Using the Script

```bash
# Run example backtest
./run_backtest.py
```

---

## Historical Data Format

### CSV Format

Required columns:
```csv
timestamp,open,high,low,close,volume
2024-01-01,1500.00,1520.00,1495.00,1510.00,1000000
2024-01-02,1510.00,1530.00,1505.00,1525.00,1100000
```

Optional columns:
- `oi` - Open interest (for derivatives)
- `trades` - Number of trades

### Supported Formats

- **CSV** - Comma-separated values
- **JSON** - Array of candle objects

### Data Requirements

- **Chronological order** - Data must be time-ordered
- **No gaps** - Missing data points are logged
- **Valid OHLC** - High ≥ max(Open, Close), Low ≤ min(Open, Close)
- **Positive prices** - All prices must be > 0
- **Non-negative volume** - Volume ≥ 0

---

## Data Loading

### DataLoadConfig

```python
from datetime import datetime
from src.backtesting.data_types import DataLoadConfig, TimeFrame

config = DataLoadConfig(
    security_id="HDFCBANK",
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 12, 31),
    timeframe=TimeFrame.DAY,
    source_file="data/historical/HDFCBANK_2024.csv",
    source_format="csv",
    validate_ohlc=True,        # Validate OHLC consistency
    validate_sequence=True,     # Check chronological order
    remove_invalid=True,        # Remove invalid candles
    fill_missing=False          # Don't fill gaps
)
```

### Data Quality Metrics

After loading, check data quality:

```python
from src.backtesting.data_loader import DataLoader

loader = DataLoader(logger)
dataset = loader.load_data(config)

print(f"Total candles: {dataset.quality.total_candles}")
print(f"Valid candles: {dataset.quality.valid_candles}")
print(f"Validity rate: {dataset.quality.validity_rate:.2f}%")
print(f"Invalid candles: {dataset.quality.invalid_candles}")
print(f"Out of sequence: {dataset.quality.out_of_sequence}")
```

---

## Trade Simulation

### How It Works

1. **Signal Processing** - Strategy generates signals
2. **Order Simulation** - Signals converted to simulated trades
3. **Position Tracking** - Open positions monitored
4. **P&L Calculation** - Profit/loss computed on exit

### Slippage Simulation

```python
# 0.1% slippage (default)
slippage_percent = 0.1

# Entry: price * (1 + slippage/100)
# Exit:  price * (1 - slippage/100)
```

### Position Sizing

```python
# Fixed position size
position_size = 1  # 1 share per trade

# Or use signal's suggested quantity
signal.suggested_quantity = 10
```

### Capital Management

```python
initial_capital = 100000.0  # ₹1 lakh

# Capital is reduced on entry
# Capital is increased on exit
# Insufficient capital prevents new trades
```

---

## Performance Metrics

### Capital Metrics

- **Initial Capital** - Starting capital
- **Final Capital** - Ending capital
- **Total P&L** - Total profit/loss (₹)
- **Total P&L %** - Return on initial capital

### Trade Metrics

- **Total Trades** - Number of completed trades
- **Winning Trades** - Profitable trades
- **Losing Trades** - Unprofitable trades
- **Win Rate** - Percentage of winning trades

### P&L Metrics

- **Average Win** - Average profit per winning trade
- **Average Loss** - Average loss per losing trade
- **Largest Win** - Best single trade
- **Largest Loss** - Worst single trade
- **Profit Factor** - Gross profit / Gross loss

### Risk Metrics

- **Max Drawdown** - Largest peak-to-trough decline (₹)
- **Max Drawdown %** - Largest decline as percentage
- **Sharpe Ratio** - Risk-adjusted return (annualized)

### Duration Metrics

- **Avg Trade Duration** - Average time in trade
- **Total Duration** - Total time in trades

---

## Backtest Engine

### Engine Workflow

1. **Load Data** - Load and validate historical data
2. **Initialize** - Create strategy and simulator
3. **Replay** - Process each candle sequentially
4. **Evaluate** - Run strategy on each candle
5. **Simulate** - Execute signals as trades
6. **Close** - Close remaining positions at end
7. **Calculate** - Compute performance metrics

### Progress Logging

```
2024-01-01 10:00:00 | BacktestEngine | INFO | Starting backtest: 2024-01-01 to 2024-12-31
2024-01-01 10:00:01 | BacktestEngine | INFO | Progress: 100/365 candles processed
2024-01-01 10:00:02 | BacktestEngine | INFO | Progress: 200/365 candles processed
2024-01-01 10:00:03 | BacktestEngine | INFO | Backtest completed in 3.45s: 365 candles, 45 signals, 12 trades
```

---

## Results and Reports

### Saving Results

```python
# Save to JSON
backtest_service.save_results(
    engine=engine,
    metrics=metrics,
    output_file="results/backtest_HDFCBANK_20240101.json"
)
```

### Result Structure

```json
{
  "backtest_info": {
    "strategy": "SimpleMomentum",
    "security": "HDFCBANK",
    "period": {
      "start": "2024-01-01T00:00:00",
      "end": "2024-12-31T23:59:59"
    },
    "initial_capital": 100000.0,
    "completed_at": "2024-01-01T10:00:00"
  },
  "data_quality": {
    "total_candles": 365,
    "valid_candles": 365,
    "validity_rate": "100.00%"
  },
  "signals": {
    "total": 45,
    "by_action": {
      "BUY": 12,
      "EXIT": 12,
      "HOLD": 15,
      "NO_ACTION": 6
    }
  },
  "metrics": { ... },
  "trades": [ ... ]
}
```

---

## Strategy Comparison

### Compare Multiple Strategies

```python
strategies = [
    SimpleMomentumStrategy(...),
    AnotherStrategy(...),
    YetAnotherStrategy(...)
]

results = backtest_service.compare_strategies(
    strategies=strategies,
    security_id="HDFCBANK",
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 12, 31),
    data_file="data/historical/HDFCBANK_2024.csv"
)

# Results contain metrics for each strategy
for strategy_name, result in results.items():
    print(f"{strategy_name}: {result['metrics']['total_pnl_percent']:.2f}%")
```

---

## Best Practices

### 1. Data Quality

- Always validate data before backtesting
- Check for gaps and inconsistencies
- Use clean, reliable data sources
- Document data source and timeframe

### 2. Strategy Design

- Keep strategies simple and focused
- Avoid overfitting to historical data
- Use realistic slippage assumptions
- Test on out-of-sample data

### 3. Performance Analysis

- Don't rely on single metric
- Consider risk-adjusted returns
- Analyze drawdown periods
- Review individual trades

### 4. Validation

- Test on multiple securities
- Test on different time periods
- Compare with buy-and-hold
- Validate assumptions

### 5. Limitations

- Past performance ≠ future results
- Backtests can't predict market changes
- Slippage and costs are estimates
- Market conditions change

---

## Example Workflows

### Workflow 1: Single Strategy Test

```python
# 1. Prepare data
# 2. Configure strategy
# 3. Run backtest
# 4. Analyze metrics
# 5. Review trades
# 6. Iterate on strategy
```

### Workflow 2: Parameter Optimization

```python
# Test different parameter combinations
for entry_threshold in [0.5, 1.0, 1.5, 2.0]:
    for exit_threshold in [1.0, 2.0, 3.0]:
        config = StrategyConfig()
        config.set("entry_threshold", entry_threshold)
        config.set("exit_threshold", exit_threshold)
        
        strategy = SimpleMomentumStrategy(...)
        metrics, _ = backtest_service.run_backtest(...)
        
        # Track best parameters
```

### Workflow 3: Walk-Forward Analysis

```python
# Test on rolling windows
for year in range(2020, 2025):
    start = datetime(year, 1, 1)
    end = datetime(year, 12, 31)
    
    metrics, _ = backtest_service.run_backtest(
        start_date=start,
        end_date=end,
        ...
    )
    
    # Analyze year-by-year performance
```

---

## Troubleshooting

### No Trades Generated

**Possible causes:**
- Strategy conditions too strict
- Insufficient capital
- Data quality issues
- Strategy logic errors

**Solutions:**
- Review strategy parameters
- Check signal generation logs
- Validate historical data
- Add debug logging

### Poor Performance

**Possible causes:**
- Overfitted to training data
- Unrealistic assumptions
- High slippage/costs
- Market regime change

**Solutions:**
- Test on different periods
- Adjust slippage assumptions
- Simplify strategy logic
- Validate on out-of-sample data

### Data Loading Errors

**Possible causes:**
- Incorrect file format
- Missing columns
- Invalid timestamps
- Corrupted data

**Solutions:**
- Check CSV format
- Validate column names
- Review timestamp format
- Clean data file

---

## File Structure

```
src/backtesting/
├── __init__.py
├── data_types.py           # Data structures
├── data_loader.py          # Data loading
├── trade_simulator.py      # Trade simulation
├── metrics.py              # Performance metrics
├── backtest_engine.py      # Strategy replay
└── backtest_service.py     # High-level interface

data/historical/
└── sample_data.csv         # Example data

results/
└── backtest_*.json         # Backtest results

logs/
└── backtest.log            # Backtest logs
```

---

## Logging

All backtest operations are logged:

```
2024-01-01 10:00:00 | BacktestService | INFO | Starting backtest: SimpleMomentum on HDFCBANK
2024-01-01 10:00:00 | DataLoader | INFO | Loading historical data from data/historical/HDFCBANK_2024.csv
2024-01-01 10:00:00 | DataLoader | INFO | Loaded 365 raw candles
2024-01-01 10:00:00 | DataLoader | INFO | Data quality: 365/365 valid (100.00%)
2024-01-01 10:00:00 | BacktestEngine | INFO | Backtest engine initialized: SimpleMomentum on HDFCBANK with 365 candles
2024-01-01 10:00:00 | TradeSimulator | INFO | Trade simulator initialized with capital: ₹100,000.00
2024-01-01 10:00:00 | BacktestEngine | INFO | Starting backtest: 2024-01-01 to 2024-12-31
2024-01-01 10:00:01 | TradeSimulator | INFO | BUY executed: HDFCBANK @ ₹1,510.00 x 1 (reason: MOMENTUM_SHIFT)
2024-01-01 10:00:02 | TradeSimulator | INFO | EXIT executed: HDFCBANK @ ₹1,555.00 x 1 | P&L: ₹45.00 (2.98%) (reason: TARGET_REACHED)
2024-01-01 10:00:03 | BacktestEngine | INFO | Backtest completed in 3.45s: 365 candles, 45 signals, 12 trades
2024-01-01 10:00:03 | BacktestService | INFO | Backtest complete: 12 trades, ₹5,400.00 P&L (5.40%)
```

---

## Next Steps

1. **Prepare Historical Data** - Obtain clean OHLCV data
2. **Create Strategy** - Implement or use existing strategy
3. **Run Backtest** - Test strategy on historical data
4. **Analyze Results** - Review metrics and trades
5. **Iterate** - Refine strategy based on results
6. **Validate** - Test on out-of-sample data
7. **Paper Trade** - Test with live data (no execution)
8. **Live Trade** - Deploy with real capital

---

## Safety Notes

⚠️ **Important**:
- Backtests show historical performance only
- Past results don't guarantee future performance
- Always validate on out-of-sample data
- Use realistic slippage and cost assumptions
- Start with paper trading before live trading
- Never risk more than you can afford to lose

---

**Status**: Production Ready ✅

The backtesting layer is complete and ready for strategy development and validation. It provides a solid foundation for offline strategy testing before live deployment.