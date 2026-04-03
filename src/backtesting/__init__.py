"""
Backtesting Layer

Historical data loading, strategy replay, and performance evaluation.
"""

from src.backtesting.data_types import (
    HistoricalCandle,
    HistoricalDataset,
    DataQuality,
    DataLoadConfig,
    TimeFrame
)

from src.backtesting.data_loader import DataLoader
from src.backtesting.trade_simulator import (
    TradeSimulator,
    SimulatedTrade,
    TradeStatus,
    TradeDirection,
    Position
)
from src.backtesting.metrics import (
    MetricsCalculator,
    PerformanceMetrics
)
from src.backtesting.backtest_engine import BacktestEngine
from src.backtesting.backtest_service import BacktestService

__all__ = [
    # Data types
    "HistoricalCandle",
    "HistoricalDataset",
    "DataQuality",
    "DataLoadConfig",
    "TimeFrame",
    
    # Data loading
    "DataLoader",
    
    # Trade simulation
    "TradeSimulator",
    "SimulatedTrade",
    "TradeStatus",
    "TradeDirection",
    "Position",
    
    # Metrics
    "MetricsCalculator",
    "PerformanceMetrics",
    
    # Engine and service
    "BacktestEngine",
    "BacktestService",
]

# Made with Bob
