# Critical Fixes Implementation Guide

This document contains all the code changes needed to fix the time consistency issues identified in the audit.

## Status of Fixes

### ✅ COMPLETED
1. `src/options/expiry_selection.py` - Fixed all datetime.now() calls to require current_date parameter
2. `src/backtesting/options_spread_simulator.py` - Fixed expiry check to use simulation time

### 🔄 REMAINING CRITICAL FIXES

## Fix 3: src/options/spread_constructor.py

**Lines to fix:** 263, 357

### Current Code (WRONG):
```python
# Line 263
entry_time=datetime.now()

# Line 357  
entry_time=datetime.now()
```

### Fixed Code:
```python
# Both locations should accept entry_time parameter from caller
# The caller (options trade service) should pass signal.timestamp or candle.timestamp

def construct_bull_put_spread(
    self,
    spot_price: float,
    entry_time: datetime,  # ADD THIS PARAMETER
    otm_distance: int = 50,
    hedge_distance: int = 100
) -> OptionsSpread:
    # ... existing code ...
    return OptionsSpread(
        # ... existing fields ...
        entry_time=entry_time  # USE PARAMETER, NOT datetime.now()
    )

def construct_bear_call_spread(
    self,
    spot_price: float,
    entry_time: datetime,  # ADD THIS PARAMETER
    otm_distance: int = 50,
    hedge_distance: int = 100
) -> OptionsSpread:
    # ... existing code ...
    return OptionsSpread(
        # ... existing fields ...
        entry_time=entry_time  # USE PARAMETER, NOT datetime.now()
    )
```

## Fix 4: src/options/position_state.py

**Lines to fix:** 96, 149, 158

### Current Code (WRONG):
```python
# Line 96
time_since_last = (datetime.now() - self._last_entry_time).total_seconds()

# Line 149
entry_time=datetime.now(),

# Line 158
self._last_entry_time = datetime.now()
```

### Fixed Code:
```python
def can_enter_position(
    self,
    direction: SpreadDirection,
    current_time: datetime,  # ADD THIS PARAMETER
    cooldown_seconds: int = 300
) -> Tuple[bool, str]:
    # ... existing code ...
    if self._last_entry_time and self._last_entry_direction == direction:
        time_since_last = (current_time - self._last_entry_time).total_seconds()  # FIX
        # ... rest of logic ...

def enter_position(
    self,
    spread: OptionsSpread,
    entry_credit: float,
    entry_time: datetime  # ADD THIS PARAMETER
) -> SpreadPosition:
    position = SpreadPosition(
        spread=spread,
        entry_time=entry_time,  # USE PARAMETER
        entry_credit=entry_credit,
        # ... rest of fields ...
    )
    self._active_position = position
    self._last_entry_time = entry_time  # USE PARAMETER
    self._last_entry_direction = spread.direction
    return position
```

## Fix 5: src/options/options_types.py

**Line to fix:** 197

### Current Code (WRONG):
```python
# Line 197
self.exit_time = datetime.now()
```

### Fixed Code:
```python
def close_position(self, exit_time: datetime, reason: str):  # ADD exit_time PARAMETER
    """Close the position."""
    self.is_active = False
    self.exit_time = exit_time  # USE PARAMETER
    self.exit_reason = reason
```

## Fix 6: Update Callers to Pass Timestamps

### src/options/trade_service.py

The trade service needs to accept and pass through timestamps:

```python
def process_signal(
    self,
    signal: Signal,
    spot_price: float
) -> Optional[dict]:
    # ... existing code ...
    
    # When constructing spread, pass signal timestamp:
    spread = self.spread_constructor.construct_bull_put_spread(
        spot_price=spot_price,
        entry_time=signal.timestamp,  # PASS TIMESTAMP
        otm_distance=self.otm_distance,
        hedge_distance=self.hedge_distance
    )
    
    # When checking position state, pass signal timestamp:
    can_enter, reason = self.position_state.can_enter_position(
        direction=spread.direction,
        current_time=signal.timestamp,  # PASS TIMESTAMP
        cooldown_seconds=self.cooldown_seconds
    )
    
    # When entering position, pass signal timestamp:
    position = self.position_state.enter_position(
        spread=spread,
        entry_credit=estimated_credit,
        entry_time=signal.timestamp  # PASS TIMESTAMP
    )
```

### src/backtesting/options_backtest_engine.py

Already passes candle.timestamp correctly - no changes needed.

