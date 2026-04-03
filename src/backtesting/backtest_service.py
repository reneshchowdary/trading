"""
Backtest service orchestrator.

High-level interface for running backtests with strategies.
"""
from datetime import datetime
from pathlib import Path
from typing import Optional
import json

from src.backtesting.data_types import DataLoadConfig, TimeFrame
from src.backtesting.data_loader import DataLoader
from src.backtesting.backtest_engine import BacktestEngine
from src.backtesting.metrics import MetricsCalculator, PerformanceMetrics
from src.strategy.base_strategy import BaseStrategy
from src.utils.logger import StructuredLogger


class BacktestService:
    """
    Main backtest service.
    
    Provides high-level interface for running strategy backtests.
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize backtest service.
        
        Args:
            logger: Structured logger
        """
        self.logger = logger
        self.module_name = "BacktestService"
        self.data_loader = DataLoader(logger)
        
        self.logger.info(self.module_name, "Backtest service initialized")
    
    def run_backtest(
        self,
        strategy: BaseStrategy,
        security_id: str,
        start_date: datetime,
        end_date: datetime,
        data_file: str,
        initial_capital: float = 100000.0,
        timeframe: TimeFrame = TimeFrame.DAY,
        position_size: int = 1,
        slippage_percent: float = 0.1,
        data_format: str = "csv"
    ) -> tuple[PerformanceMetrics, BacktestEngine]:
        """
        Run a complete backtest.
        
        Args:
            strategy: Strategy to backtest
            security_id: Security identifier
            start_date: Backtest start date
            end_date: Backtest end date
            data_file: Path to historical data file
            initial_capital: Starting capital
            timeframe: Data timeframe
            position_size: Position size
            slippage_percent: Simulated slippage
            data_format: Data file format (csv, json)
            
        Returns:
            Tuple of (metrics, engine)
        """
        self.logger.info(
            self.module_name,
            f"Starting backtest: {strategy.strategy_name} on {security_id}"
        )
        
        # Load historical data
        config = DataLoadConfig(
            security_id=security_id,
            start_date=start_date,
            end_date=end_date,
            timeframe=timeframe,
            source_file=data_file,
            source_format=data_format,
            validate_ohlc=True,
            validate_sequence=True,
            remove_invalid=True
        )
        
        self.logger.info(
            self.module_name,
            f"Loading historical data from {data_file}"
        )
        
        dataset = self.data_loader.load_data(config)
        
        if len(dataset) == 0:
            raise ValueError("No valid data loaded for backtest")
        
        self.logger.info(
            self.module_name,
            f"Loaded {len(dataset)} candles with {dataset.quality.validity_rate:.2f}% validity"
        )
        
        # Create backtest engine
        engine = BacktestEngine(
            strategy=strategy,
            dataset=dataset,
            initial_capital=initial_capital,
            logger=self.logger,
            position_size=position_size,
            slippage_percent=slippage_percent
        )
        
        # Run backtest
        metrics = engine.run()
        
        # Log summary
        self.logger.info(
            self.module_name,
            f"Backtest complete: {metrics.total_trades} trades, "
            f"₹{metrics.total_pnl:,.2f} P&L ({metrics.total_pnl_percent:.2f}%)"
        )
        
        return metrics, engine
    
    def save_results(
        self,
        engine: BacktestEngine,
        metrics: PerformanceMetrics,
        output_file: str
    ) -> None:
        """
        Save backtest results to file.
        
        Args:
            engine: Backtest engine with results
            metrics: Performance metrics
            output_file: Output file path
        """
        results = {
            "backtest_info": {
                "strategy": engine.strategy.strategy_name,
                "security": engine.dataset.security_id,
                "period": {
                    "start": engine.dataset.start_date.isoformat(),
                    "end": engine.dataset.end_date.isoformat()
                },
                "initial_capital": engine.initial_capital,
                "completed_at": datetime.now().isoformat()
            },
            "data_quality": engine.dataset.quality.to_dict(),
            "signals": {
                "total": len(engine.signals_generated),
                "by_action": self._count_signals_by_action(engine.signals_generated)
            },
            "metrics": metrics.to_dict(),
            "trades": [t.to_dict() for t in engine.get_trades()]
        }
        
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)
        
        self.logger.info(
            self.module_name,
            f"Results saved to {output_file}"
        )
    
    def _count_signals_by_action(self, signals) -> dict:
        """Count signals by action type."""
        from src.strategy.signal_types import SignalAction
        
        counts = {action.value: 0 for action in SignalAction}
        
        for signal in signals:
            counts[signal.action.value] += 1
        
        return counts
    
    def compare_strategies(
        self,
        strategies: list[BaseStrategy],
        security_id: str,
        start_date: datetime,
        end_date: datetime,
        data_file: str,
        initial_capital: float = 100000.0
    ) -> dict:
        """
        Compare multiple strategies on same data.
        
        Args:
            strategies: List of strategies to compare
            security_id: Security identifier
            start_date: Backtest start date
            end_date: Backtest end date
            data_file: Path to historical data file
            initial_capital: Starting capital
            
        Returns:
            Dictionary with comparison results
        """
        self.logger.info(
            self.module_name,
            f"Comparing {len(strategies)} strategies on {security_id}"
        )
        
        results = {}
        
        for strategy in strategies:
            try:
                metrics, engine = self.run_backtest(
                    strategy=strategy,
                    security_id=security_id,
                    start_date=start_date,
                    end_date=end_date,
                    data_file=data_file,
                    initial_capital=initial_capital
                )
                
                results[strategy.strategy_name] = {
                    "metrics": metrics.to_dict(),
                    "trades": len(engine.get_trades()),
                    "signals": len(engine.get_signals())
                }
                
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    f"Error backtesting {strategy.strategy_name}: {e}"
                )
                results[strategy.strategy_name] = {"error": str(e)}
        
        return results

# Made with Bob
