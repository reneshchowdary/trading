# Vectorbt Signal Generation

## Overview

This tool generates trading signals in a format ready for vectorbt analysis. It loads historical data, runs a strategy, and outputs raw signals without any trade simulation or performance metrics.

## Purpose

- Generate clean signal data for vectorbt backtesting
- No custom trade simulation (let vectorbt handle it)
- No custom metrics calculation (use vectorbt's analytics)
- Focus on signal generation only

## Output Format

CSV file with columns:
- `timestamp`: Date/time of the signal
- `symbol`: Security identifier
- `close`: Closing price at signal time
- `entry_long`: 1 for BUY signal, 0 otherwise
- `exit_long`: 1 for EXIT signal, 0 otherwise
- `size`: Position size (default: 1)

**Important**: Only actionable signals (BUY/EXIT) are recorded. No HOLD or NO_ACTION rows.

## Usage

### Basic Usage

```bash
python3 generate_signals.py
```

This uses default parameters:
- Data file: `data/historical/sample_data.csv`
- Security: HDFCBANK
- Entry threshold: 0.5%
- Exit threshold: 1.0%
- Target: 2.0%

### Custom Parameters

```bash
python3 generate_signals.py \
  --data-file data/historical/my_data.csv \
  --security-id RELIANCE \
  --entry-threshold 0.8 \
  --exit-threshold 1.5 \
  --target-percent 2.5
```

### Command-Line Options

- `--data-file`: Path to CSV with OHLCV data (default: `data/historical/sample_data.csv`)
- `--security-id`: Security identifier (default: `HDFCBANK`)
- `--entry-threshold`: Entry threshold percentage (default: `0.5`)
- `--exit-threshold`: Exit/stop-loss threshold percentage (default: `1.0`)
- `--target-percent`: Target profit percentage (default: `2.0`)

## Input Data Format

CSV file with columns:
```
timestamp,open,high,low,close,volume
2024-01-02,1500.00,1520.00,1495.00,1510.00,1000000
2024-01-03,1510.00,1530.00,1505.00,1525.00,1100000
```

## Output

Signals are saved to: `research/signals_{SYMBOL}_{TIMESTAMP}.csv`

Example output:
```csv
timestamp,symbol,close,entry_long,exit_long,size
2024-01-02,HDFCBANK,1510.0,1,0,1
2024-01-05,HDFCBANK,1545.0,0,1,1
2024-01-08,HDFCBANK,1555.0,1,0,1
```

## Using with Vectorbt

Once signals are generated, use vectorbt for analysis:

```python
import pandas as pd
import vectorbt as vbt

# Load signals
signals = pd.read_csv('research/signals_HDFCBANK_20260330_212425.csv')
signals['timestamp'] = pd.to_datetime(signals['timestamp'])
signals.set_index('timestamp', inplace=True)

# Run vectorbt portfolio simulation
portfolio = vbt.Portfolio.from_signals(
    close=signals['close'],
    entries=signals['entry_long'].astype(bool),
    exits=signals['exit_long'].astype(bool),
    size=signals['size'],
    init_cash=100000,
    fees=0.001  # 0.1% fees
)

# Analyze results
print(portfolio.stats())
portfolio.plot().show()
```

## Strategy Logic

Currently uses `SimpleMomentumStrategy`:
- Enters when price change exceeds entry threshold
- Exits when target profit is reached OR stop-loss is hit
- Tracks position state internally

## Architecture

### Components Used

1. **DataLoader** (`src/backtesting/data_loader.py`)
   - Loads and validates historical OHLCV data
   - Ensures data quality

2. **SimpleMomentumStrategy** (`src/strategy/simple_momentum_strategy.py`)
   - Generates BUY/EXIT signals based on momentum
   - Configurable thresholds

3. **Signal Generator** (`generate_signals.py`)
   - Orchestrates data loading and strategy execution
   - Converts signals to vectorbt format
   - Filters out HOLD/NO_ACTION signals

### What's NOT Included

- ❌ Trade simulation (use vectorbt)
- ❌ Performance metrics (use vectorbt)
- ❌ Position tracking (use vectorbt)
- ❌ P&L calculation (use vectorbt)

## Logs

Detailed logs are written to: `logs/signals.log`

Includes:
- Data loading progress
- Strategy initialization
- Signal generation events
- Any errors or warnings

## Troubleshooting

### No Signals Generated

If you see "No trading signals generated", it means:
- Strategy conditions were not met in the data
- Entry threshold may be too high for the price movements
- Data range may be too short

**Solution**: Lower the entry threshold or use different data:
```bash
python3 generate_signals.py --entry-threshold 0.3
```

### Data File Not Found

Ensure your CSV file exists and has the correct format:
```
timestamp,open,high,low,close,volume
```

### Import Errors

Make sure you're running from the project root directory where `src/` is accessible.

## Next Steps

1. Generate signals with your preferred parameters
2. Load the CSV into vectorbt
3. Run portfolio simulations
4. Analyze performance metrics
5. Optimize strategy parameters using vectorbt's optimization tools

## Notes

- The script is stateless - each run is independent
- Signals are timestamped for easy identification
- Multiple signal files can coexist in the `research/` directory
- The strategy maintains internal position state but this doesn't affect vectorbt analysis