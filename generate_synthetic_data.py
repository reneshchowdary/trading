#!/usr/bin/env python3
"""
Generate synthetic NIFTY historical data for backtesting.

Creates realistic price movements with proper OHLC relationships.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path


def generate_synthetic_nifty_data(
    num_days: int = 300,
    start_date: datetime = datetime(2023, 1, 1),
    base_price: float = 21000.0,
    output_file: str = "data/historical/NIFTY_synthetic_300days.csv"
):
    """
    Generate synthetic NIFTY data with realistic price movements.
    
    Args:
        num_days: Number of trading days to generate
        start_date: Starting date
        base_price: Starting price level
        output_file: Output CSV file path
    """
    print("\n" + "="*70)
    print("SYNTHETIC NIFTY DATA GENERATOR")
    print("="*70)
    print(f"\nGenerating {num_days} days of synthetic NIFTY data...")
    print(f"Start date: {start_date.date()}")
    print(f"Base price: ₹{base_price:,.2f}\n")
    
    # Set random seed for reproducibility
    np.random.seed(42)
    
    # Generate dates (excluding weekends)
    all_dates = [start_date + timedelta(days=i) for i in range(num_days * 2)]
    trading_dates = [d for d in all_dates if d.weekday() < 5][:num_days]
    
    print(f"Trading days generated: {len(trading_dates)}")
    print(f"Date range: {trading_dates[0].date()} to {trading_dates[-1].date()}\n")
    
    # Generate realistic price movements
    prices = []
    current_price = base_price
    
    # Add some trends and volatility regimes
    trend_changes = np.random.choice(len(trading_dates), size=5, replace=False)
    trend_changes = sorted(trend_changes)
    
    for i, date in enumerate(trading_dates):
        # Determine current trend
        trend_idx = sum(1 for tc in trend_changes if i >= tc)
        trends = [0.0015, -0.001, 0.002, -0.0005, 0.001]  # Different trend regimes
        volatilities = [0.012, 0.018, 0.010, 0.015, 0.013]  # Different volatility regimes
        
        trend = trends[trend_idx % len(trends)]
        volatility = volatilities[trend_idx % len(volatilities)]
        
        # Random walk with trend and volatility
        change = np.random.normal(trend, volatility)
        current_price *= (1 + change)
        
        # Ensure price stays reasonable
        current_price = max(base_price * 0.7, min(base_price * 1.5, current_price))
        
        # Generate OHLC with realistic relationships
        # Open: slight gap from previous close
        open_price = current_price * (1 + np.random.normal(0, 0.003))
        
        # Intraday range
        intraday_range = abs(np.random.normal(0, 0.008))
        high_price = max(open_price, current_price) * (1 + intraday_range)
        low_price = min(open_price, current_price) * (1 - intraday_range)
        
        # Close is current price
        close_price = current_price
        
        # Ensure OHLC relationships are valid
        high_price = max(high_price, open_price, close_price)
        low_price = min(low_price, open_price, close_price)
        
        # Generate volume (higher on volatile days)
        base_volume = 1000000
        volume_multiplier = 1 + abs(change) * 10  # Higher volume on big moves
        volume = int(base_volume * volume_multiplier * np.random.uniform(0.8, 1.2))
        
        prices.append({
            'timestamp': date.strftime('%Y-%m-%d'),
            'open': round(open_price, 2),
            'high': round(high_price, 2),
            'low': round(low_price, 2),
            'close': round(close_price, 2),
            'volume': volume
        })
    
    # Create DataFrame
    df = pd.DataFrame(prices)
    
    # Validate data
    print("Data Validation:")
    print("-" * 70)
    print(f"✅ Total candles: {len(df)}")
    print(f"✅ Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"✅ Price range: ₹{df['close'].min():,.2f} to ₹{df['close'].max():,.2f}")
    print(f"✅ Average volume: {df['volume'].mean():,.0f}")
    
    # Check OHLC relationships
    valid_ohlc = (
        (df['high'] >= df['open']) &
        (df['high'] >= df['close']) &
        (df['low'] <= df['open']) &
        (df['low'] <= df['close'])
    ).all()
    
    if valid_ohlc:
        print("✅ All OHLC relationships valid")
    else:
        print("⚠️  Some OHLC relationships invalid (fixing...)")
        # Fix any invalid relationships
        df['high'] = df[['open', 'high', 'close']].max(axis=1)
        df['low'] = df[['open', 'low', 'close']].min(axis=1)
    
    # Calculate some statistics
    returns = df['close'].pct_change()
    print(f"\nPrice Statistics:")
    print("-" * 70)
    print(f"Total return: {((df['close'].iloc[-1] / df['close'].iloc[0]) - 1) * 100:.2f}%")
    print(f"Average daily return: {returns.mean() * 100:.3f}%")
    print(f"Daily volatility: {returns.std() * 100:.3f}%")
    print(f"Max daily gain: {returns.max() * 100:.2f}%")
    print(f"Max daily loss: {returns.min() * 100:.2f}%")
    
    # Save to file
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_file, index=False)
    
    print(f"\n✅ Data saved to: {output_file}")
    print("="*70 + "\n")
    
    return df


def main():
    """Generate synthetic data."""
    
    # Generate 300 days of data
    df = generate_synthetic_nifty_data(
        num_days=300,
        start_date=datetime(2023, 1, 1),
        base_price=21000.0,
        output_file="data/historical/NIFTY_synthetic_300days.csv"
    )
    
    print("Next Steps:")
    print("-" * 70)
    print("1. Review the generated data:")
    print("   head data/historical/NIFTY_synthetic_300days.csv")
    print("\n2. Run backtest with synthetic data:")
    print("   python3 run_backtest_with_reports.py")
    print("\n3. Check results:")
    print("   ls -lh reports/latest/")
    print("\n4. For real data, see: DATA_PREPARATION_GUIDE.md")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()


# Made with Bob