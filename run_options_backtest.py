#!/usr/bin/env python3
"""
Options backtest script.

Demonstrates how to backtest the DEMA/EMA strategy with options spreads.
"""
import sys
from datetime import datetime
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.logger import StructuredLogger
from src.strategy.dema_ema_crossover_strategy import DEMACrossoverStrategy
from src.strategy.base_strategy import StrategyConfig
from src.backtesting.options_backtest_service import OptionsBacktestService
from src.backtesting.data_types import TimeFrame


def main():
    """Run options backtest example."""
    
    # Initialize logger
    logger = StructuredLogger("OptionsBacktest", "logs/options_backtest.log")
    logger.info("OptionsBacktest", "Starting options backtest example")
    
    print("\n" + "="*70)
    print("OPTIONS SPREAD BACKTEST")
    print("="*70)
    print("\nStrategy: DEMA(10)/EMA(21) Crossover")
    print("  - BULLISH Signal → SELL PUT SPREAD")
    print("  - BEARISH Signal → SELL CALL SPREAD")
    print("  - EXIT Signal → Close position")
    print("Underlying: NIFTY 50")
    print("Data: Real 15-minute NIFTY candles (validated)")
    print("="*70 + "\n")
    
    # Create strategy configuration - Use defaults (10/21)
    config = StrategyConfig()
    # Using default parameters: DEMA=10, EMA=21
    # Override only if needed for testing
    config.set("min_crossover_strength", 0.05)
    
    # Create strategy
    strategy = DEMACrossoverStrategy(
        security_ids=["NIFTY 50"],
        config=config,
        logger=logger
    )
    
    # Initialize backtest service
    backtest_service = OptionsBacktestService(logger)
    
    # Define backtest parameters
    security_id = "NIFTY 50"
    start_date = datetime(2025, 4, 7)  # Full year of data
    end_date = datetime(2026, 3, 30)
    # Using real 15-minute NIFTY data fetched from Dhan API
    data_file = "data/historical/nifty_15min_real.csv"
    
    # Capital management parameters
    initial_capital = 500000.0  # ₹5,00,000
    risk_per_trade_pct = 2.0    # Risk 2% of capital per trade
    lot_size = 50               # NIFTY lot size
    
    # Check if data file exists
    if not Path(data_file).exists():
        print(f"❌ Data file not found: {data_file}\n")
        print("⚠️  CRITICAL: This backtest requires REAL 15-minute NIFTY data.")
        print("⚠️  Synthetic, sample, or daily data will be REJECTED by the validator.\n")
        print("✅ Required format: CSV with 15-minute candles")
        print("   Columns: timestamp,open,high,low,close,volume")
        print("\n   Example (15-minute intervals):")
        print("   2024-01-01 09:15:00,21500.00,21520.00,21495.00,21510.00,1000000")
        print("   2024-01-01 09:30:00,21510.00,21530.00,21505.00,21525.00,1100000")
        print("   2024-01-01 09:45:00,21525.00,21545.00,21520.00,21540.00,1050000")
        print("\n📖 See DATA_PREPARATION_GUIDE.md for instructions on obtaining real data.")
        print("   Data sources: NSE, broker APIs (Dhan, Zerodha), or market data providers.")
        return
    
    try:
        print(f"Loading data from: {data_file}")
        print(f"Period: {start_date.date()} to {end_date.date()}\n")
        
        # Run backtest
        results, engine = backtest_service.run_backtest(
            strategy=strategy,
            security_id=security_id,
            start_date=start_date,
            end_date=end_date,
            data_file=data_file,
            timeframe=TimeFrame.MINUTE_15,  # CRITICAL: Must be 15-minute data
            otm_distance=50,          # Short strike 50 points OTM
            hedge_distance=100,       # 100 point spread width
            profit_target_pct=0.5,    # Exit at 50% profit
            stop_loss_pct=2.0,        # Exit at 200% loss
            initial_capital=initial_capital,
            risk_per_trade_pct=risk_per_trade_pct,
            lot_size=lot_size
        )
        
        # Print results
        backtest_service.print_summary(results)
        
        # Save results
        output_file = f"results/options_backtest_{security_id.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        backtest_service.save_results(results, output_file)
        
        print(f"✅ Results saved to: {output_file}\n")
        
        # Additional insights
        perf = results['performance']
        if perf['total_trades'] > 0:
            print("="*70)
            print("KEY INSIGHTS")
            print("="*70)
            
            # Win rate analysis
            if perf['win_rate'] >= 70:
                print(f"\n✅ Excellent win rate: {perf['win_rate']:.1f}%")
            elif perf['win_rate'] >= 50:
                print(f"\n⚠️  Moderate win rate: {perf['win_rate']:.1f}%")
            else:
                print(f"\n❌ Low win rate: {perf['win_rate']:.1f}%")
            
            # P&L analysis
            if perf['total_pnl'] > 0:
                print(f"✅ Profitable strategy: ₹{perf['total_pnl']:.2f} total P&L")
            else:
                print(f"❌ Unprofitable strategy: ₹{perf['total_pnl']:.2f} total P&L")
            
            # Risk/reward
            if perf['max_profit'] > 0 and perf['max_loss'] < 0:
                risk_reward = abs(perf['max_profit'] / perf['max_loss'])
                print(f"\nRisk/Reward Ratio: {risk_reward:.2f}:1")
                if risk_reward < 0.5:
                    print("⚠️  Poor risk/reward - consider adjusting parameters")
            
            # Trade frequency
            days_in_backtest = (end_date - start_date).days
            months_in_backtest = days_in_backtest / 30
            trades_per_month = perf['total_trades'] / months_in_backtest if months_in_backtest > 0 else 0
            print(f"\nTrade Frequency: {trades_per_month:.1f} trades/month")
            if trades_per_month < 1:
                print("⚠️  Low trade frequency - strategy may be too selective")
            elif trades_per_month > 10:
                print("⚠️  High trade frequency - may incur significant costs")
            
            # Capital efficiency
            capital_metrics = results['capital']
            print(f"\nCapital Efficiency:")
            print(f"  Return on Capital: {capital_metrics['total_return_pct']:.2f}%")
            print(f"  Max Drawdown: {capital_metrics['max_drawdown_pct']:.2f}%")
            
            print("\n" + "="*70)
            print("NEXT STEPS")
            print("="*70)
            print("\n1. Review individual trades in the results file")
            print("2. Analyze entry/exit timing")
            print("3. Consider parameter optimization")
            print("4. Test on different time periods")
            print("5. Validate with out-of-sample data")
            print("6. Paper trade before going live")
            print("\n" + "="*70 + "\n")
        
        logger.info("OptionsBacktest", "Backtest completed successfully")
        
    except FileNotFoundError as e:
        logger.error("OptionsBacktest", f"File not found: {e}")
        print(f"\n❌ Error: {e}")
        print("\nPlease ensure the data file exists at the specified path.")
        
    except Exception as e:
        logger.error("OptionsBacktest", f"Backtest failed: {e}")
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()


# Made with Bob