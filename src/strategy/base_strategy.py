"""
Base strategy interface and evaluation framework.

Defines the contract that all strategies must implement.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from datetime import datetime
from src.strategy.signal_types import Signal, SignalAction
from src.utils.logger import StructuredLogger


class MarketData:
    """
    Market data snapshot for strategy evaluation.
    
    Provides current and historical price/volume data.
    """
    
    def __init__(
        self,
        security_id: str,
        timestamp: datetime,
        ltp: float,
        volume: int,
        open_price: float,
        high_price: float,
        low_price: float,
        close_price: float,
        prev_close: float
    ):
        self.security_id = security_id
        self.timestamp = timestamp
        self.ltp = ltp
        self.volume = volume
        self.open_price = open_price
        self.high_price = high_price
        self.low_price = low_price
        self.close_price = close_price
        self.prev_close = prev_close
    
    @classmethod
    def from_tick(cls, tick: Dict[str, Any]) -> "MarketData":
        """Create MarketData from tick data."""
        return cls(
            security_id=str(tick.get("security_id", "")),
            timestamp=datetime.now(),
            ltp=float(tick.get("LTP", 0)),
            volume=int(tick.get("volume", 0)),
            open_price=float(tick.get("open", 0)),
            high_price=float(tick.get("high", 0)),
            low_price=float(tick.get("low", 0)),
            close_price=float(tick.get("close", 0)),
            prev_close=float(tick.get("prev_close", 0))
        )
    
    def get_change_percent(self) -> float:
        """Calculate percentage change from previous close."""
        if self.prev_close > 0:
            return ((self.ltp - self.prev_close) / self.prev_close) * 100
        return 0.0
    
    def is_valid(self) -> bool:
        """Check if market data is valid."""
        return (
            self.ltp > 0 and
            self.volume >= 0 and
            self.open_price > 0 and
            self.high_price > 0 and
            self.low_price > 0
        )


class StrategyConfig:
    """
    Strategy configuration parameters.
    
    Allows strategies to be configured without code changes.
    """
    
    def __init__(self, **kwargs):
        self.params = kwargs
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration parameter."""
        return self.params.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set configuration parameter."""
        self.params[key] = value
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary."""
        return self.params.copy()


class BaseStrategy(ABC):
    """
    Base class for all trading strategies.
    
    Strategies must implement the evaluate() method to generate signals.
    """
    
    def __init__(
        self,
        strategy_name: str,
        security_ids: List[str],
        config: StrategyConfig,
        logger: StructuredLogger
    ):
        """
        Initialize strategy.
        
        Args:
            strategy_name: Unique strategy identifier
            security_ids: List of securities this strategy trades
            config: Strategy configuration
            logger: Structured logger instance
        """
        self.strategy_name = strategy_name
        self.security_ids = security_ids
        self.config = config
        self.logger = logger
        self.module_name = f"Strategy.{strategy_name}"
        
        # Strategy state
        self._enabled = True
        self._last_evaluation: Dict[str, datetime] = {}
        
        self.logger.info(
            self.module_name,
            f"Strategy initialized for {len(security_ids)} securities"
        )
    
    @abstractmethod
    def evaluate(self, market_data: MarketData) -> Optional[Signal]:
        """
        Evaluate strategy and generate signal.
        
        This is the core strategy logic that must be implemented.
        
        Args:
            market_data: Current market data snapshot
            
        Returns:
            Signal if conditions are met, None otherwise
        """
        pass
    
    def can_evaluate(self, security_id: str) -> bool:
        """
        Check if strategy can evaluate for this security.
        
        Args:
            security_id: Security to check
            
        Returns:
            True if evaluation is allowed
        """
        if not self._enabled:
            return False
        
        if security_id not in self.security_ids:
            return False
        
        return True
    
    def record_evaluation(self, security_id: str):
        """Record that evaluation occurred for this security."""
        self._last_evaluation[security_id] = datetime.now()
    
    def get_last_evaluation(self, security_id: str) -> Optional[datetime]:
        """Get timestamp of last evaluation for security."""
        return self._last_evaluation.get(security_id)
    
    def enable(self):
        """Enable strategy evaluation."""
        self._enabled = True
        self.logger.info(self.module_name, "Strategy enabled")
    
    def disable(self):
        """Disable strategy evaluation."""
        self._enabled = False
        self.logger.warning(self.module_name, "Strategy disabled")
    
    def is_enabled(self) -> bool:
        """Check if strategy is enabled."""
        return self._enabled
    
    def get_config_value(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self.config.get(key, default)
    
    def validate_market_data(self, market_data: MarketData) -> tuple[bool, Optional[str]]:
        """
        Validate market data before evaluation.
        
        Args:
            market_data: Market data to validate
            
        Returns:
            (is_valid, error_message) tuple
        """
        if not market_data.is_valid():
            return False, "Invalid market data (zero or negative prices)"
        
        if market_data.security_id not in self.security_ids:
            return False, f"Security {market_data.security_id} not in strategy scope"
        
        return True, None
    
    def log_signal(self, signal: Optional[Signal], market_data: MarketData):
        """
        Log signal generation.
        
        Args:
            signal: Generated signal (or None)
            market_data: Market data used for evaluation
        """
        if signal is None:
            self.logger.debug(
                self.module_name,
                f"No signal for {market_data.security_id} @ ₹{market_data.ltp:.2f}"
            )
        elif signal.action == SignalAction.NO_ACTION:
            self.logger.debug(
                self.module_name,
                f"No action for {market_data.security_id}: {signal.reason.value}"
            )
        else:
            self.logger.info(
                self.module_name,
                f"Signal generated: {signal.action.value} {market_data.security_id} "
                f"@ ₹{market_data.ltp:.2f} - {signal.reason.value} "
                f"(confidence: {signal.confidence:.2f})"
            )
    
    def get_statistics(self) -> dict:
        """
        Get strategy statistics.
        
        Returns:
            Dictionary with strategy statistics
        """
        # Get most recent evaluation time across all securities
        last_eval = None
        if self._last_evaluation:
            last_eval = max(self._last_evaluation.values()).isoformat()
        
        return {
            "strategy_name": self.strategy_name,
            "enabled": self._enabled,
            "securities": self.security_ids,
            "securities_count": len(self.security_ids),
            "evaluations_per_security": {
                sec_id: (
                    self._last_evaluation[sec_id].isoformat()
                    if sec_id in self._last_evaluation
                    else None
                )
                for sec_id in self.security_ids
            },
            "last_evaluation": last_eval
        }

# Made with Bob
