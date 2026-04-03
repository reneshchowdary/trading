"""
Performance metrics calculator for backtesting.

Calculates comprehensive trading performance metrics.
"""
from dataclasses import dataclass
from typing import List
import math

from src.backtesting.trade_simulator import SimulatedTrade, TradeStatus


@dataclass
class PerformanceMetrics:
    """
    Comprehensive performance metrics for backtest results.
    
    Contains all key metrics for evaluating strategy performance.
    """
    # Capital metrics
    initial_capital: float
    final_capital: float
    total_pnl: float
    total_pnl_percent: float
    
    # Trade metrics
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    
    # P&L metrics
    avg_win: float
    avg_loss: float
    largest_win: float
    largest_loss: float
    profit_factor: float
    
    # Risk metrics
    max_drawdown: float
    max_drawdown_percent: float
    sharpe_ratio: float
    
    # Duration metrics
    avg_trade_duration_seconds: float
    total_duration_seconds: float
    
    def to_dict(self) -> dict:
        """Convert to dictionary for reporting."""
        return {
            "capital": {
                "initial": self.initial_capital,
                "final": self.final_capital,
                "total_pnl": self.total_pnl,
                "total_pnl_percent": self.total_pnl_percent
            },
            "trades": {
                "total": self.total_trades,
                "winning": self.winning_trades,
                "losing": self.losing_trades,
                "win_rate": self.win_rate
            },
            "pnl": {
                "avg_win": self.avg_win,
                "avg_loss": self.avg_loss,
                "largest_win": self.largest_win,
                "largest_loss": self.largest_loss,
                "profit_factor": self.profit_factor
            },
            "risk": {
                "max_drawdown": self.max_drawdown,
                "max_drawdown_percent": self.max_drawdown_percent,
                "sharpe_ratio": self.sharpe_ratio
            },
            "duration": {
                "avg_trade_seconds": self.avg_trade_duration_seconds,
                "total_seconds": self.total_duration_seconds
            }
        }


