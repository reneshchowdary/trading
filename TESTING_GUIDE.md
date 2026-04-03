# Testing Guide - Trading System Validation

This guide provides exact commands to validate the trading system before paper trading.

## Test Categories

### 1. Offline Unit Tests (No Broker Required)

These tests run without broker credentials or API access.

#### Strategy Tests
```bash
# Test DEMA/EMA strategy logic
python test_dema_strategy.py

# Test technical indicators
python test_indicators.py
```

#### Options Layer Tests
```bash
# Test options spread construction and pricing
python test_options_layer.py
```

**Expected Output:** All tests should pass with "✅" indicators

---

### 2. Backtest Validation Tests (Offline, Requires Data)

These tests validate backtesting correctness using historical data.

#### Time Consistency Test
```bash
# Test that historical backtests use correct timestamps
python test_time_consistency.py
```

**Expected Output:**
```
✅ Expiry selection test passed: 2024-01-15 → 2024-01-18
✅ Days to expiry test passed: 3 days
✅ All time consistency tests passed!
```

#### Data Validation Test
```bash
# Test that synthetic data is correctly rejected
python -c "
from src.backtesting.data_loader import DataLoader
from src.backtesting.data_types import DataLoadConfig, TimeFrame
from src.utils.logger import StructuredLogger
from datetime import datetime

logger = StructuredLogger('Test', 'logs/test.log')
loader = DataLoader(logger)

config = DataLoadConfig(
    security_id='NIFTY 50',
    start_date=datetime(2024, 1, 1),
    end_date=datetime(2024, 3, 31),
    timeframe=TimeFrame.MINUTE_15,
    source_file='data/historical/NIFTY_synthetic_300days.csv'
)

try:
    dataset = loader.load_data(config)
    print('❌ FAIL: Synthetic data was not rejected')
except ValueError as e:
    if 'synthetic' in str(e).lower():
        print('✅ PASS: Synthetic data correctly rejected')
    else:
        print(f'❌ FAIL: Wrong error: {e}')
"
```

**Expected Output:**
```
✅ PASS: Synthetic data correctly rejected
```

#### Full Backtest Test (With Real Data)
```bash
# Run backtest with real 15-minute data
# NOTE: Requires real NIFTY 15-minute data file
python run_backtest.py
```

**Expected Output:**
- Data validation passes
- Backtest completes without errors
- Performance metrics calculated
- Results saved to reports/

---

### 3. Integration Tests (Require Broker Credentials)

⚠️ **WARNING:** These tests connect to the live broker API and may incur costs.

#### Broker Connectivity Test
```bash
# Test broker connection and health monitoring
python test_service.py
```

**Expected Output:**
```
✅ Broker connection successful
✅ Health check passed
```

#### Order Execution Test (Dry Run)
```bash
# Test order validation without actual execution
python test_execution.py
```

**Expected Output:**
```
✅ Order validation passed
✅ Position tracking working
```

#### Live Execution Validation (Market Hours Only)
```bash
# Validate live execution capabilities
# ONLY RUN DURING MARKET HOURS
python validate_live_execution.py
```

**Expected Output:**
```
✅ Market hours check passed
✅ Order placement validated
✅ Position monitoring working
```

---

## Complete Validation Sequence

Run these commands in order to fully validate the system:

### Step 1: Offline Validation (No Broker Required)
```bash
echo "=== Running Offline Tests ==="
python test_indicators.py && \
python test_dema_strategy.py && \
python test_options_layer.py && \
echo "✅ All offline tests passed"
```

### Step 2: Time Consistency Validation
```bash
echo "=== Testing Time Consistency ==="
python test_time_consistency.py
```

### Step 3: Data Validation
```bash
echo "=== Testing Data Validation ==="
python -c "
from src.backtesting.data_validator import DataValidator
from src.utils.logger import StructuredLogger
import pandas as pd

logger = StructuredLogger('Test', 'logs/test.log')
validator = DataValidator(logger)

# Test with synthetic data (should fail)
df = pd.read_csv('data/historical/NIFTY_synthetic_300days.csv')
is_valid, error, metadata = validator.validate_dataset(df, 'data/historical/NIFTY_synthetic_300days.csv')

if not is_valid and 'synthetic' in error.lower():
    print('✅ Data validation working correctly')
else:
    print('❌ Data validation not working')
"
```

