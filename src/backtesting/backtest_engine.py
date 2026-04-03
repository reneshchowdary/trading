"""
Backtest engine for strategy replay.

Orchestrates historical data replay through strategies and simulates execution.
"""
from datetime import datetime
from typing import Optional, List

from src.backtesting.data_types import HistoricalDataset, HistoricalCandle
from src.backtesting.trade_simulator import TradeSimulator, SimulatedTrade
from src.backtesting.metrics import MetricsCalculator, PerformanceMetrics
from src.strategy.base_strategy import BaseStrategy, MarketData
from src.strategy.signal_types import Signal
from src.utils.logger import StructuredLogger


class BacktestEngine:
    """
    Main backtest engine.
    
    Replays historical data through strategies and simulates trade execution.
    """
    
    def __init__(
        self,
        strategy: BaseStrategy,
        dataset: HistoricalDataset,
        initial_capital: float,
        logger: StructuredLogger,
        position_size: int = 1,
        slippage_percent: float = 0.1
    ):
        """
        Initialize backtest engine.
        
        Args:
            strategy: Strategy to backtest
            dataset: Historical dataset
            initial_capital: Starting capital
            logger: Structured logger
            position_size: Default position size
            slippage_percent: Simulated slippage
        """
        self.strategy = strategy
        self.dataset = dataset
        self.initial_capital = initial_capital
        self.logger = logger
        self.module_name = "BacktestEngine"
        
        # Trade simulator
        self.simulator = TradeSimulator(
            initial_capital=initial_capital,
            logger=logger,
            position_size=position_size,
            slippage_percent=slippage_percent
        )
        
        # State
        self.current_index = 0
        self.signals_generated: List[Signal] = []
        self.completed = False
        
        self.logger.info(
            self.module_name,
            f"Backtest engine initialized: {strategy.strategy_name} "
            f"on {dataset.security_id} with {len(dataset)} candles"
        )
    
    def run(self) -> PerformanceMetrics:
        """
        Run the complete backtest.
        
        Returns:
            Performance metrics
        """
        self.logger.info(
            self.module_name,
            f"Starting backtest: {self.dataset.start_date.date()} to {self.dataset.end_date.date()}"
        )
        
        start_time = datetime.now()
        
        # Replay each candle
        for index, candle in enumerate(self.dataset.candles):
            self.current_index = index
            self._process_candle(candle)
            
            # Log progress periodically
            if (index + 1) % 100 == 0:
                self.logger.info(
                    self.module_name,
                    f"Progress: {index + 1}/{len(self.dataset)} candles processed"
                )
        
        # Close any remaining positions
        if self.simulator.positions:
            last_candle = self.dataset.candles[-1]
            current_prices = {
                self.dataset.security_id: last_candle.close
            }
            self.simulator.close_all_positions(
                current_prices,
                last_candle.timestamp
            )
        
        self.completed = True
        
        # Calculate metrics
        metrics = MetricsCalculator.calculate_metrics(
            self.simulator.trades,
            self.initial_capital,
            self.simulator.current_capital
        )
        
        elapsed = (datetime.now() - start_time).total_seconds()
        
        self.logger.info(
            self.module_name,
            f"Backtest completed in {elapsed:.2f}s: "
            f"{len(self.dataset)} candles, {len(self.signals_generated)} signals, "
            f"{metrics.total_trades} trades"
        )
        
        return metrics
    
    def _process_candle(self, candle: HistoricalCandle) -> None:
        """
        Process a single candle.
        
        Args:
            candle: Historical candle to process
        """
        # Convert candle to MarketData format
        market_data = self._candle_to_market_data(candle)
        
        # Evaluate strategy
        try:
            signal = self.strategy.evaluate(market_data)
            
            if signal:
                self.signals_generated.append(signal)
                
                # Simulate trade execution
                trade = self.simulator.process_signal(signal, candle.close)
                
                if trade:
                    self.logger.debug(
                        self.module_name,
                        f"Trade executed: {trade.direction.value} {trade.security_id} "
                        f"@ ₹{trade.entry_price:.2f}"
                    )
        
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Error processing candle at {candle.timestamp}: {e}"
            )
    
    def _candle_to_market_data(self, candle: HistoricalCandle) -> MarketData:
        """
        Convert historical candle to MarketData format.
        
        Args:
            candle: Historical candle
            
        Returns:
            MarketData object
        """
        return MarketData(
            security_id=candle.security_id,
            timestamp=candle.timestamp,
            ltp=candle.close,
            volume=candle.volume,
            open_price=candle.open,
            high_price=candle.high,
            low_price=candle.low,
            close_price=candle.close,
            prev_close=self._get_prev_close(candle)
        )
    
    def _get_prev_close(self, candle: HistoricalCandle) -> float:
        """
        Get previous candle's close price.
        
        Args:
            candle: Current candle
            
        Returns:
            Previous close or current open if first candle
        """
        if self.current_index > 0:
            prev_candle = self.dataset.candles[self.current_index - 1]
            return prev_candle.close
        return candle.open
    
    def get_results(self) -> dict:
        """
        Get backtest results summary.
        
        Returns:
            Dictionary with results
        """
        if not self.completed:
            return {"status": "not_completed"}
        
        metrics = MetricsCalculator.calculate_metrics(
            self.simulator.trades,
            self.initial_capital,
            self.simulator.current_capital
        )
        
        return {
            "status": "completed",
            "strategy": self.strategy.strategy_name,
            "security": self.dataset.security_id,
            "period": {
                "start": self.dataset.start_date.isoformat(),
                "end": self.dataset.end_date.isoformat()
            },
            "data_quality": self.dataset.quality.to_dict(),
            "signals_generated": len(self.signals_generated),
            "trades": len(self.simulator.trades),
            "metrics": metrics.to_dict()
        }
    
    def get_trades(self) -> List[SimulatedTrade]:
        """Get all simulated trades."""
        return self.simulator.trades
    
    def get_signals(self) -> List[Signal]:
        """Get all generated signals."""
        return self.signals_generated

# Made with Bob