class MetricsCalculator:
    """
    Calculates performance metrics from backtest results.
    
    Provides comprehensive analysis of trading performance.
    """
    
    @staticmethod
    def calculate_metrics(
        trades: List[SimulatedTrade],
        initial_capital: float,
        final_capital: float
    ) -> PerformanceMetrics:
        """
        Calculate comprehensive performance metrics.
        
        Args:
            trades: List of all trades
            initial_capital: Starting capital
            final_capital: Ending capital
            
        Returns:
            Performance metrics
        """
        # Filter closed trades
        closed_trades = [t for t in trades if t.status == TradeStatus.CLOSED]
        
        if not closed_trades:
            return MetricsCalculator._empty_metrics(initial_capital, final_capital)
        
        # Basic metrics
        total_trades = len(closed_trades)
        winning_trades = [t for t in closed_trades if t.pnl > 0]
        losing_trades = [t for t in closed_trades if t.pnl < 0]
        
        num_wins = len(winning_trades)
        num_losses = len(losing_trades)
        
        win_rate = (num_wins / total_trades * 100) if total_trades > 0 else 0.0
        
        # P&L metrics
        total_pnl = sum(t.pnl for t in closed_trades)
        total_pnl_percent = (total_pnl / initial_capital * 100) if initial_capital > 0 else 0.0
        
        avg_win = sum(t.pnl for t in winning_trades) / num_wins if num_wins > 0 else 0.0
        avg_loss = sum(t.pnl for t in losing_trades) / num_losses if num_losses > 0 else 0.0
        
        largest_win = max((t.pnl for t in winning_trades), default=0.0)
        largest_loss = min((t.pnl for t in losing_trades), default=0.0)
        
        # Profit factor
        gross_profit = sum(t.pnl for t in winning_trades)
        gross_loss = abs(sum(t.pnl for t in losing_trades))
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else 0.0
        
        # Drawdown
        max_dd, max_dd_pct = MetricsCalculator._calculate_drawdown(
            closed_trades,
            initial_capital
        )
        
        # Sharpe ratio
        sharpe = MetricsCalculator._calculate_sharpe_ratio(
            closed_trades,
            initial_capital
        )
        
        # Duration metrics
        durations = [d for d in (t.get_duration_seconds() for t in closed_trades) if d is not None]
        avg_duration = sum(durations) / len(durations) if durations else 0.0
        total_duration = sum(durations) if durations else 0.0
        
        return PerformanceMetrics(
            initial_capital=initial_capital,
            final_capital=final_capital,
            total_pnl=total_pnl,
            total_pnl_percent=total_pnl_percent,
            total_trades=total_trades,
            winning_trades=num_wins,
            losing_trades=num_losses,
            win_rate=win_rate,
            avg_win=avg_win,
            avg_loss=avg_loss,
            largest_win=largest_win,
            largest_loss=largest_loss,
            profit_factor=profit_factor,
            max_drawdown=max_dd,
            max_drawdown_percent=max_dd_pct,
            sharpe_ratio=sharpe,
            avg_trade_duration_seconds=avg_duration,
            total_duration_seconds=total_duration
        )
    
    @staticmethod
    def _empty_metrics(initial_capital: float, final_capital: float) -> PerformanceMetrics:
        """Return empty metrics when no trades."""
        return PerformanceMetrics(
            initial_capital=initial_capital,
            final_capital=final_capital,
            total_pnl=0.0,
            total_pnl_percent=0.0,
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0.0,
            avg_win=0.0,
            avg_loss=0.0,
            largest_win=0.0,
            largest_loss=0.0,
            profit_factor=0.0,
            max_drawdown=0.0,
            max_drawdown_percent=0.0,
            sharpe_ratio=0.0,
            avg_trade_duration_seconds=0.0,
            total_duration_seconds=0.0
        )
    
    @staticmethod
    def _calculate_drawdown(
        trades: List[SimulatedTrade],
        initial_capital: float
    ) -> tuple[float, float]:
        """
        Calculate maximum drawdown.
        
        Args:
            trades: List of closed trades
            initial_capital: Starting capital
            
        Returns:
            Tuple of (max_drawdown_amount, max_drawdown_percent)
        """
        if not trades:
            return 0.0, 0.0
        
        # Build equity curve
        equity = initial_capital
        peak = initial_capital
        max_dd = 0.0
        max_dd_pct = 0.0
        
        for trade in trades:
            equity += trade.pnl
            
            if equity > peak:
                peak = equity
            
            drawdown = peak - equity
            drawdown_pct = (drawdown / peak * 100) if peak > 0 else 0.0
            
            if drawdown > max_dd:
                max_dd = drawdown
                max_dd_pct = drawdown_pct
        
        return max_dd, max_dd_pct
    
    @staticmethod
    def _calculate_sharpe_ratio(
        trades: List[SimulatedTrade],
        initial_capital: float,
        risk_free_rate: float = 0.0
    ) -> float:
        """
        Calculate Sharpe ratio.
        
        Args:
            trades: List of closed trades
            initial_capital: Starting capital
            risk_free_rate: Risk-free rate (annualized)
            
        Returns:
            Sharpe ratio
        """
        if not trades or len(trades) < 2:
            return 0.0
        
        # Calculate returns
        returns = [t.pnl / initial_capital for t in trades]
        
        # Calculate mean and std dev
        mean_return = sum(returns) / len(returns)
        variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
        std_dev = math.sqrt(variance)
        
        if std_dev == 0:
            return 0.0
        
        # Sharpe ratio
        sharpe = (mean_return - risk_free_rate) / std_dev
        
        # Annualize (assuming daily trades for simplicity)
        sharpe_annualized = sharpe * math.sqrt(252)
        
        return sharpe_annualized
    
    @staticmethod
    def print_metrics(metrics: PerformanceMetrics) -> None:
        """
        Print metrics in human-readable format.
        
        Args:
            metrics: Performance metrics to print
        """
        print("\n" + "="*60)
        print("BACKTEST PERFORMANCE METRICS")
        print("="*60)
        
        print("\n📊 CAPITAL")
        print(f"  Initial Capital:     ₹{metrics.initial_capital:>12,.2f}")
        print(f"  Final Capital:       ₹{metrics.final_capital:>12,.2f}")
        print(f"  Total P&L:           ₹{metrics.total_pnl:>12,.2f}")
        print(f"  Total P&L %:          {metrics.total_pnl_percent:>12.2f}%")
        
        print("\n📈 TRADES")
        print(f"  Total Trades:         {metrics.total_trades:>12}")
        print(f"  Winning Trades:       {metrics.winning_trades:>12}")
        print(f"  Losing Trades:        {metrics.losing_trades:>12}")
        print(f"  Win Rate:             {metrics.win_rate:>12.2f}%")
        
        print("\n💰 PROFIT & LOSS")
        print(f"  Average Win:         ₹{metrics.avg_win:>12,.2f}")
        print(f"  Average Loss:        ₹{metrics.avg_loss:>12,.2f}")
        print(f"  Largest Win:         ₹{metrics.largest_win:>12,.2f}")
        print(f"  Largest Loss:        ₹{metrics.largest_loss:>12,.2f}")
        print(f"  Profit Factor:        {metrics.profit_factor:>12.2f}")
        
        print("\n⚠️  RISK")
        print(f"  Max Drawdown:        ₹{metrics.max_drawdown:>12,.2f}")
        print(f"  Max Drawdown %:       {metrics.max_drawdown_percent:>12.2f}%")
        print(f"  Sharpe Ratio:         {metrics.sharpe_ratio:>12.2f}")
        
        print("\n⏱️  DURATION")
        print(f"  Avg Trade Duration:   {metrics.avg_trade_duration_seconds/60:>12.1f} min")
        print(f"  Total Duration:       {metrics.total_duration_seconds/3600:>12.1f} hours")
        
        print("\n" + "="*60 + "\n")

# Made with Bob
