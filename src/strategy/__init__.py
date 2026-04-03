"""
Strategy Signal Layer

Clean separation between signal generation and order execution.
Strategies consume market data and produce structured trading signals.
"""

from src.strategy.signal_types import (
    Signal,
    SignalAction,
    SignalStrength,
    SignalReason,
    SignalState
)

from src.strategy.base_strategy import (
    BaseStrategy,
    MarketData,
    StrategyConfig
)

from src.strategy.signal_manager import SignalManager
from src.strategy.market_data_consumer import MarketDataConsumer
from src.strategy.strategy_service import StrategyService

# Example strategies
from src.strategy.simple_momentum_strategy import SimpleMomentumStrategy

__all__ = [
    # Signal types
    "Signal",
    "SignalAction",
    "SignalStrength",
    "SignalReason",
    "SignalState",
    
    # Base framework
    "BaseStrategy",
    "MarketData",
    "StrategyConfig",
    
    # Core services
    "SignalManager",
    "MarketDataConsumer",
    "StrategyService",
    
    # Example strategies
    "SimpleMomentumStrategy",
]

# Made with Bob
