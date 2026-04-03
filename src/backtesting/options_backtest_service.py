"""
Options backtest service.

High-level interface for running options spread backtests.
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
from src.strategy.base_strategy import BaseStrategy
from src.options.trade_service import OptionsTradeService
from src.backtesting.data_loader import DataLoader
from src.backtesting.data_types import DataLoadConfig, TimeFrame
from src.backtesting.options_backtest_engine import OptionsBacktestEngine
from src.reporting.html_report_generator import HTMLReportGenerator
from src.utils.logger import StructuredLogger


class OptionsBacktestService:
    """
    High-level service for options spread backtesting.
    
    Simplifies the process of running backtests with options strategies.
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize backtest service.
        
        Args:
            logger: Structured logger
        """
        self.logger = logger
        self.module_name = "OptionsBacktestService"
        self.data_loader = DataLoader(logger)
        
        self.logger.info(
            self.module_name,
            "Options backtest service initialized"
        )
    
    def run_backtest(
        self,
        strategy: BaseStrategy,
        security_id: str,
        start_date: datetime,
        end_date: datetime,
        data_file: str,
        timeframe: TimeFrame = TimeFrame.DAY,
        otm_distance: int = 50,
        hedge_distance: int = 100,
        profit_target_pct: float = 0.5,
        stop_loss_pct: float = 2.0,
        initial_capital: float = 500000.0,
        risk_per_trade_pct: float = 2.0,
        lot_size: int = 50
    ) -> tuple[dict, OptionsBacktestEngine]:
        """
        Run options spread backtest.
        
        Args:
            strategy: Trading strategy
            security_id: Security identifier
            start_date: Backtest start date
            end_date: Backtest end date
            data_file: Path to historical data file
            timeframe: Data timeframe (default: DAY)
            otm_distance: Distance from ATM for short strike (default: 50)
            hedge_distance: Distance between strikes (default: 100)
            profit_target_pct: Profit target % (default: 50%)
            stop_loss_pct: Stop loss % (default: 200%)
            initial_capital: Starting capital in INR (default: ₹5,00,000)
            risk_per_trade_pct: Risk per trade as % of capital (default: 2%)
            lot_size: NIFTY lot size (default: 50)
            
        Returns:
            (results_dict, engine) tuple
        """
        self.logger.info(
            self.module_name,
            f"Starting options backtest: {strategy.__class__.__name__} on {security_id}"
        )
        
        # Load historical data
        config = DataLoadConfig(
            security_id=security_id,
            start_date=start_date,
            end_date=end_date,
            timeframe=timeframe,
            source_file=data_file,
            source_format="csv",
            validate_ohlc=True,
            validate_sequence=True,
            remove_invalid=True,
            fill_missing=False
        )
        
        dataset = self.data_loader.load_data(config)
        
        self.logger.info(
            self.module_name,
            f"Loaded {len(dataset.candles)} candles "
            f"({dataset.quality.validity_rate:.2f}% valid)"
        )
        
        # Initialize options service
        options_service = OptionsTradeService(
            logger=self.logger,
            otm_distance=otm_distance,
            hedge_distance=hedge_distance,
            profit_target_pct=profit_target_pct,
            stop_loss_pct=stop_loss_pct
        )
        
        # Create backtest engine
        engine = OptionsBacktestEngine(
            strategy=strategy,
            options_service=options_service,
            dataset=dataset,
            logger=self.logger,
            initial_capital=initial_capital,
            risk_per_trade_pct=risk_per_trade_pct,
            lot_size=lot_size
        )
        
        # Run backtest
        results = engine.run()
        
        self.logger.info(
            self.module_name,
            f"Backtest complete: {results['performance']['total_trades']} trades, "
            f"₹{results['performance']['total_pnl']:.2f} P&L"
        )
        
        return results, engine
    
    def save_results(
        self,
        results: dict,
        output_file: str,
        generate_html: bool = True
    ):
        """
        Save backtest results to JSON file and optionally generate HTML report.
        
        Args:
            results: Backtest results dictionary
            output_file: Output file path
            generate_html: Whether to generate HTML report (default: True)
        """
        # Ensure output directory exists
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save to JSON
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        self.logger.info(
            self.module_name,
            f"Results saved to {output_file}"
        )
        
        # Generate HTML report
        if generate_html:
            html_file = output_file.replace('.json', '.html')
            try:
                generator = HTMLReportGenerator()
                generator.generate_report(results, html_file)
                self.logger.info(
                    self.module_name,
                    f"HTML report generated: {html_file}"
                )
                print(f"📊 HTML Report: {html_file}")
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    f"Failed to generate HTML report: {e}"
                )
    
    def print_summary(self, results: dict):
        """
        Print backtest summary to console.
        
        Args:
            results: Backtest results dictionary
        """
        print("\n" + "="*70)
        print("OPTIONS BACKTEST RESULTS")
        print("="*70)
        
        # Backtest info
        info = results['backtest_info']
        print(f"\nStrategy: {info['strategy']}")
        print(f"Security: {info['security']}")
        print(f"Period: {info['period']['start'][:10]} to {info['period']['end'][:10]}")
        print(f"Candles: {info['total_candles']}")
        
        # Data validation info
        timeframe = info.get('timeframe', 'unknown')
        data_source = info.get('data_source', 'unknown')
        is_synthetic = info.get('is_synthetic', False)
        
        print(f"\nData Validation:")
        print(f"  Timeframe: {timeframe}")
        print(f"  Data Source: {data_source}")
        if is_synthetic:
            print(f"  ⚠️  WARNING: Using SYNTHETIC data - not suitable for production validation")
        
        # Signals
        signals = results['signals']
        print(f"\nSignals Generated: {signals['total']}")
        for action, count in signals['by_action'].items():
            print(f"  {action}: {count}")
        
        # Spreads
        spreads = results['spreads']
        print(f"\nSpreads Constructed: {spreads['constructed']}")
        print(f"Spreads Traded: {spreads['traded']}")
        
        # Capital metrics
        capital = results['capital']
        print(f"\n{'='*70}")
        print("CAPITAL METRICS")
        print("="*70)
        print(f"\nInitial Capital: ₹{capital['initial_capital']:,.0f}")
        print(f"Final Capital: ₹{capital['final_capital']:,.0f}")
        print(f"Peak Capital: ₹{capital['peak_capital']:,.0f}")
        print(f"Total Return: {capital['total_return_pct']:.2f}%")
        print(f"Max Drawdown: {capital['max_drawdown_pct']:.2f}%")
        print(f"Risk per Trade: {capital['risk_per_trade_pct']:.1f}%")
        print(f"Lot Size: {capital['lot_size']}")
        
        # Performance
        perf = results['performance']
        print(f"\n{'='*70}")
        print("PERFORMANCE METRICS")
        print("="*70)
        print(f"\nTotal Trades: {perf['total_trades']}")
        print(f"Winning Trades: {perf['winning_trades']}")
        print(f"Losing Trades: {perf['losing_trades']}")
        print(f"Win Rate: {perf['win_rate']:.1f}%")
        
        print(f"\nTotal P&L: ₹{perf['total_pnl']:.2f}")
        print(f"Average P&L: ₹{perf['avg_pnl']:.2f}")
        print(f"Max Profit: ₹{perf['max_profit']:.2f}")
        print(f"Max Loss: ₹{perf['max_loss']:.2f}")
        
        # Trade details
        trades = results['trades']
        if trades:
            print(f"\n{'='*70}")
            print("RECENT TRADES (Last 5)")
            print("="*70)
            
            for trade in trades[-5:]:
                print(f"\nTrade #{trade['trade_number']}:")
                print(f"  Type: {trade['spread_type']} ({trade['direction']})")
                print(f"  Quantity: {trade['quantity']} lots")
                print(f"  Entry: {trade['entry_time'][:10]} @ ₹{trade['entry_credit']:.2f}/lot (spot: ₹{trade['entry_spot']:.2f})")
                if trade['exit_time']:
                    print(f"  Exit:  {trade['exit_time'][:10]} @ ₹{trade['exit_debit']:.2f}/lot (spot: ₹{trade['exit_spot']:.2f})")
                    print(f"  P&L:   ₹{trade['pnl']:.2f} ({trade['pnl_percent']:.1f}%)")
                    print(f"  Reason: {trade['exit_reason']}")
        
        print("\n" + "="*70 + "\n")


# Made with Bob