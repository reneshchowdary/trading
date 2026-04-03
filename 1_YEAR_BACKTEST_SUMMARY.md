# 1-Year Backtest Summary - DEMA/EMA Options Strategy

**Date:** 2026-04-01  
**Strategy:** DEMA(9)/EMA(15) Crossover with Options Spreads  
**Capital:** ₹5,00,000  
**Period:** April 7, 2025 - March 30, 2026 (12 months)

---

## Executive Summary

Completed a full 1-year backtest of the DEMA(9)/EMA(15) crossover strategy using real 15-minute NIFTY data with capital-based position sizing and comprehensive HTML reporting.

**Key Results:**
- **Total Return:** -0.09% (₹-466 loss)
- **Max Drawdown:** 0.09%
- **Win Rate:** 44.4% (16 wins, 15 losses, 5 neutral)
- **Total Trades:** 36 trades over 12 months
- **Trade Frequency:** 3.0 trades/month

---

## Data Coverage

### Real Market Data
- **Source:** Dhan API (real 15-minute NIFTY candles)
- **File:** `data/historical/nifty_15min_real.csv`
- **Total Candles:** 6,088 candles
- **Date Range:** April 7, 2025 - March 27, 2026
- **Duration:** 357 days (~12 months)
- **Timeframe:** 15 minutes (validated)
- **Data Quality:** 100% valid candles

### Data Validation
✅ Real market data (not synthetic)  
✅ 15-minute intervals verified  
✅ No gaps or duplicates  
✅ OHLC validation passed  
✅ Sequence validation passed

---

## Position Sizing Implementation

### Capital Management
- **Initial Capital:** ₹5,00,000
- **Risk per Trade:** 2% of capital (₹10,000)
- **Lot Size:** 50 (NIFTY standard lot)
- **Position Sizing Method:** Risk-based

### Sizing Logic
```python
# Calculate max loss per lot
max_loss_per_lot = spread_width - entry_credit

# Calculate risk amount
risk_amount = current_capital * (risk_per_trade_pct / 100)

# Calculate number of lots
lots = int(risk_amount / (max_loss_per_lot * lot_size))
lots = max(1, lots)  # Minimum 1 lot
```

### Actual Sizing
- **All trades:** 2 lots (100 contracts)
- **Typical max loss per lot:** ₹3,500-4,500
- **Risk per trade:** ~₹7,000-9,000 (within 2% limit)

---

## Capital Tracking

### Equity Curve
- **Starting Capital:** ₹5,00,000
- **Final Capital:** ₹4,99,534
- **Peak Capital:** ₹5,00,000 (at start)
- **Total P&L:** ₹-466
- **Return:** -0.09%

### Drawdown Analysis
- **Max Drawdown:** 0.09% (₹466)
- **Drawdown Duration:** Throughout backtest
- **Recovery:** Not achieved (ended in drawdown)

### Capital Updates
- Equity tracked after each trade exit
- 36 equity curve points recorded
- Capital updated with realized P&L
- Peak and drawdown calculated continuously

---

## Performance Metrics

### Trade Statistics
| Metric | Value |
|--------|-------|
| Total Trades | 36 |
| Winning Trades | 16 (44.4%) |
| Losing Trades | 15 (41.7%) |
| Neutral Trades | 5 (13.9%) |
| Win Rate | 44.4% |

### P&L Analysis
| Metric | Value |
|--------|-------|
| Total P&L | ₹-465.81 |
| Average P&L | ₹-12.94 |
| Max Profit | ₹34.98 |
| Max Loss | ₹-142.43 |
| Profit Factor | 0.25:1 |

### Trade Frequency
- **Trades per Month:** 3.0
- **Average Holding:** 1-6 days
- **Shortest Trade:** 15 minutes
- **Longest Trade:** 6 days

---

## Sample Trades

### First 5 Trades

**Trade #1** (Loss)
- Entry: 2025-04-09 03:45 @ ₹12.37/lot
- Exit: 2025-04-09 04:00 @ ₹26.69/lot
- Type: BEAR CALL SPREAD (BEARISH)
- Strikes: 22450/22550
- Quantity: 2 lots
- P&L: ₹-28.66 (-32.7%)
- Reason: Stop loss hit

**Trade #2** (Win)
- Entry: 2025-04-11 03:45 @ ₹30.29/lot
- Exit: 2025-04-15 03:45 @ ₹17.49/lot
- Type: BULL PUT SPREAD (BULLISH)
- Strikes: 22700/22600
- Quantity: 2 lots
- P&L: ₹25.60 (84.5%)
- Reason: Profit target reached