### Step 4: Backtest Validation (Requires Real Data)
```bash
echo "=== Running Backtest Validation ==="
# Only run if you have real 15-minute NIFTY data
# python run_backtest.py
echo "⚠️  Skipped: Requires real 15-minute NIFTY data"
echo "   See DATA_PREPARATION_GUIDE.md for data acquisition"
```

### Step 5: Broker Integration (Requires Credentials)
```bash
echo "=== Testing Broker Integration ==="
# Only run if you have broker credentials configured
# python test_service.py
echo "⚠️  Skipped: Requires broker credentials in .env"
```

---

## Test Results Interpretation

### ✅ All Tests Pass
System is ready for:
- Strategy development
- Backtesting with real data
- Paper trading (if broker tests pass)

### ⚠️ Some Tests Fail
- **Offline tests fail:** Fix strategy/indicator logic before proceeding
- **Time consistency fails:** Apply fixes from CRITICAL_FIXES_IMPLEMENTATION.md
- **Data validation fails:** Check data format and timeframe
- **Broker tests fail:** Verify credentials and API access

### ❌ Critical Failures
If these fail, DO NOT proceed to paper trading:
- Time consistency test fails
- Data validation accepts synthetic data
- Broker connectivity fails repeatedly

---

## Pre-Paper Trading Checklist

Before enabling paper trading, verify:

- [ ] All offline unit tests pass
- [ ] Time consistency test passes
- [ ] Data validation correctly rejects synthetic data
- [ ] Backtest runs successfully with real 15-minute data
- [ ] Broker connectivity stable for 1+ hour
- [ ] Order validation working
- [ ] Position tracking accurate
- [ ] Safety controls tested (kill switch, limits)
- [ ] Logging captures all events
- [ ] Error handling tested

---

## Continuous Validation

Run these tests regularly:

**Daily:**
```bash
# Quick validation
python test_indicators.py && python test_dema_strategy.py
```

**Weekly:**
```bash
# Full offline validation
python test_indicators.py && \
python test_dema_strategy.py && \
python test_options_layer.py && \
python test_time_consistency.py
```

**Before Each Deployment:**
```bash
# Complete validation suite
./run_all_tests.sh  # Create this script with all test commands
```

---

## Troubleshooting

### Test Fails: "Module not found"
```bash
# Ensure you're in the project root directory
cd /path/to/Trading
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

### Test Fails: "No broker credentials"
```bash
# Check .env file exists and has credentials
cat .env | grep DHAN_CLIENT_ID
cat .env | grep DHAN_ACCESS_TOKEN
```

### Test Fails: "Data file not found"
```bash
# Check data files exist
ls -la data/historical/
# See DATA_PREPARATION_GUIDE.md for data acquisition
```

### Test Fails: "Validation rejected data"
This is EXPECTED for synthetic data. The system correctly rejects:
- Files with "synthetic", "sample", "test" in filename
- Data with suspicious patterns
- Non-15-minute timeframes

To fix: Obtain real 15-minute NIFTY data (see DATA_PREPARATION_GUIDE.md)

---

## Test File Organization

```
Trading/
├── test_indicators.py          # Unit: Technical indicators
├── test_dema_strategy.py       # Unit: Strategy logic
├── test_options_layer.py       # Unit: Options construction
├── test_time_consistency.py    # Validation: Time handling
├── test_service.py             # Integration: Broker connectivity
├── test_execution.py           # Integration: Order execution
├── validate_live_execution.py  # Integration: Live validation
├── run_backtest.py            # Validation: Full backtest
└── run_options_backtest.py    # Validation: Options backtest
```

**Naming Convention:**
- `test_*.py` - Unit or integration tests
- `validate_*.py` - System validation tests
- `run_*.py` - Execution scripts (backtest, live trading)
- `check_*.py` - Utility scripts (check orders, positions, etc.)

---

## Next Steps After Validation

1. **All tests pass:** Proceed to paper trading setup
2. **Some tests fail:** Fix issues and re-validate
3. **Need real data:** Follow DATA_PREPARATION_GUIDE.md
4. **Ready for paper trading:** See LIVE_TRADING_READINESS.md

---

**Last Updated:** 2026-04-01  
**Status:** Ready for use after applying critical fixes