# Data Preparation Guide: Real 15-Minute NIFTY Candles

## Overview

The backtesting system **requires real historical NIFTY data with exactly 15-minute candles** for production validation.

Synthetic, daily, or incorrectly formatted data will be **rejected automatically** by the data validator.

---

## Requirements

### Strict Requirements

- **Timeframe**: Exactly 15-minute candles
- **Data Source**: Real historical market data (not synthetic)
- **Format**: CSV with proper OHLCV columns
- **Consistency**: At least 80% of candles must have 15-minute intervals

### CSV Format

Required columns:
```
timestamp,open,high,low,close,volume
```

Example:
```csv
timestamp,open,high,low,close,volume
2024-01-02 09:15:00,21500.50,21520.75,21495.25,21510.00,1250000
2024-01-02 09:30:00,21510.00,21535.50,21505.00,21530.25,1180000
2024-01-02 09:45:00,21530.25,21545.00,21525.50,21540.75,1320000
```

### Timestamp Format

Supported formats:
- `YYYY-MM-DD HH:MM:SS` (preferred)
- `DD-MM-YYYY HH:MM:SS`

---

## Method 1: Download from Dhan API (Recommended)

### Step 1: Create Download Script

Create `download_nifty_data.py`:

```python
"""
Download real 15-minute NIFTY historical data from Dhan API.
"""
import os
import csv
from datetime import datetime, timedelta
from dhanhq import dhanhq

# Load credentials
client_id = os.getenv("DHAN_CLIENT_ID")
access_token = os.getenv("DHAN_ACCESS_TOKEN")

# Initialize Dhan client
dhan = dhanhq(client_id, access_token)

# NIFTY 50 security ID
NIFTY_SECURITY_ID = "13"  # NSE_EQ|NIFTY 50

# Date range (last 6 months)
end_date = datetime.now()
start_date = end_date - timedelta(days=180)

print(f"Downloading NIFTY 15-minute data from {start_date.date()} to {end_date.date()}")

# Fetch historical data
# Note: Dhan API parameters may vary - check documentation
response = dhan.historical_data(
    security_id=NIFTY_SECURITY_ID,
    exchange_segment="NSE_EQ",
    instrument_type="INDEX",
    from_date=start_date.strftime("%Y-%m-%d"),
    to_date=end_date.strftime("%Y-%m-%d"),
    interval="15"  # 15-minute candles
)

# Save to CSV
output_file = "data/nifty_15min.csv"
os.makedirs("data", exist_ok=True)

with open(output_file, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    
    for candle in response['data']:
        writer.writerow([
            candle['timestamp'],
            candle['open'],
            candle['high'],
            candle['low'],
            candle['close'],
            candle['volume']
        ])

print(f"✓ Downloaded {len(response['data'])} candles to {output_file}")
print(f"✓ Data ready for backtesting")
```

### Step 2: Run Download

```bash
python3 download_nifty_data.py
```

### Step 3: Verify Data

The system will automatically validate:
- Timeframe is exactly 15 minutes
- Data is real (not synthetic)
- OHLC relationships are valid
- Timestamps are in sequence

---

## Method 2: Use Third-Party Data Provider

### Supported Providers

1. **NSE Official Data**
   - Download from NSE website
   - Convert to required CSV format
   - Ensure 15-minute intervals

2. **TrueData / Upstox / Zerodha**
   - Export historical data
   - Select 15-minute timeframe
   - Convert to CSV format

3. **Yahoo Finance / Google Finance**
   - Limited to daily data (not suitable)
   - ❌ Will be rejected by validator

---

## Data Validation

### Automatic Validation

When you load data, the system automatically:

1. **Detects Timeframe**
   - Analyzes intervals between candles
   - Calculates most common interval
   - Checks consistency (80% threshold)

2. **Classifies Data Source**
   - Checks filename for synthetic keywords
   - Analyzes volume patterns
   - Detects unrealistic price movements
   - Validates OHLC relationships

3. **Enforces Requirements**
   - Rejects non-15-minute data
   - Rejects synthetic data
   - Provides clear error messages

### Validation Errors

If validation fails, you'll see:

```
Data validation failed: Timeframe must be exactly 15 minutes (detected: 1 day)

REQUIREMENT: Only 15-minute NIFTY candles are supported for production backtesting.
Please provide real historical data with exactly 15-minute intervals.

Validation details:
  Timeframe detected: 1 day
  Data source: SYNTHETIC
  Is synthetic: True

See DATA_PREPARATION_GUIDE.md for instructions on obtaining real data.
```

---

