#!/usr/bin/env python3
"""
Enhanced options backtest script with comprehensive reporting.

Runs backtest and generates:
- Equity curve
- Performance metrics
- Trade analysis
- QuantStats reports (if available)
- Visualizations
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
from src.reporting.report_service import BacktestReportService


def main():
    """Run enhanced options backtest with comprehensive reporting."""
    
    # Initialize logger
    logger = StructuredLogger("EnhancedBacktest", "logs/enhanced_backtest.log")
    logger.info("EnhancedBacktest", "Starting enhanced options backtest")
    
    print("\n" + "="*70)
    print("ENHANCED OPTIONS SPREAD BACKTEST WITH REPORTING")
    print("="*70)
    print("\nStrategy: DEMA/EMA Crossover → Bull Put Spreads")
    print("Underlying: NIFTY 50")
    print("Reporting: Equity Curve + QuantStats + Trade Analysis")
    print("="*70 + "\n")
    
    # Create strategy configuration
    config = StrategyConfig()
    config.set("dema_period", 10)
    config.set("ema_period", 21)
    config.set("trend_filter_period", 50)
    config.set("use_trend_filter", True)
    config.set("min_crossover_strength", 0.1)
    
    # Create strategy
    strategy = DEMACrossoverStrategy(
        security_ids=["NIFTY 50"],
        config=config,
        logger=logger
    )
    
    # Initialize services
    backtest_service = OptionsBacktestService(logger)
    report_service = BacktestReportService(logger)
    
    # Define backtest parameters
    security_id = "NIFTY 50"
    start_date = datetime(2023, 1, 1)
    end_date = datetime(2024, 12, 31)
    data_file = "data/historical/NIFTY_synthetic_300days.csv"
    
    # Check if data file exists
    if not Path(data_file).exists():
        print(f"❌ Data file not found: {data_file}\n")
        print("Please create a CSV file with NIFTY historical data:")
        print("Format: timestamp,open,high,low,close,volume")
        print("\nExample:")
        print("2024-01-01,21500.00,21600.00,21450.00,21550.00,1000000")
        print("2024-01-02,21550.00,21650.00,21500.00,21600.00,1100000")
        print("\nYou can download NIFTY data from NSE or use any market data provider.")
        return
    
    try:
        print(f"📊 Loading data from: {data_file}")
        print(f"📅 Period: {start_date.date()} to {end_date.date()}")
        print(f"💰 Initial Capital: ₹100,000\n")
        
        # Run backtest
        print("🔄 Running backtest...")
        results, engine = backtest_service.run_backtest(
            strategy=strategy,
            security_id=security_id,
            start_date=start_date,
            end_date=end_date,
            data_file=data_file,
            timeframe=TimeFrame.DAY,
            otm_distance=50,
            hedge_distance=100,
            profit_target_pct=0.5,
            stop_loss_pct=2.0
        )
        
        print("✅ Backtest completed\n")
        
        # Generate comprehensive reports
        print("📈 Generating comprehensive reports...")
        enhanced_results = report_service.generate_full_report(
            backtest_results=results,
            engine=engine,
            output_dir="reports/latest",
            initial_capital=100000.0,
            generate_html=True,
            generate_plots=True,
            save_json=True,
            save_csv=True
        )
        
        print("✅ Reports generated\n")
        
        # Print summary to console
        report_service.print_summary(
            enhanced_results=enhanced_results,
            show_trades=True
        )
        
        # Print file locations
        print("📁 Report Files Generated:")
        print("="*70)
        print("  reports/latest/backtest_results.json    - Full results")
        print("  reports/latest/trades.csv               - Trade details")
        print("  reports/latest/equity_curve.csv         - Equity over time")
        
        if report_service.quantstats.available:
            print("  reports/latest/quantstats_report.html   - QuantStats analysis")
            print("  reports/latest/plots/                   - Performance charts")
        else:
            print("\n⚠️  QuantStats not installed. Install for enhanced reports:")
            print("     pip install quantstats")
        
        print("="*70 + "\n")
        
        # Print next steps
        print("📋 Next Steps:")
        print("="*70)
        print("1. Review the generated reports in reports/latest/")
        print("2. Open quantstats_report.html in a browser for detailed analysis")
        print("3. Examine trades.csv for individual trade details")
        print("4. Analyze equity_curve.csv for portfolio growth")
        print("5. Adjust strategy parameters and re-run if needed")
        print("="*70 + "\n")
        
        logger.info("EnhancedBacktest", "Enhanced backtest completed successfully")
        
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
        print("\nPlease ensure the data file exists and is in the correct format.")
        logger.error("EnhancedBacktest", f"File not found: {e}")
        
    except Exception as e:
        print(f"❌ Error during backtest: {e}")
        logger.error("EnhancedBacktest", f"Backtest failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()


# Made with Bob