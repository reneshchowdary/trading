"""
Strategy service orchestrator.

Main service that coordinates strategy evaluation, signal generation,
and integration with market data and execution layers.
"""
from typing import Optional, Callable
import time
from threading import Event

from src.market_data.tick_buffer import TickBuffer
from src.strategy.base_strategy import BaseStrategy, StrategyConfig
from src.strategy.signal_manager import SignalManager
from src.strategy.market_data_consumer import MarketDataConsumer
from src.strategy.signal_types import Signal
from src.utils.logger import StructuredLogger


class StrategyService:
    """
    Main strategy service.
    
    Orchestrates:
    - Strategy registration and lifecycle
    - Market data consumption
    - Signal generation and management
    - Integration with execution layer
    """
    
    def __init__(
        self,
        tick_buffer: TickBuffer,
        logger: StructuredLogger,
        duplicate_suppression_seconds: int = 60
    ):
        """
        Initialize strategy service.
        
        Args:
            tick_buffer: Market data source
            logger: Structured logger
            duplicate_suppression_seconds: Signal suppression interval
        """
        self.tick_buffer = tick_buffer
        self.logger = logger
        self.module_name = "StrategyService"
        
        # Signal manager
        self.signal_manager = SignalManager(
            logger=logger,
            min_signal_interval=duplicate_suppression_seconds
        )
        
        # Market data consumer
        self.consumer = MarketDataConsumer(
            tick_buffer=tick_buffer,
            logger=logger,
            poll_interval=0.1
        )
        
        # Set signal callback
        self.consumer.set_signal_callback(self._handle_signal)
        
        # Registered strategies
        self._strategies: dict[str, BaseStrategy] = {}
        
        # Execution callback (optional)
        self._execution_callback: Optional[Callable[[Signal], None]] = None
        
        # Service state
        self._running = False
        self._stop_event = Event()
        
        self.logger.info(
            self.module_name,
            "Strategy service initialized"
        )
    
    def register_strategy(
        self,
        strategy: BaseStrategy
    ) -> None:
        """
        Register a strategy.
        
        Args:
            strategy: Strategy to register
        """
        if strategy.strategy_name in self._strategies:
            self.logger.warning(
                self.module_name,
                f"Strategy {strategy.strategy_name} already registered"
            )
            return
        
        # Register with consumer
        self.consumer.register_strategy(strategy)
        
        # Track strategy
        self._strategies[strategy.strategy_name] = strategy
        
        self.logger.info(
            self.module_name,
            f"Registered strategy: {strategy.strategy_name}"
        )
    
    def set_execution_callback(
        self,
        callback: Callable[[Signal], None]
    ) -> None:
        """
        Set callback for actionable signals.
        
        This callback receives signals that should trigger orders.
        
        Args:
            callback: Function to call with actionable signals
        """
        self._execution_callback = callback
        self.logger.info(
            self.module_name,
            "Execution callback registered"
        )
    
    def start(self) -> None:
        """Start the strategy service."""
        if self._running:
            self.logger.warning(
                self.module_name,
                "Strategy service already running"
            )
            return
        
        if not self._strategies:
            self.logger.warning(
                self.module_name,
                "No strategies registered"
            )
        
        self._stop_event.clear()
        self._running = True
        
        # Start market data consumer
        self.consumer.start()
        
        self.logger.info(
            self.module_name,
            f"Strategy service started with {len(self._strategies)} strategies"
        )
    
    def stop(self) -> None:
        """Stop the strategy service."""
        if not self._running:
            return
        
        self.logger.info(self.module_name, "Stopping strategy service...")
        
        # Stop consumer
        self.consumer.stop()
        
        self._running = False
        self._stop_event.set()
        
        # Log final statistics
        stats = self.get_statistics()
        self.logger.info(
            self.module_name,
            f"Strategy service stopped. Final stats: {stats}"
        )
    
    def _handle_signal(self, signal: Signal) -> None:
        """
        Handle a signal from a strategy.
        
        Args:
            signal: Generated signal
        """
        # Process through signal manager
        should_emit, reason = self.signal_manager.process_signal(signal)
        
        if not should_emit:
            self.logger.debug(
                self.module_name,
                f"Signal suppressed: {reason}"
            )
            return
        
        # Log emitted signal
        self.logger.info(
            self.module_name,
            f"Signal emitted: {signal.action.value} {signal.security_id} "
            f"by {signal.strategy_name} (reason={signal.reason.value})"
        )
        
        # Check if signal is actionable (BUY, SELL, EXIT)
        if signal.is_actionable():
            self._handle_actionable_signal(signal)
    
    def _handle_actionable_signal(self, signal: Signal) -> None:
        """
        Handle an actionable signal.
        
        Args:
            signal: Actionable signal
        """
        self.logger.info(
            self.module_name,
            f"Actionable signal: {signal.action.value} {signal.security_id} "
            f"at {signal.current_price} (confidence={signal.confidence:.2f})"
        )
        
        # Call execution callback if registered
        if self._execution_callback:
            try:
                self._execution_callback(signal)
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    f"Error in execution callback: {e}"
                )
        else:
            self.logger.warning(
                self.module_name,
                "No execution callback registered, signal not executed"
            )
    
    def get_statistics(self) -> dict:
        """
        Get service statistics.
        
        Returns:
            Dictionary with statistics
        """
        consumer_stats = self.consumer.get_statistics()
        signal_stats = self.signal_manager.get_statistics()
        
        return {
            "running": self._running,
            "strategies_registered": len(self._strategies),
            "consumer": consumer_stats,
            "signals": signal_stats
        }
    
    def get_strategy_statistics(self, strategy_name: str) -> Optional[dict]:
        """
        Get statistics for a specific strategy.
        
        Args:
            strategy_name: Name of strategy
            
        Returns:
            Strategy statistics or None if not found
        """
        strategy = self._strategies.get(strategy_name)
        if strategy is None:
            return None
        
        return strategy.get_statistics()
    
    def get_signal_history(
        self,
        security_id: Optional[str] = None,
        limit: int = 100
    ) -> list[Signal]:
        """
        Get signal history.
        
        Args:
            security_id: Filter by security (optional)
            limit: Maximum number of signals
            
        Returns:
            List of signals
        """
        return self.signal_manager.get_signal_history(
            security_id=security_id,
            limit=limit
        )
    
    def is_running(self) -> bool:
        """Check if service is running."""
        return self._running

# Made with Bob
