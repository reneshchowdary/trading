"""
Reporting service for backtest analysis.

Orchestrates the generation of comprehensive backtest reports using
the results adapter and QuantStats integration.
"""
import json
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime
import pandas as pd
from src.backtesting.options_backtest_engine import OptionsBacktestEngine
from src.reporting.results_adapter import BacktestResultsAdapter
from src.reporting.quantstats_integration import QuantStatsReporter
from src.utils.logger import StructuredLogger


class BacktestReportService:
    """
    Service for generating comprehensive backtest reports.
    
    Coordinates:
    - Results adaptation from backtest engine
    - Equity curve generation
    - Performance metrics calculation
    - QuantStats report generation
    - Export to various formats
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize report service.
        
        Args:
            logger: Structured logger
        """
        self.logger = logger
        self.module_name = "ReportService"
        
        # Initialize components
        self.adapter = BacktestResultsAdapter(logger)
        self.quantstats = QuantStatsReporter(logger)
        
        self.logger.info(
            self.module_name,
            "Backtest report service initialized"
        )
    
    def generate_full_report(
        self,
        backtest_results: Dict[str, Any],
        engine: OptionsBacktestEngine,
        output_dir: str = "reports",
        initial_capital: float = 100000.0,
        generate_html: bool = True,
        generate_plots: bool = True,
        save_json: bool = True,
        save_csv: bool = True
    ) -> Dict[str, Any]:
        """
        Generate comprehensive backtest report.
        
        Args:
            backtest_results: Results from backtest engine
            engine: Backtest engine instance
            output_dir: Directory for report outputs
            initial_capital: Starting capital
            generate_html: Generate QuantStats HTML report
            generate_plots: Generate individual plots
            save_json: Save results to JSON
            save_csv: Save trades to CSV
            
        Returns:
            Enhanced results dictionary
        """
        self.logger.info(
            self.module_name,
            f"Generating full backtest report in: {output_dir}"
        )
        
        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Get trades from engine
        trades = engine.get_trades()
        
        self.logger.info(
            self.module_name,
            f"Processing {len(trades)} completed trades"
        )
        
        # Generate equity curve
        equity_curve = self.adapter.create_equity_curve(
            trades=trades,
            initial_capital=initial_capital,
            start_date=engine.dataset.start_date,
            end_date=engine.dataset.end_date
        )
        
        # Generate returns
        returns = self.adapter.create_returns_series(equity_curve)
        
        # Create trades DataFrame
        trades_df = self.adapter.create_trades_dataframe(trades)
        
        # Calculate performance metrics
        performance_metrics = self.adapter.calculate_performance_metrics(
            equity_curve=equity_curve,
            returns=returns,
            trades_df=trades_df
        )
        
        # Export to comprehensive dictionary
        enhanced_results = self.adapter.export_to_dict(
            backtest_results=backtest_results,
            equity_curve=equity_curve,
            returns=returns,
            trades_df=trades_df,
            performance_metrics=performance_metrics
        )
        
        # Save JSON report
        if save_json:
            json_path = output_path / "backtest_results.json"
            self._save_json_report(enhanced_results, str(json_path))
        
        # Save trades CSV
        if save_csv and len(trades_df) > 0:
            csv_path = output_path / "trades.csv"
            self._save_trades_csv(trades_df, str(csv_path))
        
        # Generate QuantStats reports if available
        if self.quantstats.available and len(returns) > 1:
            # HTML report
            if generate_html:
                html_path = output_path / "quantstats_report.html"
                self.quantstats.generate_html_report(
                    returns=returns,
                    output_path=str(html_path),
                    title=f"{backtest_results.get('backtest_info', {}).get('strategy', 'Strategy')} Performance"
                )
            
            # Individual plots
            if generate_plots:
                plots_dir = output_path / "plots"
                self.quantstats.save_plots(
                    returns=returns,
                    output_dir=str(plots_dir)
                )
            
            # Calculate QuantStats metrics
            qs_metrics = self.quantstats.generate_metrics(returns)
            enhanced_results['quantstats_metrics'] = qs_metrics
        
        # Save equity curve
        equity_csv_path = output_path / "equity_curve.csv"
        self._save_equity_curve(equity_curve, str(equity_csv_path))
        
        self.logger.info(
            self.module_name,
            f"Full report generated successfully in: {output_dir}"
        )
        
        return enhanced_results
    
    def print_summary(
        self,
        enhanced_results: Dict[str, Any],
        show_trades: bool = False
    ):
        """
        Print report summary to console.
        
        Args:
            enhanced_results: Enhanced results dictionary
            show_trades: Show individual trade details
        """
        print("\n" + "="*70)
        print("BACKTEST REPORT SUMMARY")
        print("="*70)
        
        # Backtest info
        info = enhanced_results.get('backtest_info', {})
        print(f"\nStrategy: {info.get('strategy', 'N/A')}")
        print(f"Security: {info.get('security', 'N/A')}")
        period = info.get('period', {})
        print(f"Period: {period.get('start', 'N/A')} to {period.get('end', 'N/A')}")
        print(f"Total Candles: {info.get('total_candles', 0)}")
        
        # Signals
        signals = enhanced_results.get('signals', {})
        print(f"\nSignals Generated: {signals.get('total', 0)}")
        by_action = signals.get('by_action', {})
        for action, count in by_action.items():
            print(f"  {action}: {count}")
        
        # Spreads
        spreads = enhanced_results.get('spreads', {})
        print(f"\nSpreads Constructed: {spreads.get('constructed', 0)}")
        print(f"Spreads Traded: {spreads.get('traded', 0)}")
        
        # Performance metrics
        metrics = enhanced_results.get('enhanced_metrics', {})
        if metrics:
            print("\n" + "-"*70)
            print("PERFORMANCE METRICS")
            print("-"*70)
            
            print(f"\nCapital:")
            print(f"  Initial: ₹{metrics.get('initial_capital', 0):,.2f}")
            print(f"  Final: ₹{metrics.get('final_capital', 0):,.2f}")
            print(f"  Total Return: {metrics.get('total_return_pct', 0):.2f}%")
            
            print(f"\nRisk Metrics:")
            print(f"  Sharpe Ratio: {metrics.get('sharpe_ratio', 0):.2f}")
            print(f"  Max Drawdown: {metrics.get('max_drawdown_pct', 0):.2f}%")
            print(f"  Volatility: {metrics.get('std_return', 0):.4f}")
            
            print(f"\nTrade Statistics:")
            print(f"  Total Trades: {metrics.get('total_trades', 0)}")
            print(f"  Winning Trades: {metrics.get('winning_trades', 0)}")
            print(f"  Losing Trades: {metrics.get('losing_trades', 0)}")
            print(f"  Win Rate: {metrics.get('win_rate', 0):.2f}%")
            print(f"  Profit Factor: {metrics.get('profit_factor', 0):.2f}")
            
            print(f"\nP&L:")
            print(f"  Average Win: ₹{metrics.get('avg_win', 0):.2f}")
            print(f"  Average Loss: ₹{metrics.get('avg_loss', 0):.2f}")
            print(f"  Largest Win: ₹{metrics.get('largest_win', 0):.2f}")
            print(f"  Largest Loss: ₹{metrics.get('largest_loss', 0):.2f}")
            print(f"  Average Trade P&L: ₹{metrics.get('avg_trade_pnl', 0):.2f}")
        
        # Individual trades
        if show_trades:
            trades = enhanced_results.get('trades', [])
            if trades:
                print("\n" + "-"*70)
                print("TRADE DETAILS")
                print("-"*70)
                for trade in trades:
                    print(f"\nTrade #{trade.get('trade_number', 0)}:")
                    print(f"  Entry: {trade.get('entry_time', 'N/A')} @ ₹{trade.get('entry_credit', 0):.2f}")
                    print(f"  Exit: {trade.get('exit_time', 'N/A')} @ ₹{trade.get('exit_debit', 0):.2f}")
                    print(f"  P&L: ₹{trade.get('pnl', 0):.2f} ({trade.get('pnl_percent', 0):.2f}%)")
                    print(f"  Reason: {trade.get('exit_reason', 'N/A')}")
                    print(f"  Days Held: {trade.get('days_held', 0)}")
        
        print("\n" + "="*70 + "\n")
    
    def _save_json_report(self, results: Dict[str, Any], path: str):
        """Save results to JSON file."""
        try:
            with open(path, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            self.logger.info(
                self.module_name,
                f"JSON report saved: {path}"
            )
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to save JSON report: {e}"
            )
    
    def _save_trades_csv(self, trades_df: pd.DataFrame, path: str):
        """Save trades to CSV file."""
        try:
            trades_df.to_csv(path, index=False)
            self.logger.info(
                self.module_name,
                f"Trades CSV saved: {path}"
            )
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to save trades CSV: {e}"
            )
    
    def _save_equity_curve(self, equity_curve: pd.Series, path: str):
        """Save equity curve to CSV file."""
        try:
            equity_curve.to_csv(path, header=True)
            self.logger.info(
                self.module_name,
                f"Equity curve saved: {path}"
            )
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to save equity curve: {e}"
            )


# Made with Bob