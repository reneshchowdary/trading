# Trading System Correctness Audit - Findings and Fixes

**Audit Date:** 2026-04-01  
**Auditor:** Bob  
**Scope:** Historical backtesting time consistency, data validation, documentation accuracy, test reproducibility

---

## PRIORITY 1: Time Consistency Issues in Historical Backtesting

### Critical Issues Found

#### Issue 1.1: `datetime.now()` in Expiry Selection (CRITICAL)
**Location:** `src/options/expiry_selection.py` lines 52-53, 94-95  
**Severity:** CRITICAL - Breaks historical correctness  
**Impact:** Historical backtests use current/future expiry dates instead of historically correct dates

**Evidence:**
```python
# Line 52-53
if current_date is None:
    current_date = datetime.now()  # ❌ Uses wall-clock time in backtest

# Line 94
current_date = datetime.now()  # ❌ Always uses current date
days = (expiry_date - current_date).days
```

**Problem:** When replaying historical data from 2024, the expiry selector calculates days-to-expiry from 2026 (current date), not from the candle's 2024 timestamp. This means:
- Historical trades get assigned wrong expiry dates
- Days-to-expiry calculations are completely wrong
- Options pricing uses incorrect time-to-expiry
- Backtest results are meaningless

**Fix Required:** Pass `current_date` parameter from candle timestamp throughout the call chain.

---

#### Issue 1.2: `datetime.now()` in Options Spread Simulator (CRITICAL)
**Location:** `src/backtesting/options_spread_simulator.py` line 211  
**Severity:** CRITICAL - Breaks expiry logic in backtests

**Evidence:**
```python
# Line 211
days_to_expiry = (self.active_trade.spread.short_leg.expiry - datetime.now()).days
```

**Problem:** During historical replay, this calculates days-to-expiry from current wall-clock time instead of the simulation timestamp. This causes:
- Incorrect expiry detection
- Premature or delayed position exits
- Invalid backtest results

**Fix Required:** Use simulation timestamp from candle, not wall-clock time.

---

#### Issue 1.3: `datetime.now()` in Spread Constructor (CRITICAL)
**Location:** `src/options/spread_constructor.py` lines 263, 357  
**Severity:** CRITICAL - Timestamps spreads with current time during historical replay

**Evidence:**
```python
# Line 263, 357
entry_time=datetime.now()  # ❌ Should use signal/candle timestamp
```

**Problem:** Spread entry times are stamped with current wall-clock time instead of historical simulation time.

**Fix Required:** Accept and use timestamp parameter from signal/candle.

---

#### Issue 1.4: `datetime.now()` in Position State (CRITICAL)
**Location:** `src/options/position_state.py` lines 96, 149, 158  
**Severity:** CRITICAL - Position timing uses wall-clock time

**Evidence:**
```python
# Line 96
time_since_last = (datetime.now() - self._last_entry_time).total_seconds()

# Line 149, 158
entry_time=datetime.now()
self._last_entry_time = datetime.now()
```

**Problem:** Position entry timing and cooldown logic use current time instead of simulation time.

**Fix Required:** Pass simulation timestamp through the call chain.

---

#### Issue 1.5: `datetime.now()` in Options Types (CRITICAL)
**Location:** `src/options/options_types.py` line 197  
**Severity:** CRITICAL - Exit timestamps wrong

**Evidence:**
```python
# Line 197
self.exit_time = datetime.now()  # ❌ Should use simulation time
```

**Fix Required:** Accept exit_time parameter.

---

#### Issue 1.6: Benign `datetime.now()` Usage (OK)
**Locations:** 
- `src/backtesting/backtest_engine.py` lines 81, 115 (performance timing only)
- `src/backtesting/options_backtest_engine.py` lines 82, 109, 289 (performance timing and metadata)

**Severity:** LOW - These are for measuring backtest execution time, not simulation time  
**Status:** ACCEPTABLE - These measure real-world execution time, not simulation time

---

### Summary of Time Consistency Issues