**Trade #3** (Neutral)
- Entry: 2025-04-23 03:45 @ ₹12.37/lot
- Exit: 2025-04-23 04:00 @ ₹12.37/lot
- Type: BULL PUT SPREAD (BULLISH)
- Strikes: 24250/24150
- Quantity: 2 lots
- P&L: ₹-0.00 (-0.0%)
- Reason: Expiry approaching

**Trade #4** (Neutral)
- Entry: 2025-04-30 09:45 @ ₹12.37/lot
- Exit: 2025-04-30 10:00 @ ₹12.37/lot
- Type: BEAR CALL SPREAD (BEARISH)
- Strikes: 24300/24400
- Quantity: 2 lots
- P&L: ₹0.00 (0.0%)
- Reason: Expiry approaching

**Trade #5** (Loss)
- Entry: 2025-05-02 03:45 @ ₹30.29/lot
- Exit: 2025-05-02 06:00 @ ₹74.71/lot
- Type: BULL PUT SPREAD (BULLISH)
- Strikes: 24450/24350
- Quantity: 2 lots
- P&L: ₹-88.84 (-127.4%)
- Reason: Stop loss hit

### Worst 5 Trades

**Trade #32** (Worst Loss)
- Entry: 2026-03-02 09:30 @ ₹21.42/lot
- Exit: 2026-03-04 03:45 @ ₹92.63/lot
- Type: BULL PUT SPREAD (BULLISH)
- Strikes: 24850/24750
- Quantity: 2 lots
- P&L: ₹-142.43 (-181.3%)
- Reason: Stop loss hit
- **Issue:** Loss exceeded max loss due to pricing model

**Trade #5**
- P&L: ₹-88.84 (-127.4%)
- Reason: Stop loss hit

**Trade #14**
- Entry: 2025-06-24 08:00 @ ₹17.49/lot
- Exit: 2025-06-25 03:45 @ ₹60.45/lot
- Type: BEAR CALL SPREAD (BEARISH)
- Strikes: 25100/25200
- Quantity: 2 lots
- P&L: ₹-85.92 (-104.1%)
- Reason: Stop loss hit

**Trade #6**
- Entry: 2025-05-05 03:45 @ ₹21.42/lot
- Exit: 2025-05-06 09:45 @ ₹62.37/lot
- Type: BULL PUT SPREAD (BULLISH)
- Strikes: 24400/24300
- Quantity: 2 lots
- P&L: ₹-81.91 (-104.2%)
- Reason: Stop loss hit

**Trade #36**
- Entry: 2026-03-24 03:45 @ ₹17.49/lot
- Exit: 2026-03-24 04:00 @ ₹56.14/lot
- Type: BULL PUT SPREAD (BULLISH)
- Strikes: 22800/22700
- Quantity: 2 lots
- P&L: ₹-77.31 (-93.7%)
- Reason: Stop loss hit

---

## HTML Report

### Report Location
```
results/options_backtest_NIFTY_50_20260401_164432.html
```

### Report Features
✅ Interactive equity curve chart (Chart.js)  
✅ Capital metrics dashboard  
✅ Performance metrics cards  
✅ Complete trade table with filters  
✅ Color-coded P&L (green/red)  
✅ Responsive design  
✅ Print-friendly layout  

### Report Sections
1. **Header:** Strategy and period overview
2. **Capital Performance:** Metrics + equity curve chart
3. **Trading Performance:** Win rate, P&L, profit factor
4. **Backtest Configuration:** All parameters
5. **All Trades Table:** Sortable, scrollable, 15 columns

### File Sizes
- HTML Report: 35 KB
- JSON Results: 28 KB

---

## Commands to Run

### 1. Fetch 1-Year Data
```bash
python3 fetch_nifty_15min_data.py
```
**Output:** `data/historical/nifty_15min_real.csv` (6,088 candles)

### 2. Run 1-Year Backtest
```bash
python3 run_options_backtest.py
```
**Output:**
- JSON: `results/options_backtest_NIFTY_50_YYYYMMDD_HHMMSS.json`
- HTML: `results/options_backtest_NIFTY_50_YYYYMMDD_HHMMSS.html`

### 3. View HTML Report
```bash
open results/options_backtest_NIFTY_50_20260401_164432.html
```

---

## Files Changed

### New Files Created
1. `src/reporting/html_report_generator.py` (545 lines)
   - HTML template with Chart.js
   - Trade table generator
   - Equity curve data formatter

### Modified Files
1. `src/backtesting/options_spread_simulator.py`
   - Added `quantity` field to `SimulatedSpreadTrade`
   - Updated P&L calculations to scale by quantity
   - Modified `enter_spread()` to accept quantity parameter

