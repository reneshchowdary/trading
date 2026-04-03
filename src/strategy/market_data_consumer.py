"""
Market data consumer for strategy evaluation.

Consumes ticks from the market data buffer and feeds them to strategies.
"""
from typing import Optional, Callable
from datetime import datetime
from threading import Thread, Event
import time

from src.market_data.tick_buffer import TickBuffer
from src.strategy.base_strategy import BaseStrategy, MarketData
from src.strategy.signal_types import Signal
from src.utils.logger import StructuredLogger


class MarketDataConsumer:
    """
    Consumes market data and feeds it to strategies.
    
    Reads ticks from the buffer, converts them to MarketData format,
    and passes them to registered strategies for evaluation.
    """
    
    def __init__(
        self,
        tick_buffer: TickBuffer,
        logger: StructuredLogger,
        poll_interval: float = 0.1
    ):
        """
        Initialize market data consumer.
        
        Args:
            tick_buffer: Source of market data ticks
            logger: Structured logger
            poll_interval: How often to check for new ticks (seconds)
        """
        self.tick_buffer = tick_buffer
        self.logger = logger
        self.poll_interval = poll_interval
        self.module_name = "MarketDataConsumer"
        
        # Registered strategies
        self._strategies: list[BaseStrategy] = []
        
        # Signal callback
        self._signal_callback: Optional[Callable[[Signal], None]] = None
        
        # Consumer thread
        self._consumer_thread: Optional[Thread] = None
        self._stop_event = Event()
        self._running = False
        
        # Statistics
        self._ticks_processed = 0
        self._signals_generated = 0
        self._errors = 0
        
        self.logger.info(
            self.module_name,
            f"Consumer initialized with poll_interval={poll_interval}s"
        )
    
    def register_strategy(self, strategy: BaseStrategy) -> None:
        """
        Register a strategy to receive market data.
        
        Args:
            strategy: Strategy to register
        """
        if strategy in self._strategies:
            self.logger.warning(
                self.module_name,
                f"Strategy {strategy.strategy_name} already registered"
            )
            return
        
        self._strategies.append(strategy)
        self.logger.info(
            self.module_name,
            f"Registered strategy: {strategy.strategy_name} "
            f"for {len(strategy.security_ids)} securities"
        )
    
    def set_signal_callback(
        self,
        callback: Callable[[Signal], None]
    ) -> None:
        """
        Set callback function for generated signals.
        
        Args:
            callback: Function to call with each signal
        """
        self._signal_callback = callback
        self.logger.info(self.module_name, "Signal callback registered")
    
    def start(self) -> None:
        """Start consuming market data."""
        if self._running:
            self.logger.warning(self.module_name, "Consumer already running")
            return
        
        if not self._strategies:
            self.logger.warning(
                self.module_name,
                "No strategies registered, consumer will not generate signals"
            )
        
        self._stop_event.clear()
        self._running = True
        
        self._consumer_thread = Thread(
            target=self._consume_loop,
            name="MarketDataConsumer",
            daemon=True
        )
        self._consumer_thread.start()
        
        self.logger.info(
            self.module_name,
            f"Consumer started with {len(self._strategies)} strategies"
        )
    
    def stop(self) -> None:
        """Stop consuming market data."""
        if not self._running:
            return
        
        self.logger.info(self.module_name, "Stopping consumer...")
        self._stop_event.set()
        
        if self._consumer_thread:
            self._consumer_thread.join(timeout=5.0)
        
        self._running = False
        self.logger.info(
            self.module_name,
            f"Consumer stopped. Stats: ticks={self._ticks_processed}, "
            f"signals={self._signals_generated}, errors={self._errors}"
        )
    
    def _consume_loop(self) -> None:
        """Main consumption loop."""
        self.logger.info(self.module_name, "Consumer loop started")
        
        while not self._stop_event.is_set():
            try:
                # Process ticks for each strategy
                for strategy in self._strategies:
                    self._process_strategy_ticks(strategy)
                
                # Sleep before next poll
                time.sleep(self.poll_interval)
                
            except Exception as e:
                self._errors += 1
                self.logger.error(
                    self.module_name,
                    f"Error in consumer loop: {e}"
                )
                time.sleep(1.0)  # Back off on error
        
        self.logger.info(self.module_name, "Consumer loop ended")
    
    def _process_strategy_ticks(self, strategy: BaseStrategy) -> None:
        """
        Process ticks for a specific strategy.
        
        Args:
            strategy: Strategy to process
        """
        for security_id in strategy.security_ids:
            # Get latest tick for this security
            tick_data = self.tick_buffer.get_tick(security_id)
            
            if tick_data is None or tick_data.raw_data is None:
                continue
            
            try:
                # Convert tick to MarketData
                market_data = self._convert_tick_to_market_data(
                    tick_data.raw_data,
                    security_id
                )
                
                # Evaluate strategy
                signal = strategy.evaluate(market_data)
                
                self._ticks_processed += 1
                
                # Handle signal if generated
                if signal is not None:
                    self._handle_signal(signal)
                
            except Exception as e:
                self._errors += 1
                self.logger.error(
                    self.module_name,
                    f"Error processing tick for {security_id} "
                    f"in strategy {strategy.strategy_name}: {e}"
                )
    
    def _convert_tick_to_market_data(
        self,
        tick: dict,
        security_id: str
    ) -> MarketData:
        """
        Convert tick data to MarketData format.
        
        Args:
            tick: Raw tick data from buffer
            security_id: Security identifier
            
        Returns:
            MarketData object
        """
        ltp = tick.get("LTP", 0.0)
        return MarketData(
            security_id=security_id,
            timestamp=datetime.now(),
            ltp=ltp,
            volume=tick.get("volume", 0),
            open_price=tick.get("open", ltp),
            high_price=tick.get("high", ltp),
            low_price=tick.get("low", ltp),
            close_price=tick.get("close", ltp),
            prev_close=tick.get("prev_close", ltp)
        )
    
    def _handle_signal(self, signal: Signal) -> None:
        """
        Handle a generated signal.
        
        Args:
            signal: Generated signal
        """
        self._signals_generated += 1
        
        # Log signal
        self.logger.info(
            self.module_name,
            f"Signal generated: {signal.action.value} {signal.security_id} "
            f"by {signal.strategy_name} (strength={signal.strength.value}, "
            f"confidence={signal.confidence:.2f})"
        )
        
        # Call callback if registered
        if self._signal_callback:
            try:
                self._signal_callback(signal)
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    f"Error in signal callback: {e}"
                )
    
    def get_statistics(self) -> dict:
        """
        Get consumer statistics.
        
        Returns:
            Dictionary with statistics
        """
        return {
            "running": self._running,
            "strategies_registered": len(self._strategies),
            "ticks_processed": self._ticks_processed,
            "signals_generated": self._signals_generated,
            "errors": self._errors,
            "signal_rate": (
                self._signals_generated / self._ticks_processed
                if self._ticks_processed > 0 else 0.0
            )
        }

# Made with Bob