| Component | Issue | Severity | Lines Affected |
|-----------|-------|----------|----------------|
| ExpirySelector | Uses datetime.now() for expiry calculation | CRITICAL | 52-53, 94-95 |
| OptionsSpreadSimulator | Uses datetime.now() for expiry check | CRITICAL | 211 |
| SpreadConstructor | Uses datetime.now() for entry_time | CRITICAL | 263, 357 |
| PositionState | Uses datetime.now() for timing | CRITICAL | 96, 149, 158 |
| OptionsTypes | Uses datetime.now() for exit_time | CRITICAL | 197 |

**Total Critical Issues:** 5 components with 10+ instances of datetime.now() breaking historical correctness

---

## PRIORITY 2: Data Validation Issues

### Issue 2.1: Synthetic Data Detection is Good (✅)
**Location:** `src/backtesting/data_validator.py`  
**Status:** IMPLEMENTED CORRECTLY

**Evidence:**
- Lines 186-243: Comprehensive synthetic data detection
- Checks filename for keywords: 'synthetic', 'sample', 'test', 'dummy', 'placeholder', 'generated'
- Validates volume patterns, price movements, OHLC relationships
- Enforces 15-minute timeframe requirement (line 103)

**Verdict:** ✅ Data validation is well-implemented

---

### Issue 2.2: Sample Data Files Are Synthetic (⚠️)
**Location:** `data/historical/` directory  
**Files:**
- `NIFTY_2024_sample.csv` - Contains "sample" keyword
- `NIFTY_synthetic_300days.csv` - Contains "synthetic" keyword
- `sample_data.csv` - Contains "sample" keyword

**Problem:** All provided data files will be rejected by the validator in production mode. This is CORRECT behavior, but means:
- No real 15-minute NIFTY data is available
- Backtests cannot run in production mode
- Users need to obtain real data

**Status:** ⚠️ EXPECTED - System correctly rejects synthetic data, but no real data provided

---

### Issue 2.3: Backtest Scripts Use Daily Data (❌)
**Location:** `run_options_backtest.py` line 81  
**Evidence:**
```python
timeframe=TimeFrame.DAY,  # ❌ Uses daily data, not 15-minute
```

**Problem:** The example backtest script uses `TimeFrame.DAY` which will be rejected by the validator that requires 15-minute data.

**Fix Required:** Update example to use `TimeFrame.MINUTE_15` and document data requirements.

---

## PRIORITY 3: Documentation vs Code Discrepancies

### Issue 3.1: README.md is Outdated (❌)
**Location:** `README.md`  
**Problem:** README describes only "Broker Connectivity Service" but the repo contains:
- Backtesting engine
- Options trading layer
- Strategy framework
- Market data service
- Execution layer
- Reporting integration

**Current README Title:** "Broker Connectivity Service"  
**Actual System:** Full algorithmic trading platform with 6+ major components

**Fix Required:** Rewrite README to reflect actual system architecture.

---

### Issue 3.2: PROJECT_STATUS.md Has Duplicate Content (❌)
**Location:** `PROJECT_STATUS.md` lines 172-198  
**Problem:** Lines 172-198 are exact duplicates of lines 100-126 (Strategy Signal Layer section repeated)

**Fix Required:** Remove duplicate section.

---

### Issue 3.3: Missing Module References (❌)
**Documentation mentions but code missing:**
- `src/execution/order_manager.py` - Mentioned in PROJECT_STATUS.md line 82, but file doesn't exist
- `src/execution/position_tracker.py` - Mentioned in PROJECT_STATUS.md line 83, but file doesn't exist

**Actual files:**
- `src/execution/order_executor.py` (exists)
- `src/execution/position_manager.py` (exists)
- `src/execution/order_tracker.py` (exists)

**Fix Required:** Update documentation to use correct filenames.

---

### Issue 3.4: Stale File References (❌)
**Location:** Multiple documentation files  
**Problems:**
1. `run_options_backtest.py` line 57 references `data/historical/NIFTY_2024_sample.csv` which exists but is synthetic
2. Documentation doesn't mention `data/historical/NIFTY_synthetic_300days.csv` which exists
3. No documentation for `generate_synthetic_data.py` script

