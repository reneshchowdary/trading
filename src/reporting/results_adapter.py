"""
Results adapter for backtest integration.

Converts existing options backtest results into formats suitable for
QuantStats analysis and visualization tools.

This is a thin adapter layer that preserves the existing backtest engine
as the source of truth.
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import pandas as pd
import numpy as np
from src.backtesting.options_spread_simulator import SimulatedSpreadTrade
from src.utils.logger import StructuredLogger


class BacktestResultsAdapter:
    """
    Adapter for converting backtest results to analysis-ready formats.
    
    Does NOT reimplement strategy or simulation logic.
    Only transforms existing results for reporting.
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize results adapter.
        
        Args:
            logger: Structured logger
        """
        self.logger = logger
        self.module_name = "ResultsAdapter"
        
        self.logger.info(
            self.module_name,
            "Results adapter initialized"
        )
    
    def create_equity_curve(
        self,
        trades: List[SimulatedSpreadTrade],
        initial_capital: float = 100000.0,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> pd.Series:
        """
        Generate equity curve from completed trades.
        
        Args:
            trades: List of completed trades
            initial_capital: Starting capital
            start_date: Backtest start date
            end_date: Backtest end date
            
        Returns:
            Pandas Series with datetime index and equity values
        """
        self.logger.info(
            self.module_name,
            f"Generating equity curve from {len(trades)} trades"
        )
        
        if not trades:
            self.logger.warning(
                self.module_name,
                "No trades to generate equity curve"
            )
            # Return flat equity curve
            if start_date and end_date:
                dates = pd.date_range(start_date, end_date, freq='D')
                return pd.Series(initial_capital, index=dates, name='equity')
            else:
                return pd.Series([initial_capital], index=[datetime.now()], name='equity')
        
        # Build equity curve from trade exits
        equity_points = []
        current_equity = initial_capital
        
        # Add starting point
        first_trade_date = trades[0].entry_time
        if start_date and start_date < first_trade_date:
            equity_points.append({
                'timestamp': start_date,
                'equity': current_equity
            })
        
        equity_points.append({
            'timestamp': first_trade_date,
            'equity': current_equity
        })
        
        # Process each trade
        for trade in trades:
            if trade.realized_pnl is not None:
                current_equity += trade.realized_pnl
                equity_points.append({
                    'timestamp': trade.exit_time,
                    'equity': current_equity
                })
        
        # Add ending point if specified
        if end_date and equity_points[-1]['timestamp'] < end_date:
            equity_points.append({
                'timestamp': end_date,
                'equity': current_equity
            })
        
        # Convert to pandas Series
        df = pd.DataFrame(equity_points)
        equity_series = pd.Series(
            df['equity'].values,
            index=pd.DatetimeIndex(df['timestamp']),
            name='equity'
        )
        
        self.logger.info(
            self.module_name,
            f"Equity curve generated: {len(equity_series)} points, "
            f"Final equity: ₹{current_equity:.2f}"
        )
        
        return equity_series
    
    def create_returns_series(
        self,
        equity_curve: pd.Series
    ) -> pd.Series:
        """
        Calculate returns from equity curve.
        
        Args:
            equity_curve: Equity curve series
            
        Returns:
            Returns series (percentage)
        """
        self.logger.info(
            self.module_name,
            "Calculating returns from equity curve"
        )
        
        if len(equity_curve) < 2:
            self.logger.warning(
                self.module_name,
                "Insufficient data for returns calculation"
            )
            return pd.Series([], dtype=float)
        
        # Calculate percentage returns
        returns = equity_curve.pct_change().fillna(0)
        returns.name = 'returns'
        
        self.logger.info(
            self.module_name,
            f"Returns calculated: {len(returns)} periods"
        )
        
        return returns
    
    def create_trades_dataframe(
        self,
        trades: List[SimulatedSpreadTrade]
    ) -> pd.DataFrame:
        """
        Convert trades to pandas DataFrame for analysis.
        
        Args:
            trades: List of completed trades
            
        Returns:
            DataFrame with trade details
        """
        self.logger.info(
            self.module_name,
            f"Converting {len(trades)} trades to DataFrame"
        )
        
        if not trades:
            return pd.DataFrame()
        
        trade_records = []
        for i, trade in enumerate(trades, 1):
            record = {
                'trade_number': i,
                'entry_time': trade.entry_time,
                'exit_time': trade.exit_time,
                'entry_credit': trade.entry_credit,
                'exit_debit': trade.exit_debit,
                'entry_spot': trade.entry_spot_price,
                'exit_spot': trade.exit_spot_price,
                'pnl': trade.realized_pnl,
                'pnl_percent': trade.get_pnl_percent(),
                'exit_reason': trade.exit_reason,
                'spread_type': trade.spread.spread_type.value,
                'direction': trade.spread.direction.value,
                'short_strike': trade.spread.short_leg.strike,
                'long_strike': trade.spread.long_leg.strike,
                'expiry': trade.spread.short_leg.expiry,  # Use short_leg.expiry
                'days_held': (trade.exit_time - trade.entry_time).days if trade.exit_time else None
            }
            trade_records.append(record)
        
        df = pd.DataFrame(trade_records)
        
        self.logger.info(
            self.module_name,
            f"Trades DataFrame created: {len(df)} rows, {len(df.columns)} columns"
        )
        
        return df
    
    def calculate_performance_metrics(
        self,
        equity_curve: pd.Series,
        returns: pd.Series,
        trades_df: pd.DataFrame,
        risk_free_rate: float = 0.05
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive performance metrics.
        
        Args:
            equity_curve: Equity curve series
            returns: Returns series
            trades_df: Trades DataFrame
            risk_free_rate: Annual risk-free rate (default 5%)
            
        Returns:
            Dictionary of performance metrics
        """
        self.logger.info(
            self.module_name,
            "Calculating performance metrics"
        )
        
        metrics = {}
        
        # Basic metrics
        if len(equity_curve) > 0:
            metrics['initial_capital'] = equity_curve.iloc[0]
            metrics['final_capital'] = equity_curve.iloc[-1]
            metrics['total_return'] = (
                (equity_curve.iloc[-1] - equity_curve.iloc[0]) / equity_curve.iloc[0]
            )
            metrics['total_return_pct'] = metrics['total_return'] * 100
        
        # Returns-based metrics
        if len(returns) > 0:
            metrics['mean_return'] = returns.mean()
            metrics['std_return'] = returns.std()
            metrics['sharpe_ratio'] = (
                (returns.mean() - risk_free_rate / 252) / returns.std() * np.sqrt(252)
                if returns.std() > 0 else 0
            )
            
            # Drawdown
            cumulative = (1 + returns).cumprod()
            running_max = cumulative.expanding().max()
            drawdown = (cumulative - running_max) / running_max
            metrics['max_drawdown'] = drawdown.min()
            metrics['max_drawdown_pct'] = metrics['max_drawdown'] * 100
        
        # Trade-based metrics
        if len(trades_df) > 0:
            metrics['total_trades'] = len(trades_df)
            metrics['winning_trades'] = len(trades_df[trades_df['pnl'] > 0])
            metrics['losing_trades'] = len(trades_df[trades_df['pnl'] < 0])
            metrics['win_rate'] = (
                metrics['winning_trades'] / metrics['total_trades'] * 100
                if metrics['total_trades'] > 0 else 0
            )
            
            metrics['avg_win'] = trades_df[trades_df['pnl'] > 0]['pnl'].mean() if metrics['winning_trades'] > 0 else 0
            metrics['avg_loss'] = trades_df[trades_df['pnl'] < 0]['pnl'].mean() if metrics['losing_trades'] > 0 else 0
            metrics['largest_win'] = trades_df['pnl'].max()
            metrics['largest_loss'] = trades_df['pnl'].min()
            
            metrics['profit_factor'] = (
                abs(trades_df[trades_df['pnl'] > 0]['pnl'].sum() / 
                    trades_df[trades_df['pnl'] < 0]['pnl'].sum())
                if metrics['losing_trades'] > 0 and trades_df[trades_df['pnl'] < 0]['pnl'].sum() != 0
                else float('inf') if metrics['winning_trades'] > 0 else 0
            )
            
            metrics['avg_trade_pnl'] = trades_df['pnl'].mean()
            metrics['avg_days_held'] = trades_df['days_held'].mean() if 'days_held' in trades_df else 0
        
        self.logger.info(
            self.module_name,
            f"Performance metrics calculated: {len(metrics)} metrics"
        )
        
        return metrics
    
    def export_to_dict(
        self,
        backtest_results: Dict[str, Any],
        equity_curve: pd.Series,
        returns: pd.Series,
        trades_df: pd.DataFrame,
        performance_metrics: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Export all results to a comprehensive dictionary.
        
        Args:
            backtest_results: Original backtest results
            equity_curve: Equity curve series
            returns: Returns series
            trades_df: Trades DataFrame
            performance_metrics: Performance metrics
            
        Returns:
            Comprehensive results dictionary
        """
        self.logger.info(
            self.module_name,
            "Exporting results to dictionary"
        )
        
        # Convert timestamps safely
        equity_timestamps = []
        for ts in equity_curve.index:
            if hasattr(ts, 'strftime'):
                equity_timestamps.append(ts.strftime('%Y-%m-%d %H:%M:%S'))  # type: ignore
            else:
                equity_timestamps.append(str(ts))
        
        returns_timestamps = []
        for ts in returns.index:
            if hasattr(ts, 'strftime'):
                returns_timestamps.append(ts.strftime('%Y-%m-%d %H:%M:%S'))  # type: ignore
            else:
                returns_timestamps.append(str(ts))
        
        export = {
            'backtest_info': backtest_results.get('backtest_info', {}),
            'signals': backtest_results.get('signals', {}),
            'spreads': backtest_results.get('spreads', {}),
            'original_performance': backtest_results.get('performance', {}),
            'enhanced_metrics': performance_metrics,
            'equity_curve': {
                'timestamps': equity_timestamps,
                'values': equity_curve.tolist()
            },
            'returns': {
                'timestamps': returns_timestamps,
                'values': returns.tolist()
            },
            'trades': trades_df.to_dict('records') if len(trades_df) > 0 else []
        }
        
        self.logger.info(
            self.module_name,
            "Results exported successfully"
        )
        
        return export


# Made with Bob