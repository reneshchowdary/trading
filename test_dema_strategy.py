#!/usr/bin/env python3
"""
Test script for DEMA/EMA Crossover Strategy.

Tests the strategy with simulated market data to verify:
- Indicator calculation
- Crossover detection
- Signal generation
- Duplicate suppression
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.strategy.dema_ema_crossover_strategy import DEMACrossoverStrategy
from src.strategy.base_strategy import MarketData, StrategyConfig
from src.utils.logger import StructuredLogger


def generate_test_prices(base_price: float, num_points: int) -> list[tuple[float, datetime]]:
    """
    Generate test price series with trend changes.
    
    Creates a price series that will trigger crossovers:
    - Initial downtrend
    - Sharp reversal to uptrend (should trigger BUY)
    - Continuation
    - Sharp reversal to downtrend (should trigger EXIT)
    """
    prices = []
    current_time = datetime.now() - timedelta(minutes=num_points)
    
    for i in range(num_points):
        # Create price pattern with stronger trends
        if i < 30:
            # Strong downtrend
            price = base_price - (i * 2.0)
        elif i < 60:
            # Strong uptrend (should trigger bullish crossover)
            price = base_price - 60 + ((i - 30) * 3.0)
        elif i < 80:
            # Continuation uptrend
            price = base_price + 30 + ((i - 60) * 1.0)
        else:
            # Strong downtrend (should trigger bearish crossover)
            price = base_price + 50 - ((i - 80) * 2.5)
        
        prices.append((price, current_time + timedelta(minutes=i)))
    
    return prices


def create_market_data(security_id: str, price: float, timestamp: datetime) -> MarketData:
    """Create MarketData object from price."""
    return MarketData(
        security_id=security_id,
        timestamp=timestamp,
        ltp=price,
        volume=100000,
        open_price=price * 0.99,
        high_price=price * 1.01,
        low_price=price * 0.98,
        close_price=price,
        prev_close=price * 0.995
    )


def main():
    """Run strategy test."""
    print("=" * 80)
    print("DEMA/EMA CROSSOVER STRATEGY TEST")
    print("=" * 80)
    
    # Initialize logger
    logger = StructuredLogger("StrategyTest", "logs/strategy_test.log")
    
    # Configure strategy
    config = StrategyConfig(
        dema_period=10,
        ema_period=21,
        trend_filter_period=50,
        use_trend_filter=False,  # Disable for simpler test
        min_crossover_strength=0.1
    )
    
    # Initialize strategy
    strategy = DEMACrossoverStrategy(
        security_ids=["TEST_SYMBOL"],
        config=config,
        logger=logger
    )
    
    print(f"\nStrategy Configuration:")
    print(f"  DEMA Period: {config.get('dema_period')}")
    print(f"  EMA Period: {config.get('ema_period')}")
    trend_filter_text = "Disabled" if not config.get('use_trend_filter') else f"EMA-{config.get('trend_filter_period')}"
    print(f"  Trend Filter: {trend_filter_text}")
    print(f"  Min Crossover Strength: {config.get('min_crossover_strength')}%")
    
    # Generate test data
    base_price = 1500.0
    num_points = 100
    test_prices = generate_test_prices(base_price, num_points)
    
    print(f"\nGenerating {num_points} test price points...")
    print(f"Base Price: ₹{base_price:.2f}")
    
    # Track signals
    signals_generated = []
    
    # Evaluate strategy on each price point
    print("\n" + "=" * 80)
    print("STRATEGY EVALUATION")
    print("=" * 80)
    
    for i, (price, timestamp) in enumerate(test_prices):
        market_data = create_market_data("TEST_SYMBOL", price, timestamp)
        signal = strategy.evaluate(market_data)
        
        # Print progress and indicator values every 10 points
        if (i + 1) % 10 == 0:
            indicators_str = ""
            if signal and signal.indicators:
                dema = signal.indicators.get('dema')
                ema = signal.indicators.get('ema')
                if dema and ema:
                    indicators_str = f" | DEMA: ₹{dema:.2f}, EMA: ₹{ema:.2f}"
            print(f"  [{i+1}/{num_points}] Price: ₹{price:.2f}{indicators_str} | Action: {signal.action.value if signal else 'None'}")
        
        if signal and signal.is_actionable():
            signals_generated.append(signal)
            print(f"\n[{i+1}/{num_points}] 🎯 SIGNAL GENERATED")
            print(f"  Time: {timestamp.strftime('%H:%M:%S')}")
            print(f"  Price: ₹{price:.2f}")
            print(f"  Action: {signal.action.value}")
            print(f"  Reason: {signal.reason.value}")
            print(f"  Strength: {signal.strength.value}")
            print(f"  Confidence: {signal.confidence:.2f}")
            print(f"  Notes: {signal.notes}")
            
            if signal.indicators:
                print(f"  Indicators:")
                for key, value in signal.indicators.items():
                    if isinstance(value, float):
                        print(f"    {key}: {value:.2f}")
                    else:
                        print(f"    {key}: {value}")
    
    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Total Price Points: {num_points}")
    print(f"Signals Generated: {len(signals_generated)}")
    
    if signals_generated:
        print(f"\nSignal Breakdown:")
        buy_signals = [s for s in signals_generated if s.action.value == "BUY"]
        exit_signals = [s for s in signals_generated if s.action.value == "EXIT"]
        print(f"  BUY signals: {len(buy_signals)}")
        print(f"  EXIT signals: {len(exit_signals)}")
        
        print(f"\nSignal Details:")
        for i, signal in enumerate(signals_generated, 1):
            print(f"  {i}. {signal.action.value} @ ₹{signal.current_price:.2f} "
                  f"(confidence: {signal.confidence:.2f})")
    else:
        print("\n⚠️  No signals generated - check if data is sufficient")
    
    # Strategy statistics
    stats = strategy.get_statistics()
    print(f"\nStrategy Statistics:")
    print(f"  Enabled: {stats['enabled']}")
    print(f"  Securities: {stats['securities_count']}")
    print(f"  Last Evaluation: {stats['last_evaluation']}")
    
    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
    print(f"\nCheck logs/strategy_test.log for detailed logs")


if __name__ == "__main__":
    main()

# Made with Bob