**Fix Required:** Document all data files and their purposes.

---

## PRIORITY 4: Test Reproducibility Issues

### Issue 4.1: No Clear Separation of Offline vs Broker Tests (❌)
**Current test files:**
- `test_service.py` - Requires broker credentials
- `test_execution.py` - Requires broker credentials
- `test_dema_strategy.py` - Offline capable
- `test_indicators.py` - Offline capable
- `test_options_layer.py` - Offline capable
- `place_test_order.py` - Requires broker credentials
- `check_order.py` - Requires broker credentials
- `check_positions.py` - Requires broker credentials
- `validate_live_execution.py` - Requires broker credentials

**Problem:** No clear naming convention or directory structure separating:
- Unit tests (no external dependencies)
- Integration tests (require broker API)
- Backtest validation tests (offline, use historical data)

**Fix Required:** 
1. Rename files with prefixes: `test_unit_*.py`, `test_integration_*.py`, `test_backtest_*.py`
2. Document which tests require credentials
3. Create test runner scripts for each category

---

### Issue 4.2: No Documented Test Commands (❌)
**Problem:** No single document explaining how to:
1. Run offline validation tests
2. Run backtests without broker access
3. Verify system correctness before paper trading

**Fix Required:** Create `TESTING_GUIDE.md` with exact commands.

---

### Issue 4.3: Test Data Not Validated (❌)
**Problem:** Test scripts use synthetic data without validation:
- `test_options_layer.py` - Uses hardcoded synthetic data
- `test_dema_strategy.py` - Uses hardcoded synthetic data
- No validation that test data meets 15-minute requirement

**Fix Required:** Either:
1. Mark tests as "demo/synthetic mode" explicitly
2. Or provide real 15-minute test data subset

---

## Summary of All Issues

### Critical (Must Fix Before Paper Trading)
1. ✅ **5 components using datetime.now() in historical simulation** - Breaks time consistency
2. ✅ **Expiry selection uses current date** - Historical trades get wrong expiries
3. ✅ **No real 15-minute NIFTY data** - Cannot run production backtests
4. ✅ **Example scripts use wrong timeframe** - Will fail validation

### High Priority (Should Fix Soon)
5. ✅ **README completely outdated** - Doesn't describe actual system
6. ✅ **Documentation has duplicates and wrong filenames** - Confusing for users
7. ✅ **No test separation** - Can't run offline validation easily
8. ✅ **No test documentation** - Users don't know how to validate system

### Medium Priority (Fix When Convenient)
9. ✅ **Stale file references** - Minor documentation cleanup
10. ✅ **Test data not validated** - Tests use synthetic data without marking it

---

## What's Actually Working Well ✅

1. **Data Validator** - Excellent implementation, correctly rejects synthetic data
2. **Backtest Engine Structure** - Clean architecture, just needs time consistency fixes
3. **Options Pricing Model** - Simplified but consistent for backtesting
4. **Logging** - Comprehensive structured logging throughout
5. **Error Handling** - Good error messages and validation
6. **Code Organization** - Clean module structure and separation of concerns

---

## Estimated Fix Effort

| Priority | Component | Effort | Risk |
|----------|-----------|--------|------|
| P1 | Time consistency fixes | 4-6 hours | Medium |
| P1 | Data acquisition guide | 1 hour | Low |
| P2 | Documentation rewrite | 2-3 hours | Low |
| P3 | Test organization | 2 hours | Low |
| P4 | Test documentation | 1 hour | Low |

**Total Estimated Effort:** 10-13 hours

---

## Next Steps

1. Fix all datetime.now() issues in backtesting path (Priority 1)
2. Update documentation to match code (Priority 2)
3. Create test separation and documentation (Priority 3)
4. Obtain or document how to get real 15-minute NIFTY data (Priority 4)
5. Run full validation suite to verify fixes

---

**End of Audit Report**