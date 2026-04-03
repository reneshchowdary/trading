# Strategy Alignment Issues Found

## Executive Summary

The current DEMA/EMA crossover strategy implementation does NOT match the required specification. This explains why the backtest produced 0 trades in 6 months of real data.

## Critical Issues Identified

### 1. Wrong Indicator Periods
**Current:** DEMA(10), EMA(21), EMA(50)
**Required:** DEMA(9), EMA(15) only

**Location:** `src/strategy/dema_ema_crossover_strategy.py` lines 174-176
```python
self.dema_period = config.get("dema_period", 10)  # Should be 9
self.ema_period = config.get("ema_period", 21)    # Should be 15
self.trend_filter_period = config.get("trend_filter_period", 50)  # Should not exist
```

**Impact:** Strategy is analyzing wrong timeframes, missing intended crossover signals.

---

### 2. Unwanted Trend Filter
**Current:** EMA(50) trend filter blocks entries when price is below/above trend
**Required:** No trend filter - all crossovers should generate signals

**Location:** `src/strategy/dema_ema_crossover_strategy.py` lines 176-177, 260-261, 356-372
```python
self.use_trend_filter = config.get("use_trend_filter", True)  # Should be False/removed
if self.use_trend_filter:
    trend_ema = IndicatorCalculator.calculate_ema(prices, self.trend_filter_period)
```

**Impact:** Valid crossovers are being rejected, reducing trade frequency to zero.

---

### 3. Wrong Signal Mapping
**Current:** 
- Bullish crossover → BUY signal
- Bearish crossover → EXIT signal

**Required:**
- Bullish crossover (DEMA crosses above EMA) → SELL PUT SPREAD
- Bearish crossover (DEMA crosses below EMA) → SELL CALL SPREAD

**Location:** `src/strategy/dema_ema_crossover_strategy.py` lines 360-430
```python
if bullish_crossover:
    signal = self._create_buy_signal(...)  # Correct
elif bearish_crossover:
    signal = self._create_exit_signal(...)  # WRONG - should create SELL signal
```

**Impact:** Bearish crossovers exit positions instead of entering opposite spreads.

---

### 4. Duplicate Signal Suppression Blocks Reversals
**Current:** 5-minute cooldown prevents same-direction signals
**Required:** Immediate reversal on opposite crossover (no cooldown)

**Location:** `src/strategy/dema_ema_crossover_strategy.py` lines 379-389, 409-419
```python
if signal_state.should_suppress_duplicate(signal, min_interval_seconds=300):
    return self._create_no_action_signal(...)
```

**Impact:** Prevents rapid reversals when market changes direction quickly.

---

### 5. Spread Constructor Only Handles Bullish Signals
**Current:** Only `_handle_bullish_signal()` constructs spreads
**Required:** Both bullish and bearish signals should construct spreads

**Location:** `src/options/spread_constructor.py` lines 80-98
```python
if signal.action == SignalAction.BUY:
    return self._handle_bullish_signal(...)
elif signal.action == SignalAction.EXIT:
    return self._handle_exit_signal(...)  # Should handle bearish entry
```

**Impact:** Bearish crossovers cannot create call spreads.

---

### 6. Position Manager Cooldown Blocks Reversals
**Current:** 5-minute minimum interval between same-direction entries
**Required:** Allow immediate reversal (exit old, enter new in same candle)

**Location:** `src/options/position_state.py` lines 94-105
```python
if time_since_last < min_interval_seconds:
    return False, "Too soon since last entry"
```

**Impact:** Prevents immediate position reversal on opposite crossover.

---

### 7. Backtest Configuration Uses Wrong Parameters
**Current:** Config in `run_options_backtest.py` uses wrong periods
**Required:** Must use DEMA(9), EMA(15), no trend filter

**Location:** `run_options_backtest.py` lines 36-41
```python
config.set("dema_period", 10)  # Should be 9
config.set("ema_period", 21)   # Should be 15
config.set("use_trend_filter", True)  # Should be False
```

**Impact:** Backtest runs with incorrect strategy specification.

---

## Required Strategy Specification

### Indicators
- DEMA(9) - fast signal line
- EMA(15) - slow signal line
- NO trend filter, NO additional indicators

### Entry Rules
1. **Bullish Crossover:** DEMA(9) crosses ABOVE EMA(15)
   - Action: SELL PUT SPREAD (bullish position)
   - If opposite position exists: EXIT first, then ENTER

2. **Bearish Crossover:** DEMA(9) crosses BELOW EMA(15)
   - Action: SELL CALL SPREAD (bearish position)
   - If opposite position exists: EXIT first, then ENTER

### Exit Rules
- Exit on opposite crossover (immediate reversal)
- Exit on profit target (50% of max profit)
- Exit on stop loss (200% of max loss)
- Exit at backtest end

### Position Management
- One position at a time
- Immediate reversal allowed (no cooldown)
- Exit old position and enter new in same candle

---

## Code Changes Required

### 1. Strategy Layer (`src/strategy/dema_ema_crossover_strategy.py`)
- Change default periods: DEMA(10→9), EMA(21→15)
- Remove EMA(50) trend filter logic completely
- Remove duplicate signal suppression
- Change bearish crossover to generate SELL signal (not EXIT)
- Add SELL signal creation method

### 2. Options Layer (`src/options/spread_constructor.py`)
- Add `_handle_bearish_signal()` method
- Map SELL signal to bear call spread construction
- Handle EXIT_THEN_ENTER for immediate reversals

### 3. Position Manager (`src/options/position_state.py`)
- Remove or reduce cooldown for opposite-direction entries
- Allow immediate reversal logic

### 4. Backtest Configuration (`run_options_backtest.py`)
- Update config to use DEMA(9), EMA(15)
- Disable trend filter
- Add debug output for crossover events

---

## Testing Plan

1. **Unit Test:** Verify DEMA(9) and EMA(15) calculations
2. **Signal Test:** Verify crossover detection generates correct signals
3. **Spread Test:** Verify signals map to correct spread types
4. **Reversal Test:** Verify immediate position reversal works
5. **Backtest:** Run with real 15-minute NIFTY data
6. **Validation:** Verify trades are generated and P&L is calculated

---

## Expected Outcome

After fixes:
- Strategy uses correct DEMA(9)/EMA(15) periods
- All crossovers generate signals (no trend filter blocking)
- Bullish crossover → PUT spread entry
- Bearish crossover → CALL spread entry
- Immediate reversal on opposite crossover
- Backtest generates trades (not 0 trades)

---

**Status:** Issues documented, fixes in progress
**Date:** 2026-04-01
**Priority:** CRITICAL - Strategy not working as intended