#!/usr/bin/env python3
"""
Generate trading signals for vectorbt research.

Loads historical data, runs strategy, outputs pandas DataFrame with signals.
No trade simulation, no metrics calculation - just raw signals.
"""
import argparse
import pandas as pd
from datetime import datetime
from pathlib import Path

from src.backtesting.data_loader import DataLoader
from src.backtesting.data_types import DataLoadConfig, TimeFrame
from src.strategy.simple_momentum_strategy import SimpleMomentumStrategy
from src.strategy.base_strategy import StrategyConfig, MarketData
from src.utils.logger import StructuredLogger


def generate_signals_dataframe(
    data_file: str,
    security_id: str,
    start_date: datetime,
    end_date: datetime,
    strategy_params: dict
) -> pd.DataFrame:
    """
    Generate signals DataFrame for vectorbt.
    
    Args:
        data_file: Path to CSV file with OHLCV data
        security_id: Security identifier
        start_date: Start date
        end_date: End date
        strategy_params: Strategy parameters dict
        
    Returns:
        DataFrame with columns: timestamp, symbol, close, entry_long, exit_long, size
    """
    # Initialize logger
    logger = StructuredLogger("SignalGenerator", "logs/signals.log")
    
    # Load historical data
    logger.info("SignalGenerator", f"Loading data from {data_file}")
    
    config = DataLoadConfig(
        security_id=security_id,
        start_date=start_date,
        end_date=end_date,
        timeframe=TimeFrame.DAY,
        source_file=data_file,
        source_format="csv",
        validate_ohlc=True,
        validate_sequence=True,
        remove_invalid=True
    )
    
    loader = DataLoader(logger)
    dataset = loader.load_data(config)
    
    logger.info("SignalGenerator", f"Loaded {len(dataset)} candles")
    
    # Configure strategy
    strategy_config = StrategyConfig()
    for key, value in strategy_params.items():
        strategy_config.set(key, value)
    
    # Create strategy (without position tracking for research)
    strategy = SimpleMomentumStrategy(
        security_ids=[security_id],
        config=strategy_config,
        logger=logger
    )
    
    # Generate signals for each candle
    signals_data = []
    prev_close = None
    
    for i, candle in enumerate(dataset.candles):
        # Get previous close (use first candle's open if no previous)
        if prev_close is None:
            prev_close = candle.open
        
        # Convert to MarketData
        market_data = MarketData(
            security_id=candle.security_id,
            timestamp=candle.timestamp,
            ltp=candle.close,
            volume=candle.volume,
            open_price=candle.open,
            high_price=candle.high,
            low_price=candle.low,
            close_price=candle.close,
            prev_close=prev_close
        )
        
        # Evaluate strategy
        signal = strategy.evaluate(market_data)
        
        # Convert to vectorbt format
        if signal:
            from src.strategy.signal_types import SignalAction
            
            entry_long = 1 if signal.action == SignalAction.BUY else 0
            exit_long = 1 if signal.action == SignalAction.EXIT else 0
            size = signal.suggested_quantity if signal.suggested_quantity else 1
            
            # Only record actual trading signals (not HOLD or NO_ACTION)
            if entry_long or exit_long:
                signals_data.append({
                    'timestamp': candle.timestamp,
                    'symbol': security_id,
                    'close': candle.close,
                    'entry_long': entry_long,
                    'exit_long': exit_long,
                    'size': size
                })
        
        # Update prev_close for next iteration
        prev_close = candle.close
    
    logger.info("SignalGenerator", f"Generated {len(signals_data)} trading signals")
    
    # Create DataFrame
    df = pd.DataFrame(signals_data)
    
    return df


def main():
    """Main execution."""
    
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Generate trading signals for vectorbt")
    parser.add_argument("--data-file", default="data/historical/sample_data.csv",
                       help="Path to CSV file with OHLCV data")
    parser.add_argument("--security-id", default="HDFCBANK",
                       help="Security identifier")
    parser.add_argument("--entry-threshold", type=float, default=0.5,
                       help="Entry threshold percentage (default: 0.5)")
    parser.add_argument("--exit-threshold", type=float, default=1.0,
                       help="Exit threshold percentage (default: 1.0)")
    parser.add_argument("--target-percent", type=float, default=2.0,
                       help="Target percentage (default: 2.0)")
    
    args = parser.parse_args()
    
    # Configuration
    data_file = args.data_file
    security_id = args.security_id
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2024, 12, 31)
    
    strategy_params = {
        "entry_threshold": args.entry_threshold,
        "exit_threshold": args.exit_threshold,
        "target_percent": args.target_percent
    }
    
    # Check if data file exists
    if not Path(data_file).exists():
        print(f"Error: Data file not found: {data_file}")
        print("Please ensure the CSV file exists with columns: timestamp,open,high,low,close,volume")
        return
    
    print(f"Generating signals for {security_id}")
    print(f"Period: {start_date.date()} to {end_date.date()}")
    print(f"Strategy params: {strategy_params}")
    print()
    
    # Generate signals
    df = generate_signals_dataframe(
        data_file=data_file,
        security_id=security_id,
        start_date=start_date,
        end_date=end_date,
        strategy_params=strategy_params
    )
    
    # Save to CSV
    output_file = f"research/signals_{security_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    Path("research").mkdir(exist_ok=True)
    
    df.to_csv(output_file, index=False)
    
    print(f"✅ Signals saved to: {output_file}")
    print(f"Total signals: {len(df)}")
    
    if len(df) > 0:
        print(f"Entry signals: {df['entry_long'].sum()}")
        print(f"Exit signals: {df['exit_long'].sum()}")
        print()
        print("Sample output:")
        print(df.head(10).to_string(index=False))
        print()
        print("Ready for vectorbt analysis!")
    else:
        print("⚠️  No trading signals generated.")
        print("This could mean:")
        print("  - Strategy conditions were not met in the data")
        print("  - Entry threshold too high for the price movements")
        print("  - Data range too short")
        print()
        print("Try adjusting strategy parameters or using different data.")


if __name__ == "__main__":
    main()

# Made with Bob