## Fix 7: Update run_options_backtest.py Example

**Line to fix:** 81

### Current Code (WRONG):
```python
timeframe=TimeFrame.DAY,  # Uses daily data
```

### Fixed Code:
```python
timeframe=TimeFrame.MINUTE_15,  # Use 15-minute data as required
```

Also update the data file reference and add validation note:
```python
# Line 57
data_file = "data/historical/NIFTY_15min_real.csv"  # Must be real 15-minute data

# Add validation message
print("\n⚠️  IMPORTANT: This backtest requires REAL 15-minute NIFTY data.")
print("Synthetic or daily data will be rejected by the validator.")
print("See DATA_PREPARATION_GUIDE.md for data acquisition instructions.\n")
```

## Verification Steps

After applying all fixes:

1. **Test expiry selection with historical dates:**
```python
from datetime import datetime
from src.options.expiry_selection import ExpirySelector

selector = ExpirySelector()
historical_date = datetime(2024, 1, 15, 10, 0, 0)  # Jan 15, 2024
expiry = selector.get_next_weekly_expiry(historical_date)
print(f"For {historical_date.date()}, next expiry: {expiry.date()}")
# Should return Jan 18, 2024 (Thursday), NOT a 2026 date
```

2. **Run backtest with synthetic data (should fail validation):**
```bash
python run_options_backtest.py
# Should see: "Dataset appears to be synthetic or placeholder data"
```

3. **Verify no datetime.now() in simulation path:**
```bash
grep -r "datetime.now()" src/backtesting/ src/options/
# Should only show benign uses (performance timing, metadata)
```

## Summary of Changes

| File | Lines Changed | Type | Status |
|------|---------------|------|--------|
| src/options/expiry_selection.py | 52-53, 94-95, 120, 148 | Parameter addition | ✅ DONE |
| src/backtesting/options_spread_simulator.py | 102, 178, 211-212 | State tracking | ✅ DONE |
| src/options/spread_constructor.py | 263, 357 | Parameter addition | 🔄 TODO |
| src/options/position_state.py | 96, 149, 158 | Parameter addition | 🔄 TODO |
| src/options/options_types.py | 197 | Parameter addition | 🔄 TODO |
| src/options/trade_service.py | Multiple | Pass timestamps | 🔄 TODO |
| run_options_backtest.py | 57, 81 | Config update | 🔄 TODO |

## Testing After Fixes

Create a test script `test_time_consistency.py`:

```python
#!/usr/bin/env python3
"""Test that backtesting uses historical time consistently."""
from datetime import datetime
from src.options.expiry_selection import ExpirySelector
from src.utils.logger import StructuredLogger

def test_expiry_selection_historical():
    """Test expiry selection with historical dates."""
    logger = StructuredLogger("Test", "logs/test.log")
    selector = ExpirySelector(logger)
    
    # Test with 2024 date
    historical_date = datetime(2024, 1, 15, 10, 0, 0)
    expiry = selector.get_next_weekly_expiry(historical_date)
    
    # Expiry should be in 2024, not 2026
    assert expiry.year == 2024, f"Expected 2024 expiry, got {expiry.year}"
    assert expiry.month == 1, f"Expected January expiry, got month {expiry.month}"
    assert expiry.day == 18, f"Expected Jan 18 (Thursday), got day {expiry.day}"
    
    print(f"✅ Expiry selection test passed: {historical_date.date()} → {expiry.date()}")
    
    # Test days to expiry
    days = selector.get_days_to_expiry(expiry, historical_date)
    assert days == 3, f"Expected 3 days, got {days}"
    print(f"✅ Days to expiry test passed: {days} days")

if __name__ == "__main__":
    test_expiry_selection_historical()
    print("\n✅ All time consistency tests passed!")
```

Run with:
```bash
python test_time_consistency.py
```

## Impact Assessment

**Before Fixes:**
- Historical backtests use 2026 expiry dates for 2024 trades
- Days-to-expiry calculations are wrong by ~2 years
- Options pricing uses incorrect time-to-expiry
- Backtest results are completely invalid

**After Fixes:**
- Historical backtests use correct historical expiry dates
- Days-to-expiry calculated from candle timestamp
- Options pricing uses correct time-to-expiry
- Backtest results are historically accurate

**Estimated Time to Complete Remaining Fixes:** 2-3 hours
**Risk Level:** Medium (requires careful parameter threading)
**Testing Required:** High (must verify with historical data)