## Testing Your Data

### Quick Test Script

Create `test_data_validation.py`:

```python
"""
Test data validation before running full backtest.
"""
import os
from datetime import datetime
from src.backtesting.data_loader import DataLoader
from src.backtesting.data_types import DataLoadConfig, TimeFrame
from src.utils.logger import StructuredLogger

# Initialize logger
logger = StructuredLogger("test_validation")

# Create data loader
loader = DataLoader(logger)

# Configure data load
config = DataLoadConfig(
    security_id="NIFTY",
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 6, 30),
    timeframe=TimeFrame.MINUTE_15,
    source_file="data/nifty_15min.csv",
    source_format="csv",
    validate_ohlc=True,
    validate_sequence=True,
    remove_invalid=True
)

try:
    # Load and validate data
    dataset = loader.load_data(config)
    
    print("✓ Data validation PASSED")
    print(f"✓ Loaded {len(dataset.candles)} candles")
    print(f"✓ Timeframe: {dataset.validation_metadata.get('timeframe')}")
    print(f"✓ Data source: {dataset.validation_metadata.get('data_source')}")
    print(f"✓ Is synthetic: {dataset.validation_metadata.get('is_synthetic')}")
    
except ValueError as e:
    print("✗ Data validation FAILED")
    print(str(e))
```

Run test:
```bash
python3 test_data_validation.py
```

---

## Common Issues

### Issue 1: Wrong Timeframe

**Error**: `Timeframe must be exactly 15 minutes (detected: 1 day)`

**Solution**: 
- Download 15-minute data, not daily data
- Check your data provider settings
- Verify CSV has 15-minute intervals

### Issue 2: Synthetic Data Detected

**Error**: `Data appears to be synthetic or test data`

**Solution**:
- Use real market data from broker API
- Avoid placeholder/sample datasets
- Don't use generated test data

### Issue 3: Inconsistent Intervals

**Error**: `Timeframe consistency too low (65% < 80% required)`

**Solution**:
- Check for missing candles
- Verify market hours (9:15 AM - 3:30 PM IST)
- Account for market holidays
- Gaps during lunch break are acceptable

### Issue 4: Invalid OHLC

**Error**: `Invalid candles detected`

**Solution**:
- Verify high >= low
- Verify high >= max(open, close)
- Verify low <= min(open, close)
- Check for negative prices

---

## Best Practices

### 1. Data Storage

```
project/
├── data/
│   ├── nifty_15min.csv          # Main dataset
│   ├── nifty_15min_2024.csv     # Yearly splits
│   └── nifty_15min_backup.csv   # Backup
```

### 2. Data Updates

- Update data weekly or monthly
- Keep at least 6 months of history
- Maintain backups of validated datasets

### 3. Version Control

- Don't commit large CSV files to git
- Use `.gitignore` for data directory
- Document data source and date range

### 4. Quality Checks

Before running backtests:
- ✓ Verify timeframe is 15 minutes
- ✓ Check data is real (not synthetic)
- ✓ Validate date range covers test period
- ✓ Confirm no large gaps in data

---

## Example: Complete Workflow

### 1. Download Data

```bash
python3 download_nifty_data.py
```

### 2. Validate Data

```bash
python3 test_data_validation.py
```

### 3. Run Backtest

```bash
python3 run_options_backtest.py \
    --data-file data/nifty_15min.csv \
    --start-date 2024-01-01 \
    --end-date 2024-06-30
```

### 4. Review Results

Check output:
- `reports/backtest_results.json` - Full results
- `reports/trades.csv` - Trade history
- `reports/quantstats_report.html` - Performance analysis

Verify in results:
```json
{
  "backtest_info": {
    "timeframe": "15-minute",
    "data_source": "REAL",
    "is_synthetic": false
  }
}
```

---

## Support

### Data Issues

If you encounter data validation errors:

1. Check this guide for solutions
2. Verify your data source
3. Test with small date range first
4. Review validation error details

### API Issues

For Dhan API problems:
- Check credentials in `.env`
- Verify API rate limits
- Confirm security ID is correct
- Review Dhan API documentation

---

## Summary

**Required for Production Backtesting:**
- ✓ Real 15-minute NIFTY candles
- ✓ Proper CSV format
- ✓ Valid OHLC relationships
- ✓ Consistent timeframe (80%+)

**Not Acceptable:**
- ✗ Synthetic/generated data
- ✗ Daily candles
- ✗ Other timeframes
- ✗ Placeholder datasets

The system enforces these requirements automatically to ensure backtest results are meaningful and production-ready.