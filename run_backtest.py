#!/usr/bin/env python3
"""
Example backtest script.

Demonstrates how to run a backtest with the SimpleMomentumStrategy.
"""
import sys
from datetime import datetime
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.logger import StructuredLogger
from src.utils.config import Config
from src.strategy.simple_momentum_strategy import SimpleMomentumStrategy
from src.strategy.base_strategy import StrategyConfig
from src.backtesting.backtest_service import BacktestService
from src.backtesting.data_types import TimeFrame
from src.backtesting.metrics import MetricsCalculator


def main():
    """Run example backtest."""
    
    # Initialize logger
    logger = StructuredLogger("BacktestExample", "logs/backtest.log")
    logger.info("BacktestExample", "Starting backtest example")
    
    # Configure strategy
    strategy_config = StrategyConfig()
    strategy_config.set("entry_threshold", 1.0)  # 1% for entry
    strategy_config.set("exit_threshold", 2.0)   # 2% stop loss
    strategy_config.set("target_percent", 3.0)   # 3% target
    
    # Create strategy
    strategy = SimpleMomentumStrategy(
        security_ids=["HDFCBANK"],  # Example security
        config=strategy_config,
        logger=logger
    )
    
    # Initialize backtest service
    backtest_service = BacktestService(logger)
    
    # Define backtest parameters
    security_id = "HDFCBANK"
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2024, 12, 31)
    data_file = "data/historical/HDFCBANK_2024.csv"  # Example data file
    initial_capital = 100000.0  # ₹1 lakh
    
    logger.info(
        "BacktestExample",
        f"Backtest configuration: {security_id} from {start_date.date()} to {end_date.date()}"
    )
    
    # Check if data file exists
    if not Path(data_file).exists():
        logger.error(
            "BacktestExample",
            f"Data file not found: {data_file}"
        )
        logger.info(
            "BacktestExample",
            "Please create a CSV file with columns: timestamp,open,high,low,close,volume"
        )
        logger.info(
            "BacktestExample",
            "Example format:"
        )
        logger.info(
            "BacktestExample",
            "2024-01-01,1500.00,1520.00,1495.00,1510.00,1000000"
        )
        return
    
    try:
        # Run backtest
        logger.info("BacktestExample", "Running backtest...")
        
        metrics, engine = backtest_service.run_backtest(
            strategy=strategy,
            security_id=security_id,
            start_date=start_date,
            end_date=end_date,
            data_file=data_file,
            initial_capital=initial_capital,
            timeframe=TimeFrame.DAY,
            position_size=1,
            slippage_percent=0.1
        )
        
        # Print results
        print("\n" + "="*70)
        print("BACKTEST RESULTS")
        print("="*70)
        
        MetricsCalculator.print_metrics(metrics)
        
        # Save results
        output_file = f"results/backtest_{security_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        backtest_service.save_results(engine, metrics, output_file)
        
        logger.info(
            "BacktestExample",
            f"Results saved to {output_file}"
        )
        
        # Print trade summary
        trades = engine.get_trades()
        if trades:
            print("\n" + "="*70)
            print("TRADE SUMMARY")
            print("="*70)
            print(f"\nFirst 5 trades:")
            for i, trade in enumerate(trades[:5], 1):
                print(f"\n  Trade #{i}:")
                print(f"    Entry: {trade.entry_time.strftime('%Y-%m-%d')} @ ₹{trade.entry_price:.2f}")
                if trade.exit_time:
                    print(f"    Exit:  {trade.exit_time.strftime('%Y-%m-%d')} @ ₹{trade.exit_price:.2f}")
                    print(f"    P&L:   ₹{trade.pnl:.2f} ({trade.pnl_percent:.2f}%)")
                    print(f"    Reason: {trade.exit_reason}")
        
        # Print signal summary
        signals = engine.get_signals()
        if signals:
            print("\n" + "="*70)
            print("SIGNAL SUMMARY")
            print("="*70)
            
            from src.strategy.signal_types import SignalAction
            signal_counts = {}
            for signal in signals:
                action = signal.action.value
                signal_counts[action] = signal_counts.get(action, 0) + 1
            
            print(f"\nTotal signals generated: {len(signals)}")
            for action, count in signal_counts.items():
                print(f"  {action}: {count}")
        
        logger.info("BacktestExample", "Backtest completed successfully")
        
    except FileNotFoundError as e:
        logger.error("BacktestExample", f"File not found: {e}")
        print(f"\nError: {e}")
        print("\nPlease ensure the data file exists at the specified path.")
        
    except Exception as e:
        logger.error("BacktestExample", f"Backtest failed: {e}")
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

# Made with Bob
