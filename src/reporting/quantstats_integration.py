"""
QuantStats integration for backtest reporting.

Generates professional performance reports using QuantStats library.
"""
from typing import Optional, Dict, Any
from pathlib import Path
import pandas as pd
from src.utils.logger import StructuredLogger


class QuantStatsReporter:
    """
    QuantStats integration for generating performance reports.
    
    Wraps QuantStats functionality to generate tear sheets and metrics
    from backtest results.
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize QuantStats reporter.
        
        Args:
            logger: Structured logger
        """
        self.logger = logger
        self.module_name = "QuantStatsReporter"
        
        # Check if quantstats is available
        try:
            import quantstats as qs
            self.qs = qs
            self.available = True
            self.logger.info(
                self.module_name,
                "QuantStats integration initialized"
            )
        except ImportError:
            self.qs = None
            self.available = False
            self.logger.warning(
                self.module_name,
                "QuantStats not installed. Install with: pip install quantstats"
            )
    
    def generate_html_report(
        self,
        returns: pd.Series,
        output_path: str,
        benchmark: Optional[pd.Series] = None,
        title: str = "Strategy Performance Report"
    ) -> bool:
        """
        Generate HTML tear sheet report.
        
        Args:
            returns: Returns series
            output_path: Path to save HTML report
            benchmark: Optional benchmark returns
            title: Report title
            
        Returns:
            True if successful, False otherwise
        """
        if not self.available:
            self.logger.error(
                self.module_name,
                "QuantStats not available. Cannot generate report."
            )
            return False
        
        self.logger.info(
            self.module_name,
            f"Generating HTML report: {output_path}"
        )
        
        try:
            # Ensure output directory exists
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Generate report
            if benchmark is not None:
                self.qs.reports.html(
                    returns,
                    benchmark=benchmark,
                    output=output_path,
                    title=title
                )
            else:
                self.qs.reports.html(
                    returns,
                    output=output_path,
                    title=title
                )
            
            self.logger.info(
                self.module_name,
                f"HTML report generated successfully: {output_path}"
            )
            return True
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to generate HTML report: {e}"
            )
            return False
    
    def generate_metrics(
        self,
        returns: pd.Series,
        benchmark: Optional[pd.Series] = None
    ) -> Dict[str, Any]:
        """
        Calculate QuantStats metrics.
        
        Args:
            returns: Returns series
            benchmark: Optional benchmark returns
            
        Returns:
            Dictionary of metrics
        """
        if not self.available:
            self.logger.error(
                self.module_name,
                "QuantStats not available. Cannot calculate metrics."
            )
            return {}
        
        self.logger.info(
            self.module_name,
            "Calculating QuantStats metrics"
        )
        
        try:
            metrics = {}
            
            # Basic metrics
            metrics['sharpe'] = self.qs.stats.sharpe(returns)
            metrics['sortino'] = self.qs.stats.sortino(returns)
            metrics['max_drawdown'] = self.qs.stats.max_drawdown(returns)
            metrics['calmar'] = self.qs.stats.calmar(returns)
            metrics['volatility'] = self.qs.stats.volatility(returns)
            metrics['var'] = self.qs.stats.var(returns)
            metrics['cvar'] = self.qs.stats.cvar(returns)
            
            # Returns metrics
            metrics['total_return'] = self.qs.stats.comp(returns)
            metrics['cagr'] = self.qs.stats.cagr(returns)
            metrics['avg_return'] = self.qs.stats.avg_return(returns)
            metrics['avg_win'] = self.qs.stats.avg_win(returns)
            metrics['avg_loss'] = self.qs.stats.avg_loss(returns)
            
            # Win/loss metrics
            metrics['win_rate'] = self.qs.stats.win_rate(returns)
            metrics['profit_factor'] = self.qs.stats.profit_factor(returns)
            metrics['profit_ratio'] = self.qs.stats.profit_ratio(returns)
            
            # Drawdown metrics
            metrics['avg_drawdown'] = self.qs.stats.avg_drawdown(returns)
            metrics['avg_drawdown_days'] = self.qs.stats.avg_drawdown_days(returns)
            
            # Risk metrics
            metrics['skew'] = self.qs.stats.skew(returns)
            metrics['kurtosis'] = self.qs.stats.kurtosis(returns)
            
            # Benchmark comparison if provided
            if benchmark is not None:
                metrics['alpha'] = self.qs.stats.alpha(returns, benchmark)
                metrics['beta'] = self.qs.stats.beta(returns, benchmark)
                metrics['information_ratio'] = self.qs.stats.information_ratio(returns, benchmark)
            
            self.logger.info(
                self.module_name,
                f"Calculated {len(metrics)} QuantStats metrics"
            )
            
            return metrics
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to calculate metrics: {e}"
            )
            return {}
    
    def save_plots(
        self,
        returns: pd.Series,
        output_dir: str,
        benchmark: Optional[pd.Series] = None
    ) -> bool:
        """
        Save individual performance plots.
        
        Args:
            returns: Returns series
            output_dir: Directory to save plots
            benchmark: Optional benchmark returns
            
        Returns:
            True if successful, False otherwise
        """
        if not self.available:
            self.logger.error(
                self.module_name,
                "QuantStats not available. Cannot generate plots."
            )
            return False
        
        self.logger.info(
            self.module_name,
            f"Generating plots in: {output_dir}"
        )
        
        try:
            # Ensure output directory exists
            Path(output_dir).mkdir(parents=True, exist_ok=True)
            
            # Generate plots
            plots = [
                ('returns', lambda: self.qs.plots.returns(returns, savefig=f"{output_dir}/returns.png")),
                ('log_returns', lambda: self.qs.plots.log_returns(returns, savefig=f"{output_dir}/log_returns.png")),
                ('yearly_returns', lambda: self.qs.plots.yearly_returns(returns, savefig=f"{output_dir}/yearly_returns.png")),
                ('monthly_heatmap', lambda: self.qs.plots.monthly_heatmap(returns, savefig=f"{output_dir}/monthly_heatmap.png")),
                ('drawdown', lambda: self.qs.plots.drawdown(returns, savefig=f"{output_dir}/drawdown.png")),
                ('drawdowns_periods', lambda: self.qs.plots.drawdowns_periods(returns, savefig=f"{output_dir}/drawdowns_periods.png")),
                ('daily_returns', lambda: self.qs.plots.daily_returns(returns, savefig=f"{output_dir}/daily_returns.png")),
                ('distribution', lambda: self.qs.plots.distribution(returns, savefig=f"{output_dir}/distribution.png")),
            ]
            
            generated = 0
            for plot_name, plot_func in plots:
                try:
                    plot_func()
                    generated += 1
                    self.logger.info(
                        self.module_name,
                        f"Generated plot: {plot_name}"
                    )
                except Exception as e:
                    self.logger.warning(
                        self.module_name,
                        f"Failed to generate {plot_name} plot: {e}"
                    )
            
            self.logger.info(
                self.module_name,
                f"Generated {generated}/{len(plots)} plots successfully"
            )
            
            return generated > 0
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to generate plots: {e}"
            )
            return False
    
    def print_metrics_summary(
        self,
        returns: pd.Series,
        benchmark: Optional[pd.Series] = None
    ):
        """
        Print metrics summary to console.
        
        Args:
            returns: Returns series
            benchmark: Optional benchmark returns
        """
        if not self.available:
            self.logger.error(
                self.module_name,
                "QuantStats not available. Cannot print metrics."
            )
            return
        
        try:
            print("\n" + "="*70)
            print("QUANTSTATS PERFORMANCE METRICS")
            print("="*70 + "\n")
            
            self.qs.reports.metrics(returns, benchmark=benchmark, mode='full')
            
            print("\n" + "="*70 + "\n")
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to print metrics: {e}"
            )


# Made with Bob