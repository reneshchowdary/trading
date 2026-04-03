#!/usr/bin/env python3
"""Direct test of indicator calculations."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.strategy.dema_ema_crossover_strategy import IndicatorCalculator

# Test data: clear uptrend
prices_uptrend = [100 + i for i in range(50)]

# Test data: clear downtrend  
prices_downtrend = [150 - i for i in range(50)]

# Test data: trend reversal (down then up)
prices_reversal = [150 - i for i in range(25)] + [125 + i*2 for i in range(25)]

print("=" * 60)
print("INDICATOR CALCULATION TEST")
print("=" * 60)

# Test EMA
print("\n1. EMA Calculation (period=10)")
ema_10 = IndicatorCalculator.calculate_ema(prices_uptrend, 10)
print(f"   Uptrend prices (last 5): {prices_uptrend[-5:]}")
if ema_10:
    print(f"   EMA-10: {ema_10:.2f}")
else:
    print(f"   EMA-10: None")

# Test DEMA
print("\n2. DEMA Calculation (period=10)")
dema_10 = IndicatorCalculator.calculate_dema(prices_uptrend, 10)
print(f"   Uptrend prices (last 5): {prices_uptrend[-5:]}")
if dema_10:
    print(f"   DEMA-10: {dema_10:.2f}")
else:
    print(f"   DEMA-10: None")

# Test crossover detection
print("\n3. Crossover Detection")
print("   Testing reversal pattern (down then up)...")

for i in range(20, len(prices_reversal)):
    subset = prices_reversal[:i+1]
    dema = IndicatorCalculator.calculate_dema(subset, 10)
    ema = IndicatorCalculator.calculate_ema(subset, 21)
    
    if dema and ema:
        diff = dema - ema
        print(f"   Point {i}: Price={subset[-1]:.2f}, DEMA={dema:.2f}, EMA={ema:.2f}, Diff={diff:.2f}")
        
        if i > 20:
            prev_subset = prices_reversal[:i]
            prev_dema = IndicatorCalculator.calculate_dema(prev_subset, 10)
            prev_ema = IndicatorCalculator.calculate_ema(prev_subset, 21)
            
            if prev_dema and prev_ema:
                # Check for crossover
                if prev_dema <= prev_ema and dema > ema:
                    print(f"   >>> BULLISH CROSSOVER at point {i}!")
                elif prev_dema >= prev_ema and dema < ema:
                    print(f"   >>> BEARISH CROSSOVER at point {i}!")

print("\n" + "=" * 60)
print("TEST COMPLETE")
print("=" * 60)

# Made with Bob