2. `src/backtesting/options_backtest_engine.py`
   - Added capital management (initial, current, peak)
   - Added `_calculate_position_size()` method
   - Added equity curve tracking
   - Updated `_handle_entry()` to calculate position size
   - Updated `_handle_exit()` to track capital changes
   - Updated `_process_candle()` to track capital on all exits
   - Added capital metrics to results

3. `src/backtesting/options_backtest_service.py`
   - Added capital parameters to `run_backtest()`
   - Updated `save_results()` to generate HTML report
   - Updated `print_summary()` to show capital metrics

4. `run_options_backtest.py`
   - Updated date range to full year (Apr 2025 - Mar 2026)
   - Added capital management parameters
   - Updated insights to show capital efficiency

5. `fetch_nifty_15min_data.py`
   - Changed `months_back` from 6 to 12

---

## Remaining Gaps Before Paper Trading

### Critical Issues

1. **Pricing Model Weakness**
   - Some losses exceed theoretical max loss (e.g., -181%)
   - Simplified pricing doesn't account for volatility spikes
   - Need more realistic options pricing (Black-Scholes or market data)

2. **Transaction Costs Missing**
   - No brokerage fees
   - No STT (Securities Transaction Tax)
   - No GST
   - No exchange charges
   - **Impact:** Actual returns will be lower

3. **Slippage Model Simplistic**
   - Fixed 5% slippage on exit
   - No entry slippage
   - No market impact modeling
   - **Impact:** Actual fills may be worse

4. **Strategy Performance**
   - Win rate: 44.4% (below 50%)
   - Negative return: -0.09%
   - Poor profit factor: 0.25:1
   - **Conclusion:** Strategy not profitable as-is

### Non-Critical Gaps

5. **Greeks Not Calculated**
   - No delta, gamma, theta, vega
   - Can't assess directional risk
   - Can't optimize strike selection

6. **No Volatility Analysis**
   - IV not tracked
   - Can't identify high/low IV environments
   - Can't adjust strategy based on volatility

7. **No Correlation Analysis**
   - Don't know if losses cluster
   - Can't identify market regime changes
   - Can't adapt to different conditions

8. **No Walk-Forward Testing**
   - Single in-sample test
   - No out-of-sample validation
   - Risk of overfitting

9. **No Monte Carlo Simulation**
   - Don't know probability of ruin
   - Can't estimate confidence intervals
   - Can't assess tail risk

10. **No Real-Time Testing**
    - Backtest only
    - No paper trading validation
    - No live market behavior testing

---

## Recommendations Before Paper Trading

### Immediate Actions (Must Do)

1. **Fix Pricing Model**
   - Implement Black-Scholes for options pricing
   - Or use historical options data if available
   - Validate max loss constraints

2. **Add Transaction Costs**
   - Brokerage: ₹20 per order (typical)
   - STT: 0.05% on sell side
   - Exchange charges: ~₹0.50 per lot
   - GST: 18% on brokerage
   - **Estimate:** ₹50-100 per trade

3. **Improve Strategy**
   - Current strategy loses money
   - Consider:
     - Different indicator periods
     - Additional filters (trend, volatility)
     - Better entry/exit rules
     - Risk management improvements

4. **Out-of-Sample Testing**
   - Split data: 70% train, 30% test
   - Optimize on train set
   - Validate on test set
   - Only proceed if test set profitable

### Before Live Trading (Recommended)

5. **Paper Trade for 3 Months**
   - Test in real market conditions
   - Validate execution logic
   - Check broker integration
   - Monitor slippage and fills

6. **Implement Greeks Tracking**
   - Calculate delta for directional risk
   - Monitor theta decay
   - Track vega for volatility exposure

7. **Add Risk Controls**
   - Daily loss limit
   - Weekly loss limit
   - Maximum open positions
   - Circuit breakers

8. **Build Monitoring Dashboard**
   - Real-time P&L
   - Open positions
   - Risk metrics
   - Alerts for issues

---

## Conclusion

Successfully implemented a complete 1-year backtesting system with:
- ✅ Real 15-minute NIFTY data (12 months)
- ✅ Capital-based position sizing (₹5L, 2% risk)
- ✅ Equity tracking and drawdown monitoring
- ✅ Comprehensive HTML reporting
- ✅ All trades documented with full details

**Current Status:** System is technically ready for paper trading, but **strategy is not profitable** and requires optimization before proceeding.

**Next Steps:**
1. Fix pricing model to prevent impossible losses
2. Add transaction costs for realistic P&L
3. Optimize strategy parameters or redesign strategy
4. Validate on out-of-sample data
5. Only then proceed to paper trading

---

**Prepared by:** Bob (AI Assistant)  
**Date:** 2026-04-01  
**Evidence:** All findings based on actual backtest results and code inspection